from groschen import db
from groschen.bank import store
from groschen.categorize import engine


def _account(conn, name="Girokonto", iban="DE00500105170000000001", kind="checking"):
    return store.upsert_account(
        conn, None, {"kind": kind, "name": name, "iban": iban, "account_number": iban[-10:], "blz": "50010517"}
    )


def _add(conn, account_id, date, amount, counterparty, purpose="", booking_text="Lastschrift", cp_iban=None):
    ids = store.insert_transactions(
        conn,
        account_id,
        [
            {
                "date": date,
                "amount": amount,
                "counterparty": counterparty,
                "purpose": purpose,
                "booking_text": booking_text,
                "counterparty_iban": cp_iban,
            }
        ],
        "csv",
    )
    return ids[0]


def _category(conn, tx_id):
    return conn.execute(
        "SELECT c.name FROM transactions t LEFT JOIN categories c ON c.id = t.category_id WHERE t.id = ?", (tx_id,)
    ).fetchone()[0]


def test_known_merchants(conn):
    acc = _account(conn)
    cases = {
        _add(conn, acc, "2026-09-01", -54.20, "REWE SAGT DANKE. 44667788"): "Groceries",
        _add(conn, acc, "2026-09-02", -15.99, "Netflix International B.V."): "Streaming",
        _add(conn, acc, "2026-09-03", -63.10, "ARAL Station 1234"): "Fuel",
        _add(conn, acc, "2026-09-04", 3340.0, "Arbeitgeber GmbH", "LOHN/GEHALT 09/2026", "Gehalt/Rente"): "Salary",
        _add(
            conn, acc, "2026-09-05", -250.0, "ING-DiBa AG", "Sparplan IE00BK5BQT80 Vanguard", "Wertpapierkauf"
        ): "Investments",
    }
    engine.categorize(conn)
    for tx_id, expected in cases.items():
        assert _category(conn, tx_id) == expected


def test_refund_is_not_salary(conn):
    acc = _account(conn)
    tx = _add(conn, acc, "2026-09-01", 20.0, "REWE Markt GmbH", "Erstattung Pfand")
    engine.categorize(conn)
    assert _category(conn, tx) != "Salary"


def test_own_transfers_are_paired_without_iban(conn):
    giro = _account(conn)
    extra = _account(conn, "Extra-Konto", "DE00500105170000000002", "savings")
    out = _add(conn, giro, "2026-09-01", -800.0, "Alex Beispiel", "Sparen", "Ueberweisung")
    into = _add(conn, extra, "2026-09-02", 800.0, "Alex Beispiel", "Sparen", "Gutschrift")
    engine.categorize(conn)
    assert _category(conn, out) == "Savings"
    assert _category(conn, into) == "Savings"


def test_transfer_between_checking_accounts_stays_own_transfer(conn):
    giro = _account(conn)
    other = _account(conn, "Zweites Girokonto", "DE00500105170000000003")
    out = _add(conn, giro, "2026-09-01", -120.0, "Alex Beispiel", "Umbuchung", "Ueberweisung")
    into = _add(conn, other, "2026-09-01", 120.0, "Alex Beispiel", "Umbuchung", "Gutschrift")
    engine.categorize(conn)
    assert _category(conn, out) == "Own transfers"
    assert _category(conn, into) == "Own transfers"


def test_kleingeld_plus_is_saving(conn):
    giro = _account(conn)
    extra = _account(conn, "Extra-Konto", "DE00500105170000000002", "savings")
    alone = _add(conn, giro, "2026-09-01", -3.42, "ING", "Kleingeld Plus - Sparen", "Ueberweisung")
    out = _add(conn, giro, "2026-09-02", -1.87, "ING", "Kleingeld Plus - Sparen", "Ueberweisung")
    into = _add(conn, extra, "2026-09-02", 1.87, "ING", "Kleingeld Plus - Sparen", "Gutschrift")
    invest = _add(conn, giro, "2026-09-03", -2.10, "ING", "Kleingeld-Plus Investieren ETF", "Ueberweisung")
    engine.categorize(conn)
    assert _category(conn, alone) == "Savings"
    assert _category(conn, out) == "Savings"
    assert _category(conn, into) == "Savings"
    assert _category(conn, invest) == "Investments"


def test_interest_on_savings_is_still_income(conn):
    extra = _account(conn, "Extra-Konto", "DE00500105170000000002", "savings")
    tx = _add(conn, extra, "2026-09-30", 4.12, "", "Zinsen Tagesgeld", "Abschluss")
    engine.categorize(conn)
    assert _category(conn, tx) == "Interest & dividends"


def test_transfer_by_iban_uses_destination_account(conn):
    giro = _account(conn)
    _account(conn, "Extra-Konto", "DE00500105170000000002", "savings")
    _account(conn, "Depot", "DE00500105170000000009", "depot")
    save = _add(conn, giro, "2026-09-01", -50.0, "Alex Beispiel", "Umbuchung", cp_iban="DE00500105170000000002")
    inv = _add(conn, giro, "2026-09-01", -60.0, "Alex Beispiel", "Umbuchung", cp_iban="DE00500105170000000009")
    engine.categorize(conn)
    assert _category(conn, save) == "Savings"
    assert _category(conn, inv) == "Investments"


def test_existing_install_gets_savings_category(conn):
    from groschen.categorize import seed

    conn.execute("DELETE FROM categories WHERE name = 'Savings'")
    conn.execute("UPDATE categories SET grp = 'Transfers', color = 'slate' WHERE name = 'Investments'")
    giro = _account(conn)
    tx = _add(conn, giro, "2026-09-01", -3.42, "ING", "Kleingeld Plus - Sparen", "Ueberweisung")
    conn.commit()
    db.init()
    assert _category(conn, tx) == "Savings"
    cats = {r[0]: r[1] for r in conn.execute("SELECT name, grp FROM categories")}
    assert cats["Savings"] == cats["Investments"] == "Saving & investing"
    assert not seed.upgrade_categories(conn)


def test_correction_is_learned_and_never_overwritten(conn):
    acc = _account(conn)
    first = _add(conn, acc, "2026-08-01", -31.0, "Friseur Haarmonie", "Kartenzahlung")
    engine.categorize(conn)
    hobbies = conn.execute("SELECT id FROM categories WHERE name = 'Hobbies'").fetchone()[0]
    conn.execute("UPDATE transactions SET category_id = ?, cat_source = 'user' WHERE id = ?", (hobbies, first))
    tx = db.one(conn.execute("SELECT * FROM transactions WHERE id = ?", (first,)))
    engine.learn(conn, tx, hobbies)
    second = _add(conn, acc, "2026-09-01", -29.0, "Friseur Haarmonie", "Kartenzahlung")
    engine.categorize(conn, "1 = 1")
    assert _category(conn, second) == "Hobbies"
    assert conn.execute("SELECT cat_source FROM transactions WHERE id = ?", (first,)).fetchone()[0] == "user"


def test_rules_win(conn):
    acc = _account(conn)
    tx = _add(conn, acc, "2026-09-01", -54.20, "REWE Markt GmbH", "Betriebsfeier")
    gifts = conn.execute("SELECT id FROM categories WHERE name = 'Gifts & donations'").fetchone()[0]
    conn.execute(
        "INSERT INTO rules (field, op, value, category_id, created_at) VALUES ('purpose', 'contains', "
        "'betriebsfeier', ?, '')",
        (gifts,),
    )
    engine.categorize(conn)
    assert _category(conn, tx) == "Gifts & donations"


def test_unknown_text_goes_to_review(conn):
    acc = _account(conn)
    tx = _add(conn, acc, "2026-09-01", -17.0, "XQZ 99 Handelsges", "Ref 88123")
    engine.categorize(conn)
    assert conn.execute("SELECT needs_review FROM transactions WHERE id = ?", (tx,)).fetchone()[0] == 1


def test_merchant_key_reads_paypal_purpose():
    tx = {
        "counterparty": "PayPal Europe S.a.r.l. et Cie S.C.A",
        "purpose": "PP.1234.PP . Zalando SE, Ihr Einkauf bei Zalando SE",
    }
    assert engine.merchant_key(tx) == engine.merchant_key({"counterparty": "Zalando SE", "purpose": ""})


def test_groups_have_a_general_category(conn):
    rows = conn.execute("SELECT name, grp, kind FROM categories WHERE name = grp").fetchall()
    general = {r["name"]: r["kind"] for r in rows}
    assert general["Subscriptions"] == "expense"
    assert general["Income"] == "income"
    assert "Transfers" not in general and "Saving & investing" not in general
    first = conn.execute("SELECT name FROM categories WHERE grp = 'Subscriptions' ORDER BY sort LIMIT 1").fetchone()[0]
    assert first == "Subscriptions"


def test_existing_install_gets_general_categories(conn):
    conn.execute("DELETE FROM categories WHERE name = grp AND name != 'Insurance'")
    conn.commit()
    db.init()
    names = [r[0] for r in conn.execute("SELECT name FROM categories WHERE grp = 'Subscriptions' ORDER BY sort")]
    assert names == ["Subscriptions", "Streaming", "Software & cloud", "Fitness"]
    assert conn.execute("SELECT COUNT(*) FROM categories WHERE name = 'Insurance'").fetchone()[0] == 1


PP = "PayPal Europe S.a.r.l. et Cie S.C.A"


def _days_ago(n):
    import datetime as dt

    return (dt.date.today() - dt.timedelta(days=n)).isoformat()


def _sort_by_hand(conn, tx_id, name, similar=True):
    cat = conn.execute("SELECT id FROM categories WHERE name = ?", (name,)).fetchone()[0]
    conn.execute("UPDATE transactions SET category_id = ?, cat_source = 'user', needs_review = 0 WHERE id = ?", (cat, tx_id))
    tx = db.one(conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)))
    engine.learn(conn, tx, cat)
    return engine.apply_to_same_merchant(conn, tx, cat) if similar else 0


def test_paypal_without_shop_is_sorted_alone(conn):
    """One PayPal payment that doesn't name the shop is no reason to sort all the others the same way."""
    acc = _account(conn)
    game = _add(conn, acc, _days_ago(20), -9.5, PP, "1049900000001 PP.5555.PP PAYPAL")
    other = _add(conn, acc, _days_ago(15), -42.0, PP, "1049900000002 PP.5555.PP PAYPAL")
    masked = _add(conn, acc, _days_ago(10), -18.0, PP, "XXX")
    engine.categorize(conn)
    assert _sort_by_hand(conn, game, "Gaming") == 0
    assert conn.execute("SELECT COUNT(*) FROM merchant_memory").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM examples").fetchone()[0] == 0
    later = _add(conn, acc, _days_ago(2), -27.0, PP, "1049900000003 PP.5555.PP PAYPAL")
    engine.categorize(conn, "1 = 1")
    for tx in (other, masked, later):
        assert _category(conn, tx) == "Online shopping"
        assert conn.execute("SELECT needs_review FROM transactions WHERE id = ?", (tx,)).fetchone()[0] == 0


def test_paypal_same_amount_is_suggested(conn):
    """The same amount through PayPal again gets the category the user gave it before."""
    acc = _account(conn)
    first = _add(conn, acc, _days_ago(40), -12.99, PP, "XXX")
    engine.categorize(conn)
    _sort_by_hand(conn, first, "Streaming")
    again = _add(conn, acc, _days_ago(9), -12.99, PP, "XXX")
    different = _add(conn, acc, _days_ago(8), -13.99, PP, "XXX")
    engine.categorize(conn)
    assert _category(conn, again) == "Streaming"
    row = conn.execute("SELECT needs_review, cat_source FROM transactions WHERE id = ?", (again,)).fetchone()
    assert tuple(row) == (0, "model")
    assert _category(conn, different) == "Online shopping"


def test_paypal_with_shop_still_learns(conn):
    acc = _account(conn)
    a = _add(conn, acc, _days_ago(30), -20.0, PP, "PP.5555.PP . Nordwind Games, Ihr Einkauf bei Nordwind Games")
    b = _add(conn, acc, _days_ago(5), -5.0, PP, "PP.5555.PP . Nordwind Games, Ihr Einkauf bei Nordwind Games")
    c = _add(conn, acc, _days_ago(4), -7.0, PP, "XXX")
    engine.categorize(conn)
    assert _sort_by_hand(conn, a, "Gaming") == 1
    assert _category(conn, b) == "Gaming"
    assert _category(conn, c) != "Gaming"


def test_star_names_the_shop():
    tx = {"counterparty": "PAYPAL *BEISPIELSHOP", "purpose": ""}
    assert engine.merchant_key(tx) == "BEISPIELSHOP"
    assert not engine.hidden_shop_service(tx)
    assert engine.hidden_shop_service({"counterparty": PP, "purpose": "XXX"}) == "PAYPAL"
    assert engine.hidden_shop_service({"counterparty": "Klarna Bank AB", "purpose": "Bestellung 4711"}) == "KLARNA"


def test_old_paypal_learning_is_undone(conn):
    """Installs that learned "PayPal" as a merchant before get those payments sorted again, once."""
    acc = _account(conn)
    mine = _add(conn, acc, _days_ago(20), -9.5, PP, "XXX")
    spread = _add(conn, acc, _days_ago(10), -60.0, PP, "XXX")
    gaming = conn.execute("SELECT id FROM categories WHERE name = 'Gaming'").fetchone()[0]
    key = engine.merchant_key({"counterparty": PP, "purpose": "XXX"})
    conn.execute("UPDATE transactions SET category_id = ?, cat_source = 'user' WHERE id = ?", (gaming, mine))
    conn.execute("UPDATE transactions SET category_id = ?, cat_source = 'memory' WHERE id = ?", (gaming, spread))
    conn.execute("INSERT INTO merchant_memory (key, category_id, hits, updated_at) VALUES (?, ?, 1, '')", (key, gaming))
    assert engine.untangle_hidden_shops(conn) == 1
    assert _category(conn, mine) == "Gaming"
    assert _category(conn, spread) == "Online shopping"
    assert conn.execute("SELECT COUNT(*) FROM merchant_memory").fetchone()[0] == 0


def test_paypal_text_broken_by_the_bank():
    """Banks break PayPal's text anywhere; PayPal naming itself as the shop means no shop."""
    from groschen.categorize import names

    split = {"counterparty": PP, "purpose": "1040000000009 PP.5555.PP . Nordwind Games, Ihr Ei nkauf bei Nordwind Games"}
    assert names.display_name(split) == "Nordwind Games"
    assert names.display_detail(split) == ""
    empty = {"counterparty": PP, "purpose": "1040000000010/PP.5555.PP/. , Ihr Ei nkauf bei"}
    itself = {
        "counterparty": PP,
        "purpose": "1040000000011 PP.5555.PP . PayPal ( Europe) S.a r.l. et Cie, SCA, Ihr E inkauf bei PayPal (Europe) S.a r.l.",  # noqa: E501
    }
    for tx in (empty, itself):
        assert names.display_name(tx) == "PayPal"
        assert names.display_detail(tx) == ""
        assert engine.hidden_shop_service(tx) == "PAYPAL"


def test_waiting_paypal_payments_get_the_default(conn):
    acc = _account(conn)
    tx = _add(conn, acc, _days_ago(30), -15.0, PP, "1040000000012/PP.5555.PP/. , Ihr Einkauf bei")
    conn.execute("UPDATE transactions SET category_id = NULL, cat_source = 'none', needs_review = 1 WHERE id = ?", (tx,))
    assert engine.resort_hidden_shops(conn) == 1
    assert _category(conn, tx) == "Online shopping"
