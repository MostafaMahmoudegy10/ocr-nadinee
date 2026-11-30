import re
from dataclasses import dataclass
from decimal import Decimal

from app.services.normalization import (
    normalize_digits,
    normalize_label,
    parse_amount,
    parse_date,
    parse_reference,
    parse_time,
)
from app.services.ocr_engine import OCRLine
from app.schemas.receipt import ReceiptData

_AMOUNT_LABELS = ("amount", "total", "transferamount", "المبلغ", "قيمه", "اجمالي", "المبلغالمحول")
_REFERENCE_LABELS = (
    "referencenumber", "reference", "refno", "transactionid", "transactionnumber",
    "رقمالمرجع", "الرقمالمرجعي", "رقمالعمليه", "معرفالمعامله", "مرجع",
)
_DATE_LABELS = ("date", "transactiondate", "التاريخ", "تاريخالعمليه")
_TIME_LABELS = ("time", "transactiontime", "الوقت", "وقتالعمليه")
_SENDER_LABELS = ("sender", "from", "sendername", "المرسل", "من")
_RECEIVER_LABELS = ("receiver", "to", "receivername", "المستلم", "الي")
_SUCCESS = ("successful", "success", "completed", "تمتبنجاح", "ناجحه", "ناجح", "تمت")
_PENDING = ("pending", "قيدالمعالجة", "قيدالمراجعه", "معلقه")
_FAILED = ("failed", "failure", "declined", "فشلت", "مرفوضه", "فشل")
_TRANSFER = ("transfer", "تحويل", "حواله")
_PAYMENT = ("payment", "دفع", "مدفوعات")
_PHONE = re.compile(r"(?<!\d)(?:\+?20|0)?1[0125]\d{8}(?!\d)")
_CURRENCY = re.compile(r"\b(EGP|LE|L\.E\.)\b|جنيه|جنيهات", re.IGNORECASE)


@dataclass(frozen=True)
class Candidate:
    value: object
    confidence: float | None
    line: str


def _contains_label(text: str, labels: tuple[str, ...]) -> bool:
    normalized = normalize_label(text)
    short_tokens = {normalize_label(token) for token in re.findall(r"\w+", text)}
    return any(
        (label in normalized if len(label) > 3 else label in short_tokens)
        for label in labels
    )


def _line_value(text: str) -> str:
    if re.search(r"[:：]", text):
        return re.split(r"[:：]", text, maxsplit=1)[1].strip()
    label_pattern = (
        r"^\s*(?:reference\s*(?:number|no\.?)?|ref(?:erence)?\s*(?:no\.?)?|"
        r"transaction\s*(?:id|number)|amount|total|transfer\s*amount|date|"
        r"transaction\s*date|time|transaction\s*time|"
        r"رقم\s*(?:المرجع|المرجعي|العملية|العمليه)|معرف\s*المعاملة|"
        r"المبلغ\s*المحول|المبلغ|قيمة|قيمه|إجمالي|اجمالي|التاريخ|تاريخ\s*العملية|"
        r"الوقت|وقت\s*العملية)\s*[-–]?\s*"
    )
    match = re.match(label_pattern, text, re.IGNORECASE)
    return text[match.end():].strip(" \t:-：") if match else ""


def _safe_following_value(field: str, text: str) -> bool:
    other_labels = {
        "referenceNumber": _REFERENCE_LABELS,
        "amount": _AMOUNT_LABELS,
        "transactionDate": _DATE_LABELS,
        "transactionTime": _TIME_LABELS,
    }
    if any(
        _contains_label(text, labels)
        for other_field, labels in other_labels.items()
        if other_field != field
    ):
        return False

    normalized = normalize_digits(text)
    if field == "amount":
        without_currency = re.sub(r"EGP|L\.?E\.?|جنيهات?|جنيه", "", normalized, flags=re.IGNORECASE)
        tokens = re.findall(r"\d+(?:[\s,٬.٫]\d+)*", without_currency)
        return len(tokens) == 1 and bool(re.fullmatch(r"[\d\s,٬.٫'’]+", without_currency.strip()))
    if field == "transactionDate":
        return parse_date(normalized) is not None
    if field == "transactionTime":
        return parse_time(normalized) is not None
    return parse_reference(normalized) is not None


def _select(
    field: str,
    candidates: list[Candidate],
    warnings: list[str],
) -> Candidate | None:
    distinct: dict[str, Candidate] = {}
    for candidate in candidates:
        distinct.setdefault(str(candidate.value), candidate)
    if len(distinct) > 1:
        warnings.append(f"Multiple possible values were found for {field}; the field was left null.")
        return None
    return next(iter(distinct.values()), None)


def extract_receipt(lines: list[OCRLine], minimum_confidence: float = 0.35) -> tuple[ReceiptData, dict[str, float], list[str]]:
    warnings: list[str] = []
    usable = [line for line in lines if line.text.strip()]
    if not usable:
        return ReceiptData(), {}, ["No text was detected in the image."]

    candidates: dict[str, list[Candidate]] = {
        "referenceNumber": [], "amount": [], "currency": [], "transactionDate": [],
        "transactionTime": [], "senderName": [], "senderIdentifier": [],
        "receiverName": [], "receiverIdentifier": [], "transactionStatus": [], "transactionType": [],
    }

    def add(field: str, value: object | None, line: OCRLine) -> None:
        if value is not None and (line.confidence is None or line.confidence >= minimum_confidence):
            candidates[field].append(Candidate(value, line.confidence, line.text))
        elif value is not None:
            warnings.append(f"Low OCR confidence; {field} was left null.")

    for index, line in enumerate(usable):
        text = line.text.strip()
        normalized_digits = normalize_digits(text)
        next_line = usable[index + 1] if index + 1 < len(usable) else None

        for label_set, parser, field in (
            (_REFERENCE_LABELS, parse_reference, "referenceNumber"),
            (_AMOUNT_LABELS, parse_amount, "amount"),
            (_DATE_LABELS, parse_date, "transactionDate"),
            (_TIME_LABELS, parse_time, "transactionTime"),
        ):
            if _contains_label(text, label_set):
                value_text = _line_value(text)
                value = parser(value_text or text)
                source_line = line
                if value is None and next_line is not None and _safe_following_value(field, next_line.text):
                    value = parser(next_line.text)
                    source_line = next_line
                add(field, value, source_line)

        if not _contains_label(text, _DATE_LABELS):
            add("transactionDate", parse_date(normalized_digits), line)
        if not _contains_label(text, _TIME_LABELS):
            add("transactionTime", parse_time(normalized_digits), line)

        if _CURRENCY.search(text):
            candidates["currency"].append(Candidate("EGP", line.confidence, text))

        if _contains_label(text, _SENDER_LABELS):
            value = _line_value(text)
            identifier = _PHONE.search(normalize_digits(value or text))
            if identifier:
                add("senderIdentifier", identifier.group(), line)
                value = value[:identifier.start()] + value[identifier.end():]
            if value.strip(" \t-–:"):
                add("senderName", value.strip(" \t-–:"), line)
            elif next_line and next_line.text.strip():
                identifier = _PHONE.search(normalize_digits(next_line.text))
                if identifier:
                    add("senderIdentifier", identifier.group(), next_line)
                else:
                    add("senderName", next_line.text.strip(), next_line)

        if _contains_label(text, _RECEIVER_LABELS):
            value = _line_value(text)
            identifier = _PHONE.search(normalize_digits(value or text))
            if identifier:
                add("receiverIdentifier", identifier.group(), line)
                value = value[:identifier.start()] + value[identifier.end():]
            if value.strip(" \t-–:"):
                add("receiverName", value.strip(" \t-–:"), line)
            elif next_line and next_line.text.strip():
                identifier = _PHONE.search(normalize_digits(next_line.text))
                if identifier:
                    add("receiverIdentifier", identifier.group(), next_line)
                else:
                    add("receiverName", next_line.text.strip(), next_line)

        normalized = normalize_label(text)
        if any(word in normalized for word in _SUCCESS):
            add("transactionStatus", "SUCCESS", line)
        if any(word in normalized for word in _PENDING):
            add("transactionStatus", "PENDING", line)
        if any(word in normalized for word in _FAILED):
            add("transactionStatus", "FAILED", line)
        if any(word in normalized for word in _TRANSFER):
            add("transactionType", "TRANSFER", line)
        if any(word in normalized for word in _PAYMENT):
            add("transactionType", "PAYMENT", line)

        # A reference number is only considered in explicit reference-label context.
        if not _contains_label(text, _REFERENCE_LABELS):
            continue

    selected: dict[str, Candidate | None] = {}
    for field, values in candidates.items():
        selected[field] = _select(field, values, warnings)

    output: dict[str, object | None] = {
        field: candidate.value if candidate else None for field, candidate in selected.items()
    }
    if output["amount"] is not None:
        output["amount"] = float(Decimal(output["amount"]))

    if output["transactionStatus"] is not None:
        warnings.append(
            "Transaction status is text extracted from the receipt; OCR does not verify payment or receipt authenticity."
        )
    if not any(output.values()):
        warnings.append("Text was detected, but no transaction fields could be extracted confidently.")

    confidence = {
        field: candidate.confidence
        for field, candidate in selected.items()
        if candidate is not None and candidate.confidence is not None
    }
    return ReceiptData(**output), confidence, list(dict.fromkeys(warnings))
