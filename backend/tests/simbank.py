"""Simulated German banks for the FinTS tests: the python-fints client is swapped for one that answers
the way each bank does, so Groschen's own FinTS code (fints_client and sync) runs for real.

What a bank sends is built the way the bank builds it, then read by the same libraries Groschen uses
in production: statements as MT940 text through python-fints' MT940 reader, or as camt.052 XML through
its camt reader for banks that dropped MT940. Accounts come as two lists, as over the wire: the SEPA
account list (HISPA, only accounts with an IBAN) and the user parameter data (HIUPD, every account with
its type, product name, owners and the jobs the bank allows for it).

The quirks are the real ones, the data is made up: several accounts under one customer number told
apart only by the sub-account, a depot and a credit card that are missing from the SEPA list, owners'
names on a joint account, a dollar account, accounts that allow no statement, the other side's IBAN in
the ?31 field, which python-fints' MT940 reader adds to the front of the name, TANs typed from a photoTAN picture
or approved in an app, and accounts whose statement the bank fails to deliver.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal

from fints.client import FinTSOperations, NeedTANResponse
from fints.exceptions import FinTSClientPINError, FinTSUnsupportedOperation
from fints.formals import KTI1, Account3
from fints.models import Holding, SEPAAccount, Transaction
from fints.utils import mt940_to_array

from groschen import demo

PIN = "12345"
TAN = "246810"
TODAY = dt.date.today()


def day(n: int) -> dt.date:
    return TODAY - dt.timedelta(days=n)


@dataclass
class Booking:
    days_ago: int
    amount: str  # "-45.00"
    name: str = ""
    iban: str = ""
    purpose: str = ""
    text: str = "UEBERWEISUNG"


@dataclass
class SimAccount:
    number: str
    type: int  # FinTS account type: 1 Giro, 10 Spar, 20 Festgeld, 30 Depot, 50 credit card
    product: str
    iban: str | None = None
    sub: str | None = None
    currency: str = "EUR"
    owners: tuple[str, ...] = ("Alex Beispiel",)
    in_sepa_list: bool = True
    jobs: tuple[str, ...] = ("HKSAL", "HKKAZ", "HKCAZ")
    upd_iban: bool = True  # some banks leave the IBAN out of the UPD
    balance: str = "0.00"
    bookings: list[Booking] = field(default_factory=list)
    holdings: list[tuple[str, str, str, str]] = field(default_factory=list)  # isin, name, pieces, price
    broken: str | None = None  # "statement": the bank's statement for it can't be read


@dataclass
class SimBank:
    blz: str
    bic: str
    accounts: list[SimAccount]
    tan: str = "app"  # "app" (approve in the banking app), "typed" (photoTAN picture) or "none"
    tan_at_login: bool = True
    mt940: bool = True  # False: the bank only hands out camt.052 (HKCAZ)
    depot_jobs: bool = True  # whether the bank supports HKWPD at all
    approvals_needed: int = 2  # polls until an app approval goes through
    calls: list[str] = field(default_factory=list)

    def iban(self, number: str) -> str:
        return demo.iban(number, self.blz)


class _Method:
    def __init__(self, code: str, name: str, app: bool, description_required: str = "0"):
        self.security_function = code
        self.name = name
        self.tan_process = "2"
        self.decoupled_max_poll_number = 99 if app else None
        self.description_required = description_required


class _Medium:
    def __init__(self, name: str):
        self.tan_medium_name = name


class _NeedTAN(NeedTANResponse):
    def __init__(self, resume, decoupled: bool, challenge: str, picture: bytes | None = None):
        self.command_seg = None
        self.tan_request = None
        self.resume_method = None
        self.decoupled = decoupled
        self.challenge = challenge
        self.challenge_matrix = ("image/png", picture) if picture else None
        self.challenge_hhduc = None
        self.challenge_html = None
        self.challenge_raw = challenge
        self._resume = resume
        self.polls = 0


_banks: dict[str, SimBank] = {}


def install(monkeypatch, *banks: SimBank) -> None:
    """Every FinTS connection Groschen opens goes to one of these banks, chosen by Bankleitzahl."""
    import fints.client

    _banks.clear()
    for b in banks:
        _banks[b.blz] = b
    monkeypatch.setattr(fints.client, "FinTS3PinTanClient", SimClient)


class SimClient:
    """Stands in for fints.client.FinTS3PinTanClient."""

    def __init__(self, bank_code, login, pin, server, product_id=None, from_data=None):
        self.bank = _banks[bank_code]
        self.login, self.pin = login, pin
        self.from_data = from_data
        self.mechanism = None
        self.medium = None
        self.init_tan_response = None
        self.methods = {
            "942": _Method("942", "chipTAN manuell", app=False),
            "902": _Method("902", "photoTAN", app=False),
            "921": _Method("921", "pushTAN 2.0", app=True, description_required="2"),
        }

    # --- TAN methods --------------------------------------------------------------------
    def get_current_tan_mechanism(self):
        return self.mechanism

    def fetch_tan_mechanisms(self):
        self.mechanism = "942"  # python-fints takes the first one the bank lists

    def get_tan_mechanisms(self):
        if self.bank.tan == "typed":
            return {k: v for k, v in self.methods.items() if k != "921"}
        return self.methods

    def set_tan_mechanism(self, code):
        self.mechanism = code

    def get_tan_media(self):
        return None, [_Medium("Alex Handy"), _Medium("Altes Handy")]

    def set_tan_medium(self, medium):
        self.medium = medium.tan_medium_name

    # --- dialog -------------------------------------------------------------------------
    def __enter__(self):
        if self.pin != PIN:
            raise FinTSClientPINError("Error during dialog initialization, PIN wrong?")
        if self.bank.tan != "none" and self.bank.tan_at_login and not self.from_data:
            self.init_tan_response = self._need_tan(lambda: None)
        return self

    def __exit__(self, *exc):
        return False

    def deconstruct(self, including_private=False):
        return b"sim-state:" + self.bank.blz.encode()

    def _need_tan(self, resume):
        if self.bank.tan == "typed" or self.mechanism != "921":
            return _NeedTAN(resume, False, "Bitte scannen Sie die Grafik.", picture=b"\x89PNG-sim")
        return _NeedTAN(resume, True, "Bitte bestätigen Sie in Ihrer App.")

    def send_tan(self, response, tan):
        if response.decoupled:
            response.polls += 1
            if response.polls < self.bank.approvals_needed:
                return response
            return response._resume()
        if tan != TAN:
            raise FinTSClientPINError("9941 TAN ungültig")
        return response._resume()

    # --- accounts -----------------------------------------------------------------------
    def _find(self, acc: SEPAAccount) -> SimAccount:
        for a in self.bank.accounts:
            if acc.iban and a.iban == acc.iban:
                return a
        for a in self.bank.accounts:
            if not acc.iban and a.number == acc.accountnumber and (a.sub or None) == (acc.subaccount or None):
                return a
        raise AssertionError(f"the bank has no account {acc}")

    def get_sepa_accounts(self):
        self.bank.calls.append("HKSPA")
        return [
            SEPAAccount(iban=a.iban, bic=self.bank.bic, accountnumber=a.number, subaccount=a.sub, blz=self.bank.blz)
            for a in self.bank.accounts
            if a.in_sepa_list and a.iban
        ]

    def get_information(self):
        accounts = []
        for a in self.bank.accounts:
            jobs = set(a.jobs) | ({"HKWPD"} if a.type in range(30, 40) else set())
            accounts.append(
                {
                    "iban": a.iban if a.upd_iban else None,
                    "account_number": a.number,
                    "subaccount_number": a.sub,
                    "customer_id": "4711",
                    "type": a.type,
                    "currency": a.currency,
                    "owner_name": list(a.owners),
                    "product_name": a.product,
                    "supported_operations": {op: any(cmd in jobs for cmd in op.value) for op in FinTSOperations},
                }
            )
        return {"bank": {"name": self.bank.blz}, "accounts": accounts}

    def get_balance(self, acc):
        import mt940.models

        a = self._find(acc)
        KTI1.from_sepa_account(acc)  # what HKSAL7 sends: needs the IBAN and BIC
        self.bank.calls.append(f"HKSAL {a.product}")
        if "HKSAL" not in a.jobs:
            return None  # the bank answers 9xxx for this account; python-fints returns nothing
        value = Decimal(a.balance)
        status = "C" if value >= 0 else "D"
        return mt940.models.Balance(
            status, str(abs(value)), mt940.models.Date(TODAY.year, TODAY.month, TODAY.day), currency=a.currency
        )

    def get_transactions(self, acc, start_date=None, end_date=None, include_pending=False):
        a = self._find(acc)
        KTI1.from_sepa_account(acc)
        self.bank.calls.append(f"HKKAZ {a.product}")
        if not self.bank.mt940:
            if "HKCAZ" not in a.jobs:
                return []
            from fints.camt_parser import camt053_to_dict

            return [Transaction(t) for t in camt053_to_dict(_camt(self.bank, a, start_date))]
        if "HKKAZ" not in a.jobs:
            return []
        if a.broken == "statement":
            raise ValueError("Unexpected MT940 tag in statement")
        return mt940_to_array(_mt940(self.bank, a, start_date))

    def get_holdings(self, acc):
        a = self._find(acc)
        Account3.from_sepa_account(acc)  # what HKWPD6 sends: needs a BIC for the country code
        self.bank.calls.append(f"HKWPD {a.product}")
        if not self.bank.depot_jobs:
            raise FinTSUnsupportedOperation("No supported HIWPDS version found.")
        return [
            Holding(isin, name, Decimal(price), "EUR", TODAY, Decimal(pieces), Decimal(pieces) * Decimal(price), None)
            for isin, name, pieces, price in a.holdings
        ]


def _wrap(text: str, width: int = 27) -> list[str]:
    return [text[i : i + width] for i in range(0, len(text), width)] or [""]


def _mt940(bank: SimBank, a: SimAccount, since: dt.date | None) -> str:
    """A statement as banks send it over FinTS: :61: for the booking, :86: with ?-fields for the details."""
    lines = [":20:STARTUMS", f":25:{bank.blz}/{a.number}", ":28C:0", f":60F:C{TODAY:%y%m%d}{a.currency}0,00"]
    for b in a.bookings:
        when = day(b.days_ago)
        if since and when < since:
            continue
        value = Decimal(b.amount)
        mark = "C" if value >= 0 else "D"
        lines.append(f":61:{when:%y%m%d}{when:%m%d}{mark}{str(abs(value)).replace('.', ',')}NTRFNONREF")
        fields = ["166", f"?00{b.text}"]
        for n, part in enumerate(_wrap(f"SVWZ+{b.purpose}")[:10]):
            fields.append(f"?{20 + n}{part}")
        fields.append(f"?30{bank.bic}")
        if b.iban:
            fields.append(f"?31{b.iban}")
        name_parts = _wrap(b.name)
        fields.append(f"?32{name_parts[0]}")
        if len(name_parts) > 1:
            fields.append(f"?33{name_parts[1]}")
        lines.append(":86:" + "".join(fields))
    lines += [f":62F:C{TODAY:%y%m%d}{a.currency}0,00", "-"]
    return "\r\n".join(lines) + "\r\n"


def _camt(bank: SimBank, a: SimAccount, since: dt.date | None) -> bytes:
    """A camt.052 account report, the XML that replaces MT940 at some banks."""
    entries = []
    for b in a.bookings:
        when = day(b.days_ago)
        if since and when < since:
            continue
        value = Decimal(b.amount)
        credit = value >= 0
        party = "Dbtr" if credit else "Cdtr"
        account = "DbtrAcct" if credit else "CdtrAcct"
        entries.append(
            f"""<Ntry><Amt Ccy="{a.currency}">{abs(value)}</Amt><CdtDbtInd>{"CRDT" if credit else "DBIT"}</CdtDbtInd>
<Sts>BOOK</Sts><BookgDt><Dt>{when.isoformat()}</Dt></BookgDt><ValDt><Dt>{when.isoformat()}</Dt></ValDt>
<BkTxCd><Prtry><Cd>NTRF+166</Cd><Issr>DK</Issr></Prtry></BkTxCd>
<NtryDtls><TxDtls><RltdPties><{party}><Nm>{b.name}</Nm></{party}>
<{account}><Id><IBAN>{b.iban}</IBAN></Id></{account}></RltdPties>
<RmtInf><Ustrd>{b.purpose}</Ustrd></RmtInf></TxDtls></NtryDtls></Ntry>"""
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.052.001.08"><BkToCstmrAcctRpt>
<GrpHdr><MsgId>sim</MsgId><CreDtTm>{TODAY.isoformat()}T08:00:00</CreDtTm></GrpHdr>
<Rpt><Id>sim</Id><Acct><Id><IBAN>{a.iban}</IBAN></Id><Ccy>{a.currency}</Ccy></Acct>
{"".join(entries)}</Rpt></BkToCstmrAcctRpt></Document>""".encode()


# --- the banks ------------------------------------------------------------------------------
# Invented accounts and bookings. IBANs have correct check numbers so Groschen accepts them.

SHOP = demo.iban("3141592", "70150000")
EMPLOYER = demo.iban("2718281", "50040000")


def everyday(giro_iban_of_savings: str | None = None) -> list[Booking]:
    out = [
        Booking(3, "-45.00", "Stadtwerke Musterstadt", SHOP, "Abschlag Strom", "FOLGELASTSCHRIFT"),
        Booking(5, "2500.00", "Beispiel GmbH", EMPLOYER, "Gehalt", "LOHN GEHALT"),
        Booking(9, "-62.30", "Markt am Eck", "", "Kartenzahlung girocard", "KARTENZAHLUNG"),
    ]
    if giro_iban_of_savings:
        out.append(Booking(7, "-200.00", "Alex Beispiel", giro_iban_of_savings, "Sparen", "UEBERWEISUNG"))
    return out


def sparkasse() -> SimBank:
    b = SimBank(blz="37050198", bic="COLSDE33XXX", accounts=[])
    giro, spar = b.iban("1234567"), b.iban("31234567")
    b.accounts = [
        SimAccount("1234567", 1, "Giro Komfort", giro, balance="1830.70", bookings=everyday(spar)),
        SimAccount(
            "31234567",
            10,
            "S-Sparkonto",
            spar,
            balance="5200.00",
            bookings=[Booking(7, "200.00", "Alex Beispiel", giro, "Sparen")],
        ),
        # The Mastercard has no IBAN and no statement over FinTS, only its balance.
        SimAccount("5232123412341234", 50, "Mastercard Gold", in_sepa_list=False, jobs=("HKSAL",), balance="-312.40"),
    ]
    return b


def volksbank() -> SimBank:
    b = SimBank(blz="70090500", bic="GENODEF1S04", accounts=[])
    joint = b.iban("100200")
    b.accounts = [
        SimAccount(
            "100200",
            1,
            "Gemeinschaftskonto",
            joint,
            owners=("Alex Beispiel", "Kim Beispiel"),
            balance="3400.10",
            bookings=everyday(),
        ),
        SimAccount(
            "100200",
            1,
            "Fremdwährungskonto USD",
            b.iban("100227"),
            sub="27",
            currency="USD",
            balance="800.00",
            bookings=[Booking(4, "-19.99", "Cloud Tools Inc", "", "Monthly plan", "KARTENZAHLUNG")],
        ),
        SimAccount(
            "7002001",
            30,
            "VR-Depot",
            in_sepa_list=False,
            holdings=[("IE00BK5BQT80", "Vanguard FTSE All-World", "12.5", "131.40")],
        ),
    ]
    return b


def deutsche_bank() -> SimBank:
    """One customer number, told apart by the sub-account; the UPD carries no IBANs; photoTAN typed."""
    b = SimBank(blz="10070000", bic="DEUTDEBBXXX", accounts=[], tan="typed")
    giro = b.iban("123456700")
    spar = b.iban("123456701")
    b.accounts = [
        SimAccount("1234567", 1, "AktivKonto", giro, sub="00", upd_iban=False, balance="950.00", bookings=everyday(spar)),
        SimAccount(
            "1234567",
            10,
            "SparCard",
            spar,
            sub="01",
            upd_iban=False,
            balance="1200.00",
            bookings=[Booking(7, "200.00", "Alex Beispiel", giro, "Sparen")],
        ),
        SimAccount(
            "1234567",
            30,
            "maxblue Depot",
            sub="50",
            in_sepa_list=False,
            upd_iban=False,
            holdings=[("DE0005933931", "iShares Core DAX", "4", "182.10")],
        ),
    ]
    return b


def dkb() -> SimBank:
    """camt only (no MT940), a Visa card the bank keeps to its own job, a depot."""
    b = SimBank(blz="12030000", bic="BYLADEM1001", accounts=[], mt940=False)
    giro, tagesgeld = b.iban("1020304050"), b.iban("1020304068")
    b.accounts = [
        SimAccount("1020304050", 1, "Girokonto", giro, balance="2345.67", bookings=everyday(tagesgeld)),
        SimAccount(
            "1020304068",
            10,
            "Tagesgeld",
            tagesgeld,
            balance="10000.00",
            bookings=[Booking(7, "200.00", "Alex Beispiel", giro, "Sparen")],
        ),
        SimAccount("4930XXXXXXXX1234", 50, "DKB Visa Debitkarte", in_sepa_list=False, jobs=("DKKKU",)),
        SimAccount(
            "501234567",
            30,
            "Depot",
            in_sepa_list=False,
            holdings=[("IE00B4L5Y983", "iShares Core MSCI World", "20", "98.50")],
        ),
    ]
    return b


def comdirect() -> SimBank:
    """The Tagesgeld's statement can't be read this time; everything else must still come in."""
    b = SimBank(blz="20041111", bic="COBADEHDXXX", accounts=[])
    giro, tg = b.iban("123456000"), b.iban("123456001")
    b.accounts = [
        SimAccount("123456000", 1, "Girokonto", giro, balance="640.00", bookings=everyday(tg)),
        SimAccount("123456001", 10, "Tagesgeld PLUS-Konto", tg, balance="3000.00", broken="statement"),
        SimAccount(
            "123456080",
            30,
            "Depot",
            in_sepa_list=False,
            holdings=[("IE00BK5BQT80", "Vanguard FTSE All-World", "3", "131.40")],
        ),
    ]
    return b


def commerzbank() -> SimBank:
    """A Festgeld that only tells its balance, and a bank without depot jobs."""
    b = SimBank(blz="10040000", bic="COBADEFFXXX", accounts=[], depot_jobs=False)
    b.accounts = [
        SimAccount("1122334", 1, "Girokonto", b.iban("1122334"), balance="410.00", bookings=everyday()),
        SimAccount("1122334", 20, "Festgeld 12 Monate", b.iban("11223399"), sub="99", jobs=("HKSAL",), balance="15000.00"),
        SimAccount(
            "1122334",
            30,
            "Depot",
            sub="70",
            in_sepa_list=False,
            holdings=[("DE0005933931", "iShares Core DAX", "1", "182.10")],
        ),
    ]
    return b
