import datetime as dt

import pytest

from groschen import settings
from groschen.analytics import cashflow, common, paydays
from groschen.bank import store

EMPLOYER = "Muster GmbH"


def _setup(conn, salary_days=("2026-06-26", "2026-07-25", "2026-08-26", "2026-09-26")):
    acc = store.upsert_account(
        conn,
        None,
        {"kind": "checking", "name": "Girokonto", "iban": "DE00500105170000000001", "account_number": "1", "blz": "1"},
    )
    rows = [
        {"date": d, "amount": 2800.0, "counterparty": EMPLOYER, "purpose": "LOHN/GEHALT", "booking_text": "Gehalt/Rente"}
        for d in salary_days
    ]
    rows += [
        {"date": "2026-09-10", "amount": 149.0, "counterparty": "Max Mustermann", "purpose": "Geld zurück"},
        {"date": "2026-09-12", "amount": -1215.0, "counterparty": "Hausverwaltung", "purpose": "Miete"},
    ]
    store.insert_transactions(conn, acc, rows, "csv")
    return acc


def test_end_of_month_salary_counts_for_next_month(conn):
    _setup(conn)
    sep = cashflow.summary(conn, "2026-09-01", "2026-09-30")
    assert sep["income_total"] == 2949.0  # August 26 salary plus the 149 €, not the September 26 one
    assert sep["saved"] == 1734.0
    oct_ = cashflow.summary(conn, "2026-10-01", "2026-10-31")
    assert oct_["income_total"] == 2800.0
    by_month = {m["month"]: m["income"] for m in cashflow.summary(conn, "2026-06-01", "2026-10-31")["monthly"]}
    assert by_month == {"2026-06": 0.0, "2026-07": 2800.0, "2026-08": 2800.0, "2026-09": 2949.0, "2026-10": 2800.0}


def test_detected_payer_is_listed(conn):
    _setup(conn)
    found = paydays.sources(conn)
    assert found["enabled"] is True
    [src] = found["sources"]
    assert src["name"] == "Muster"  # the legal form is left out
    assert src["usual_day"] == 26 and src["auto"] == "next" and src["moved"] == 4


def test_can_be_turned_off_per_payer_and_globally(conn):
    _setup(conn)
    key = paydays.sources(conn)["sources"][0]["key"]
    paydays.set_mode(conn, key, "same")
    assert cashflow.summary(conn, "2026-09-01", "2026-09-30")["income_total"] == 2949.0  # the September 26 salary
    paydays.set_mode(conn, key, "auto")
    settings.update(conn, {"payday_shift": False})
    assert cashflow.summary(conn, "2026-09-01", "2026-09-30")["income_total"] == 2949.0
    assert paydays.shifted(conn) == {}


def test_start_of_month_payer_moves_only_early_payments(conn):
    _setup(conn, salary_days=("2026-06-01", "2026-07-01", "2026-07-30", "2026-09-01"))
    by_month = {m["month"]: m["income"] for m in cashflow.summary(conn, "2026-06-01", "2026-09-30")["monthly"]}
    assert by_month == {"2026-06": 2800.0, "2026-07": 2800.0, "2026-08": 2800.0, "2026-09": 2949.0}


def test_small_or_irregular_income_stays_put(conn):
    _setup(conn, salary_days=())
    assert paydays.sources(conn)["sources"] == []


def test_trend_steps_follow_the_period(conn):
    _setup(conn)
    sep = cashflow.summary(conn, "2026-09-01", "2026-09-30")["trend"]
    assert sep["unit"] == "week"
    assert [(p["from"], p["to"]) for p in sep["points"]] == [(1, 7), (8, 14), (15, 21), (22, 30)]
    assert sep["points"][0]["income"] == 2800.0  # August's late salary counts from September 1
    assert sep["points"][1]["income"] == 149.0 and sep["points"][1]["spending"] == 1215.0
    part = cashflow.summary(conn, "2026-09-01", "2026-09-10")["trend"]
    assert [(p["from"], p["to"]) for p in part["points"]] == [(1, 7), (8, 10)]
    assert cashflow.summary(conn, "2026-06-01", "2026-10-31")["trend"]["unit"] == "month"
    assert cashflow.summary(conn, "2022-01-01", "2026-10-31")["trend"]["unit"] == "month"  # data starts in June 2026


def test_last_30_days_always_hold_one_salary(conn):
    # Paid around the 26th, counted for the 1st of the next month, over a leap year and a normal one.
    _setup(conn, salary_days=[f"{y}-{m:02d}-26" for y in (2027, 2028) for m in range(1, 13)])
    moved = list(paydays.shifted(conn).values())
    day = dt.date(2027, 3, 1)
    while day <= dt.date(2028, 12, 31):
        start, end, _ = common.resolve_range("last30", today=day)
        assert end == day.isoformat()
        assert 28 <= (day - dt.date.fromisoformat(start)).days + 1 <= 31, day
        assert sum(start <= d <= end for d in moved) == 1, day
        day += dt.timedelta(days=1)


@pytest.mark.parametrize(
    "today, start",
    [
        ("2026-12-31", "2026-12-01"),
        ("2026-12-30", "2026-12-01"),
        ("2027-01-01", "2026-12-02"),
        ("2027-02-28", "2027-01-29"),
        ("2028-02-29", "2028-01-30"),
        ("2027-03-01", "2027-02-02"),
        ("2027-03-28", "2027-03-01"),
        ("2027-03-31", "2027-03-01"),
        ("2028-03-29", "2028-03-01"),
        ("2027-04-30", "2027-03-31"),
    ],
)
def test_last_30_days_at_month_ends(today, start):
    assert common.resolve_range("last30", today=dt.date.fromisoformat(today))[:2] == (start, today)


def test_last_30_days_on_the_31st_have_income(conn):
    _setup(conn)
    start, end, _ = common.resolve_range("last30", today=dt.date(2026, 8, 31))
    assert cashflow.summary(conn, start, end)["income_total"] == 2800.0  # July's late salary, not August's
