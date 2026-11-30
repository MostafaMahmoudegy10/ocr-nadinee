from decimal import Decimal

from app.services.normalization import (
    normalize_digits,
    parse_amount,
    parse_date,
    parse_reference,
    parse_time,
)


def test_normalizes_arabic_indic_and_persian_digits():
    assert normalize_digits("١٢٣٤٥٦٧٨٩٠ ۱۲۳۴۵۶۷۸۹۰") == "1234567890 1234567890"


def test_keeps_english_digits_unchanged():
    assert normalize_digits("Ref 1234567890") == "Ref 1234567890"


def test_parses_egyptian_amount_formats():
    assert parse_amount("EGP 1,234.50") == Decimal("1234.50")
    assert parse_amount("١٬٢٣٤٫٥٠ جنيه") == Decimal("1234.50")


def test_parses_iso_and_unambiguous_local_date():
    assert parse_date("2026-11-30") == "2026-11-30"
    assert parse_date("30/11/2026") == "2026-11-30"
    assert parse_date("05/06/2026") is None


def test_parses_time_and_rejects_invalid_time():
    assert parse_time("14:35") == "14:35:00"
    assert parse_time("٢:٣٥:٢٠ م") == "14:35:20"
    assert parse_time("25:70") is None


def test_reference_parser_rejects_phone_like_lengths():
    assert parse_reference("123456789") == "123456789"
    assert parse_reference("01012345678") is None
    assert parse_reference("30/11/2026") is None
