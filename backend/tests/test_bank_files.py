"""Bank exports with more than one account behind them, imported end to end.

The files in bank_files/ follow each bank's export layout (encoding, title lines, column names);
the accounts, names and amounts in them are made up.
"""

from pathlib import Path

import pytest
import simbank

from groschen import db, jobs
from groschen.bank import csv_import, fints_client, sync

FILES = Path(__file__).parent / "bank_files"


def read(name: str) -> bytes:
    return (FILES / name).read_bytes()


def imported(name: str) -> dict:
    job = jobs.run_inline("import", sync.import_csv, read(name), None, name)
    assert job.state == "done", job.error
    return job.result


def accounts(conn) -> dict[str, dict]:
    return {r["name"]: r for r in db.rows(conn.execute("SELECT * FROM accounts ORDER BY id"))}


def amounts(conn, account_id: int) -> list[float]:
    return sorted(r[0] for r in conn.execute("SELECT amount FROM transactions WHERE account_id = ?", (account_id,)))


def test_comdirect_export_of_all_accounts_goes_to_each_account(conn):
    r = imported("comdirect_alle_konten.csv")
    assert r["imported"] == 5 and len(r["accounts"]) == 3
    acc = accounts(conn)
    assert {a["kind"] for a in acc.values()} == {"checking", "credit_card", "savings"}
    giro = next(a for a in acc.values() if a["kind"] == "checking")
    card = next(a for a in acc.values() if a["kind"] == "credit_card")
    savings = next(a for a in acc.values() if a["kind"] == "savings")
    # The Tagesgeld's 200 € and the card's payments are not in the Girokonto.
    assert amounts(conn, giro["id"]) == [-200.0, -45.0]
    assert amounts(conn, card["id"]) == [-38.3, -24.0]
    assert amounts(conn, savings["id"]) == [200.0]
    assert (giro["balance"], card["balance"], savings["balance"]) == (1234.56, -62.3, 3200.0)
    # The other side's IBAN inside comdirect's one text column is read too.
    iban = conn.execute("SELECT counterparty_iban FROM transactions WHERE amount = -45").fetchone()[0]
    assert iban and iban.startswith("DE")
    # The same export a week later adds nothing twice.
    again = imported("comdirect_alle_konten.csv")
    assert again["imported"] == 0 and len(accounts(conn)) == 3


def test_a_sparkasse_file_with_two_accounts_splits_by_the_account_column(conn):
    r = imported("sparkasse_zwei_konten.csv")
    assert r["imported"] == 3 and len(r["accounts"]) == 2
    by_iban = {a["iban"]: a for a in db.rows(conn.execute("SELECT * FROM accounts"))}
    assert len(by_iban) == 2
    assert sorted(len(amounts(conn, a["id"])) for a in by_iban.values()) == [1, 2]


@pytest.mark.parametrize("name", ["dkb_visa_neu.csv", "dkb_visa_alt.csv"])
def test_dkb_credit_card_exports_old_and_new(conn, name):
    parsed = csv_import.parse(read(name))
    assert parsed["account_name"] == "Kreditkarte" and parsed["balance"] == -62.3
    # The purchase day counts, pending rows don't.
    assert [r["date"] for r in parsed["rows"]][0] == "2026-10-28" and len(parsed["rows"]) == 2
    imported(name)
    assert [a["kind"] for a in accounts(conn).values()] == ["credit_card"]


def test_a_dkb_card_file_next_to_the_synced_dkb_accounts_is_its_own_account(monkeypatch, conn):
    simbank.install(monkeypatch, simbank.dkb())
    monkeypatch.setattr(fints_client.time, "sleep", lambda s: None)
    job = jobs.Job(id="t", kind="sync", interactive=True)
    sync.test_connection(job, "12030000", "alex", simbank.PIN, "PRODUCT1")
    before = set(accounts(conn))
    imported("dkb_visa_neu.csv")
    new = set(accounts(conn)) - before
    assert len(new) == 1 and accounts(conn)[new.pop()]["kind"] == "credit_card"
    giro = accounts(conn)["Girokonto"]
    assert amounts(conn, giro["id"]) == []


def test_postbank_and_consorsbank_keep_the_other_sides_iban(conn):
    for name in ("postbank_giro.csv", "consorsbank_giro.csv"):
        rows = csv_import.parse(read(name))["rows"]
        assert rows[0]["counterparty"] == "Stadtwerke Musterstadt" and rows[0]["counterparty_iban"].startswith("DE")


def test_one_account_per_file_stays_one_section():
    # A file with one header is read as one account, as before.
    assert len(csv_import.sections(read("postbank_giro.csv"))) == 1
    assert len(csv_import.sections(read("comdirect_alle_konten.csv"))) == 3
