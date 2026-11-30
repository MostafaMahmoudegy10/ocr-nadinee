import re
import unicodedata
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation

_DIGIT_TRANSLATION = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
    "01234567890123456789",
)
_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_LABEL_CHARACTERS = re.compile(r"[\W_]+", re.UNICODE)


def normalize_digits(value: str) -> str:
    return value.translate(_DIGIT_TRANSLATION)


def normalize_label(value: str) -> str:
    value = unicodedata.normalize("NFKC", value)
    value = _DIACRITICS.sub("", value).replace("\u0640", "")
    value = value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
    return _LABEL_CHARACTERS.sub("", value.translate(_DIGIT_TRANSLATION)).casefold()


def parse_amount(value: str) -> Decimal | None:
    normalized = normalize_digits(value).replace("\u066c", ",").replace("\u066b", ".")
    normalized = normalized.replace("\u00a0", " ").strip()
    match = re.search(r"(?<!\d)(\d[\d\s,.'’]*\d|\d)(?!\d)", normalized)
    if not match:
        return None

    number = match.group(1).replace(" ", "").replace("'", "").replace("’", "")
    comma, dot = number.rfind(","), number.rfind(".")
    if comma >= 0 and dot >= 0:
        decimal_separator = "," if comma > dot else "."
        grouping_separator = "." if decimal_separator == "," else ","
        number = number.replace(grouping_separator, "")
        number = number.replace(decimal_separator, ".")
    elif comma >= 0 or dot >= 0:
        separator = "," if comma >= 0 else "."
        parts = number.split(separator)
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            number = ".".join(parts)
        else:
            number = "".join(parts)

    try:
        return Decimal(number)
    except InvalidOperation:
        return None


def parse_date(value: str) -> str | None:
    normalized = normalize_digits(value)
    candidates = re.findall(r"(?<!\d)(\d{1,4}[./\-]\d{1,2}[./\-]\d{1,4})(?!\d)", normalized)
    for candidate in candidates:
        parts = re.split(r"[./\-]", candidate)
        try:
            if len(parts[0]) == 4:
                parsed = date(int(parts[0]), int(parts[1]), int(parts[2]))
            elif len(parts[2]) == 4:
                first, second, year = map(int, parts)
                if first > 12:
                    parsed = date(year, second, first)
                elif second > 12:
                    parsed = date(year, first, second)
                else:
                    continue
            else:
                continue
        except ValueError:
            continue
        return parsed.isoformat()
    return None


def parse_time(value: str) -> str | None:
    normalized = normalize_digits(value).upper().replace("م", "PM").replace("ص", "AM")
    match = re.search(r"(?<!\d)(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(AM|PM)?(?!\d)", normalized)
    if not match:
        return None
    hour, minute, second = int(match.group(1)), int(match.group(2)), int(match.group(3) or 0)
    suffix = match.group(4)
    if suffix:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if suffix == "PM" else 0)
    try:
        return time(hour, minute, second).isoformat()
    except ValueError:
        return None


def parse_reference(value: str) -> str | None:
    normalized = normalize_digits(value)
    candidate = re.sub(r"[\s\-+]", "", normalized)
    if not re.fullmatch(r"[A-Za-z0-9]{6,24}", candidate):
        return None
    if re.fullmatch(r"\d{1,4}[./-]\d{1,2}[./-]\d{1,4}", normalized.strip()):
        return None
    if candidate.isdigit() and re.fullmatch(r"(?:0?1[0125]\d{8}|201[0125]\d{8})", candidate):
        return None
    return candidate
