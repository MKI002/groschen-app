"""Groschen against simulated banks: connecting, the accounts it finds, a sync, a second sync.

See simbank.py for what is simulated. Everything below runs Groschen's real FinTS code; only the
network conversation is replaced.
"""

import pytest
import simbank

from groschen import db, jobs
from groschen.bank import fints_client, sync


class _Job(jobs.Job):
    """A job someone watches on the web page: TANs are typed in, app approvals are waited for."""

    def __init__(self):
        super().__init__(id="sim", kind="sync", interactive=True)
        self.challenges = []

    def ask_tan(self, challenge, timeout=0):
        self.challenges.append(challenge)
        return simbank.TAN


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(fints_client.time, "sleep", lambda s: None)


def connect(monkeypatch, bank: simbank.SimBank, server: str | None = None) -> tuple[_Job, dict]:
    simbank.install(monkeypatch, bank)
    job = _Job()
    result = sync.test_connection(job, bank.blz, "alex", simbank.PIN, "PRODUCT1", server)
    return job, result


def accounts(conn) -> dict[str, dict]:
    rows = db.rows(conn.execute("SELECT * FROM accounts ORDER BY id"))
    return {r["name"]: r for r in rows}


def bookings(conn, account_id: int) -> list[dict]:
    return db.rows(
        conn.execute(
            "SELECT date, amount, counterparty, counterparty_iban, purpose FROM transactions WHERE account_id = ?",
            (account_id,),
        )
    )


def run_sync(connection_id: int, full: bool = True) -> dict:
    return sync.sync_connection(_Job(), connection_id, full=full)


SPARKASSE_SERVER = "https://banking-sim.example-sparkasse.de/fints30"


def test_sparkasse_giro_savings_and_a_credit_card_without_iban(monkeypatch, conn):
    bank = simbank.sparkasse()
    job, result = connect(monkeypatch, bank, SPARKASSE_SERVER)
    got = {a["name"]: a for a in result["accounts"]}
    assert set(got) == {"Giro Komfort", "S-Sparkonto", "Mastercard Gold"}
    assert got["Giro Komfort"]["kind"] == "checking" and got["Giro Komfort"]["balance"] == 1830.70
    assert got["S-Sparkonto"]["kind"] == "savings" and got["S-Sparkonto"]["balance"] == 5200.0
    # The card isn't in the SEPA list; the bank tells its balance, which is a debt.
    assert got["Mastercard Gold"]["kind"] == "credit_card" and got["Mastercard Gold"]["balance"] == -312.40
    # pushTAN in the app was chosen over chipTAN, and no TAN had to be typed.
    assert job.challenges == []

    r = run_sync(result["connection_id"])
    assert r["transactions"] == 5
    acc = accounts(conn)
    giro = bookings(conn, acc["Giro Komfort"]["id"])
    power = next(b for b in giro if b["amount"] == -45.0)
    # The other side's IBAN comes in the ?31 field; it must not end up in front of the name.
    assert power["counterparty"] == "Stadtwerke Musterstadt"
    assert power["counterparty_iban"] == simbank.SHOP and power["purpose"] == "Abschlag Strom"
    # The move to the savings account names the savings account's IBAN, so it is the user's own.
    move = next(b for b in giro if b["amount"] == -200.0)
    assert move["counterparty_iban"] == acc["S-Sparkonto"]["iban"]
    # Nothing was asked of the card but its balance.
    assert "HKKAZ Mastercard Gold" not in bank.calls


def test_volksbank_joint_account_dollar_account_and_depot(monkeypatch, conn):
    from groschen import settings

    bank = simbank.volksbank()
    _, result = connect(monkeypatch, bank)
    got = {a["name"]: a for a in result["accounts"]}
    assert set(got) == {"Gemeinschaftskonto", "Fremdwährungskonto USD", "VR-Depot"}
    assert got["Fremdwährungskonto USD"]["currency"] == "USD" and got["Fremdwährungskonto USD"]["balance"] == 800.0
    assert got["VR-Depot"]["kind"] == "depot" and got["VR-Depot"]["iban"] is None
    # Both owners of the joint account count as the user: transfers between them are own moves.
    assert {"Alex Beispiel", "Kim Beispiel"} <= set(settings.get(conn, "holder_names") or [])

    r = run_sync(result["connection_id"])
    assert r["holdings"] == 1 and r["transactions"] == 4
    acc = accounts(conn)
    usd = bookings(conn, acc["Fremdwährungskonto USD"]["id"])
    assert [(b["amount"], b["counterparty"]) for b in usd] == [(-19.99, "Cloud Tools Inc")]
    depot = conn.execute("SELECT balance FROM accounts WHERE id = ?", (acc["VR-Depot"]["id"],)).fetchone()[0]
    assert depot == pytest.approx(12.5 * 131.40)


def test_deutsche_bank_sub_accounts_of_one_customer_number_stay_apart(monkeypatch, conn):
    bank = simbank.deutsche_bank()
    job, result = connect(monkeypatch, bank)
    got = {a["name"]: a for a in result["accounts"]}
    # Three accounts under 1234567, told apart only by the sub-account. The UPD names no IBAN.
    assert set(got) == {"AktivKonto", "SparCard", "maxblue Depot"}
    assert got["AktivKonto"]["kind"] == "checking" and got["SparCard"]["kind"] == "savings"
    assert got["AktivKonto"]["balance"] == 950.0 and got["SparCard"]["balance"] == 1200.0
    assert got["maxblue Depot"]["kind"] == "depot"
    assert len({a["id"] for a in got.values()}) == 3
    # photoTAN: the picture went to the web page and the typed TAN was accepted.
    assert job.challenges and job.challenges[0]["image"].startswith("data:image/png;base64,")

    r = run_sync(result["connection_id"])
    assert r["holdings"] == 1
    acc = accounts(conn)
    assert len(bookings(conn, acc["AktivKonto"]["id"])) == 4
    assert [b["amount"] for b in bookings(conn, acc["SparCard"]["id"])] == [200.0]


def test_dkb_camt_only_and_a_card_fints_cannot_read(monkeypatch, conn):
    bank = simbank.dkb()
    _, result = connect(monkeypatch, bank)
    got = {a["name"]: a for a in result["accounts"]}
    # The Visa card allows no standard job at all: it can only come in by CSV, so it isn't listed.
    assert set(got) == {"Girokonto", "Tagesgeld", "Depot"}

    r = run_sync(result["connection_id"])
    assert r["transactions"] == 5 and r["holdings"] == 1
    acc = accounts(conn)
    giro = bookings(conn, acc["Girokonto"]["id"])
    power = next(b for b in giro if b["amount"] == -45.0)
    assert power["counterparty"] == "Stadtwerke Musterstadt" and power["counterparty_iban"] == simbank.SHOP
    assert power["purpose"] == "Abschlag Strom"
    salary = next(b for b in giro if b["amount"] == 2500.0)
    assert salary["counterparty"] == "Beispiel GmbH" and salary["counterparty_iban"] == simbank.EMPLOYER


def test_one_account_the_bank_fails_on_does_not_stop_the_others(monkeypatch, conn):
    bank = simbank.comdirect()
    _, result = connect(monkeypatch, bank)
    r = run_sync(result["connection_id"])
    acc = accounts(conn)
    assert len(bookings(conn, acc["Girokonto"]["id"])) == 4
    assert r["holdings"] == 1
    assert [s["name"] for s in r["skipped"]] == ["Tagesgeld PLUS-Konto"]
    # The balance still came in, and the sync as a whole is fine.
    assert (
        conn.execute("SELECT balance FROM accounts WHERE id = ?", (acc["Tagesgeld PLUS-Konto"]["id"],)).fetchone()[0]
        == 3000.0
    )
    assert conn.execute("SELECT status FROM connections").fetchone()[0] == "ok"


def test_a_festgeld_without_statements_and_a_bank_without_depot_jobs(monkeypatch, conn):
    bank = simbank.commerzbank()
    _, result = connect(monkeypatch, bank)
    got = {a["name"]: a for a in result["accounts"]}
    assert got["Festgeld 12 Monate"]["kind"] == "savings" and got["Festgeld 12 Monate"]["balance"] == 15000.0
    r = run_sync(result["connection_id"])
    assert r["transactions"] == 3
    # A Festgeld allows no statement: Groschen doesn't ask for one.
    assert "HKKAZ Festgeld 12 Monate" not in bank.calls
    assert [s["name"] for s in r["skipped"]] == ["Depot"]
    assert conn.execute("SELECT status FROM connections").fetchone()[0] == "ok"


def test_a_second_sync_adds_nothing_twice_and_picks_up_a_new_account(monkeypatch, conn):
    bank = simbank.sparkasse()
    _, result = connect(monkeypatch, bank, SPARKASSE_SERVER)
    first = run_sync(result["connection_id"])
    again = run_sync(result["connection_id"], full=False)
    assert first["transactions"] == 5 and again["transactions"] == 0
    # The user opens a Tagesgeld at the same bank; the next sync brings it in by itself.
    bank.accounts.append(
        simbank.SimAccount(
            "41234567",
            10,
            "Tagesgeld",
            bank.iban("41234567"),
            balance="100.00",
            bookings=[simbank.Booking(1, "100.00", "Alex Beispiel", bank.accounts[0].iban, "Start")],
        )
    )
    later = run_sync(result["connection_id"], full=False)
    acc = accounts(conn)
    assert "Tagesgeld" in acc and acc["Tagesgeld"]["kind"] == "savings" and acc["Tagesgeld"]["balance"] == 100.0
    assert later["transactions"] == 1


def test_two_logins_that_share_a_joint_account_keep_one_copy(monkeypatch, conn):
    bank = simbank.volksbank()
    simbank.install(monkeypatch, bank)
    a = sync.test_connection(_Job(), bank.blz, "alex", simbank.PIN, "PRODUCT1")
    b = sync.test_connection(_Job(), bank.blz, "kim", simbank.PIN, "PRODUCT1")
    assert a["connection_id"] != b["connection_id"]
    run_sync(a["connection_id"])
    run_sync(b["connection_id"])
    joint = accounts(conn)["Gemeinschaftskonto"]
    assert conn.execute("SELECT COUNT(*) FROM accounts WHERE iban = ?", (joint["iban"],)).fetchone()[0] == 1
    assert len(bookings(conn, joint["id"])) == 3


def test_a_wrong_pin_is_said_plainly(monkeypatch):
    bank = simbank.sparkasse()
    simbank.install(monkeypatch, bank)
    with pytest.raises(jobs.UserFacingError, match="PIN"):
        sync.test_connection(_Job(), bank.blz, "alex", "wrong", "PRODUCT1", SPARKASSE_SERVER)


def test_names_saved_with_the_iban_in_front_are_split_once_and_not_synced_twice(monkeypatch, conn):
    from groschen.bank import store

    bank = simbank.sparkasse()
    _, result = connect(monkeypatch, bank, SPARKASSE_SERVER)
    giro = accounts(conn)["Giro Komfort"]["id"]
    # What an older Groschen saved for the electricity bill.
    old = {
        "date": simbank.day(3).isoformat(),
        "amount": -45.0,
        "counterparty": simbank.SHOP + "Stadtwerke Musterstadt",
        "purpose": "Abschlag Strom",
    }
    store.insert_transactions(conn, giro, [old], "fints")
    assert store.split_synced_names(conn) == 1
    store.refingerprint(conn)
    row = conn.execute("SELECT counterparty, counterparty_iban FROM transactions WHERE account_id = ?", (giro,)).fetchone()
    assert dict(row) == {"counterparty": "Stadtwerke Musterstadt", "counterparty_iban": simbank.SHOP}
    conn.commit()
    r = run_sync(result["connection_id"])
    assert r["transactions"] == 4  # the bill wasn't added again


def test_bookings_saved_with_old_fingerprints_are_recognised_after_the_upgrade(monkeypatch, conn):
    from groschen.bank import store

    bank = simbank.sparkasse()
    _, result = connect(monkeypatch, bank, SPARKASSE_SERVER)
    giro = accounts(conn)["Giro Komfort"]["id"]
    run_sync(result["connection_id"])
    # Two equal coffees on one day.
    coffee = {"date": simbank.day(2).isoformat(), "amount": -3.2, "counterparty": "Cafe Eck", "purpose": "Kaffee"}
    store.insert_transactions(conn, giro, [coffee, coffee], "fints")
    # Old fingerprints look nothing like new ones (SHA-1, 40 characters).
    conn.execute("UPDATE transactions SET fingerprint = 'old-' || id")
    before = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    store.refingerprint(conn)
    conn.commit()
    bank.accounts[0].bookings.append(simbank.Booking(2, "-3.20", "Cafe Eck", "", "Kaffee"))
    bank.accounts[0].bookings.append(simbank.Booking(2, "-3.20", "Cafe Eck", "", "Kaffee"))
    run_sync(result["connection_id"])
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == before
