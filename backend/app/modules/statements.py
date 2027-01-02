"""Read a bank card statement and summarise it. Deterministic rules; nothing leaves this server.

Amounts are positive for money owed to the bank (purchases, charges) and negative for credits
(payments, refunds). Card numbers are masked before anything is returned.
"""
from __future__ import annotations

import csv
import io
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from statistics import median

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from ..core.errors import DomainError

MAX_BYTES, MAX_PAGES, MAX_ROWS = 5 * 1024 * 1024, 40, 3000
ZERO = Decimal("0.00")

# First match wins, so the specific charges come before the general "fee".
CHARGE_RULES = (
    ("interest", r"interest|finance charge|\bapr\b"),
    ("late_fee", r"late (payment )?(fee|charge)|overdue (fee|charge)"),
    ("annual_fee", r"annual (card )?(fee|charge)|membership fee|joining fee|renewal fee"),
    ("foreign_fee", r"(foreign|fx|forex|currency|international).{0,24}(fee|charge|markup|conversion)"),
    ("cash_advance_fee", r"cash (advance|withdrawal).{0,12}(fee|charge)"),
    ("over_limit_fee", r"over ?limit"),
    ("tax", r"\b(gst|igst|cgst|sgst|vat|service tax)\b"),
    ("other_fee", r"\bfee\b|\bcharges?\b|surcharge|penalty"),
)
CREDIT_WORDS = re.compile(
    r"payment received|payment - thank|thank you|autopay|refund|reversal|cashback|credit adj", re.I)
LIMIT_LINE = re.compile(r"(?:total\s+)?credit\s+limit\D{0,24}?(\d[\d.,' ]*\d)", re.I)
CARD_NUMBER = re.compile(r"(?<!\d)(?:[\dXx*][ -]?){11,18}\d(?!\d)")
DATE = r"(\d{1,4}[-/. ](?:\d{1,2}|[A-Za-z]{3,9})[-/. ]\d{2,4})"
PDF_ROW = re.compile(rf"^\s*{DATE}\s+(.+?)\s+[^\d\s-]{{0,3}}(-?\d[\d.,']*[.,]\d{{2}})\s*(CR|DR|Cr|Dr|-)?\s*$")


def mask(text: str) -> str:
    """Keep only the last four digits of anything shaped like a card or account number."""
    return CARD_NUMBER.sub(lambda m: "****" + re.sub(r"\D", "", m.group())[-4:], text)


def parse_amount(text: str) -> Decimal | None:
    """Accepts 1,234.56, 1.234,56, 1,23,456.00, (45.00), -45 and 45.00 CR."""
    value = text.strip()
    negative = value.startswith(("-", "(")) or value.upper().endswith(("CR", "-"))
    digits = re.sub(r"[^\d.,]", "", value).strip(".,")
    if not digits:
        return None
    separator = max(digits.rfind("."), digits.rfind(","))
    # A separator followed by one or two digits is the decimal point; otherwise it groups thousands.
    if separator >= 0 and 1 <= len(digits) - separator - 1 <= 2:
        digits = re.sub(r"[.,]", "", digits[:separator]) + "." + digits[separator + 1:]
    else:
        digits = re.sub(r"[.,]", "", digits)
    try:
        amount = Decimal(digits).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    if amount >= Decimal("1e12"):
        return None
    return -amount if negative else amount


def parse_date(text: str, month_first: bool) -> date | None:
    value = re.sub(r"[/. ]", "-", text.strip())
    numeric = ("%m-%d-%Y", "%m-%d-%y") if month_first else ("%d-%m-%Y", "%d-%m-%y")
    for pattern in ("%Y-%m-%d", *numeric, "%d-%b-%Y", "%d-%b-%y", "%d-%B-%Y"):
        try:
            found = datetime.strptime(value, pattern).date()
        except ValueError:
            continue
        if 2000 <= found.year <= 2100:
            return found
    return None


def _column(header: list[str], *names: str) -> int | None:
    for name in names:
        for index, cell in enumerate(header):
            if name in cell:
                return index
    return None


def _read_csv(content: bytes, month_first: bool) -> tuple[list[tuple], str]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    try:
        table = [row for row in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in row)]
    except csv.Error:
        raise DomainError("This CSV file could not be read", 422) from None
    for start, row in enumerate(table):
        header = [cell.strip().lower() for cell in row]
        on = _column(header, "transaction date", "txn date", "date")
        what = _column(header, "description", "narration", "details", "particulars", "merchant", "payee")
        debit, credit = _column(header, "debit", "withdrawal"), _column(header, "credit amount", "credit", "deposit")
        single = _column(header, "amount")
        if on is not None and what is not None and (single is not None or debit is not None):
            break
    else:
        raise DomainError("No header row with date, description and amount (or debit and credit) columns", 422)

    def cell(row: list[str], index: int | None) -> str:
        return row[index].strip() if index is not None and index < len(row) else ""

    rows = []
    for row in table[start + 1:]:
        day = parse_date(cell(row, on), month_first)
        if debit is not None:
            paid_out, paid_in = parse_amount(cell(row, debit)), parse_amount(cell(row, credit))
            amount = abs(paid_out) if paid_out else -abs(paid_in) if paid_in else None
        else:
            amount = parse_amount(cell(row, single))
        if day and amount:
            rows.append((day, cell(row, what), amount))
    if debit is None and rows and sum(a < 0 for _, _, a in rows) > len(rows) / 2:
        rows = [(d, t, -a) for d, t, a in rows]  # this bank writes purchases as negative numbers
    return rows, "\n".join(" ".join(row) for row in table[:start])


def _read_pdf(content: bytes, password: str, month_first: bool) -> tuple[list[tuple], str]:
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted and not reader.decrypt(password):
            raise DomainError("This PDF is password protected. Enter the statement password.", 422)
        if len(reader.pages) > MAX_PAGES:
            raise DomainError(f"Statements are limited to {MAX_PAGES} pages", 422)
        text = "\n".join(page.extract_text(extraction_mode="layout") or "" for page in reader.pages)
    except DomainError:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, RecursionError):
        raise DomainError("This PDF could not be read", 422) from None
    rows = []
    for line in text.splitlines():
        match = PDF_ROW.match(line)
        if not match:
            continue
        day, amount = parse_date(match[1], month_first), parse_amount(match[3])
        if day and amount:
            if (match[4] or "").upper() in {"CR", "-"}:
                amount = -abs(amount)
            rows.append((day, " ".join(match[2].split()), amount))
    return rows, text


def classify(description: str, amount: Decimal) -> str:
    """A charge type, "payment" for money credited, or "purchase"."""
    lowered = description.lower()
    charge = next((name for name, pattern in CHARGE_RULES if re.search(pattern, lowered)), None)
    if amount < 0:
        return "charge_refund" if charge else "payment"
    return charge or "purchase"


def read(content: bytes, password: str = "", month_first: bool = False) -> dict:
    """Parse one statement into masked transactions plus any credit limit printed on it."""
    if not content:
        raise DomainError("The file is empty", 422)
    is_pdf = content.startswith(b"%PDF-")
    if not is_pdf and b"\x00" in content[:4096]:
        raise DomainError("Upload a PDF or CSV statement", 422)
    rows, text = (_read_pdf(content, password, month_first) if is_pdf else _read_csv(content, month_first))
    if not rows:
        raise DomainError("No transactions were found. Scanned (image) PDFs are not supported; "
                          "download the CSV from your bank instead.", 422)
    if len(rows) > MAX_ROWS:
        raise DomainError(f"Statements are limited to {MAX_ROWS} transactions", 422)
    transactions = []
    for day, description, amount in sorted(rows, key=lambda r: r[0]):
        if amount > 0 and CREDIT_WORDS.search(description):
            amount = -amount
        transactions.append({"date": day.isoformat(), "description": mask(description)[:200],
                             "amount": str(amount), "type": classify(description, amount)})
    limit = LIMIT_LINE.search(text.replace(",,", ","))
    limit_amount = parse_amount(limit[1].replace(" ", "").replace("'", "")) if limit else None
    return {"file_type": "pdf" if is_pdf else "csv", "transactions": transactions,
            "credit_limit": str(limit_amount) if limit_amount and limit_amount > 0 else None}


def _merchant(description: str) -> str:
    """The description without reference numbers and dates, so monthly repeats compare equal."""
    words = re.sub(r"[^a-z ]", " ", re.sub(r"\S*\d\S*", " ", description.lower())).split()
    return " ".join(words[:4])


def combine(statements: list[list[dict]]) -> list[dict]:
    """Merge statements. Rows repeated across overlapping files count once; repeats within a file stay."""
    merged: Counter = Counter()
    for rows in statements:
        merged |= Counter((r["date"], r["description"], r["amount"], r["type"]) for r in rows)
    return [{"date": d, "description": t, "amount": a, "type": k} for d, t, a, k in sorted(merged.elements())]


def analyse(transactions: list[dict]) -> dict:
    charges: dict[str, Decimal] = defaultdict(lambda: ZERO)
    spent = paid = ZERO
    repeats: dict[str, list[tuple[date, Decimal, str]]] = defaultdict(list)
    for row in transactions:
        amount, kind = Decimal(row["amount"]), row["type"]
        if kind == "payment":
            paid += -amount
        elif kind == "purchase":
            spent += amount
            if _merchant(row["description"]):
                repeats[_merchant(row["description"])].append(
                    (date.fromisoformat(row["date"]), amount, row["description"]))
        elif kind == "charge_refund":
            charges["refunded"] += amount
        else:
            charges[kind] += amount

    regular = []
    for items in repeats.values():
        items.sort()
        if len({(d.year, d.month) for d, _, _ in items}) < 2:
            continue
        gaps = [(b[0] - a[0]).days for a, b in zip(items, items[1:], strict=False)]
        typical = median(a for _, a, _ in items)
        # About a month apart and about the same amount. Frequent shopping at one store fails both.
        if not 25 <= median(gaps) <= 35 or any(abs(a - typical) > typical * Decimal("0.15") for _, a, _ in items):
            continue
        regular.append({"name": items[-1][2], "typical_amount": str(Decimal(typical).quantize(ZERO)),
                        "times": len(items), "last_date": items[-1][0].isoformat()})

    total = sum(charges.values(), ZERO)
    return {
        "transaction_count": len(transactions),
        "period_start": transactions[0]["date"] if transactions else None,
        "period_end": transactions[-1]["date"] if transactions else None,
        "total_spend": str(spent), "total_paid": str(paid), "total_charges": str(total),
        "charges": [{"type": k, "amount": str(v)} for k, v in sorted(charges.items())],
        "charge_lines": [r for r in transactions if r["type"] not in {"purchase", "payment"}][-100:],
        "regular_payments": sorted(regular, key=lambda r: -Decimal(r["typical_amount"])),
    }
