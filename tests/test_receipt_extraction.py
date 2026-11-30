from app.services.ocr_engine import OCRLine
from app.services.receipt_extractor import extract_receipt


def test_extracts_labeled_receipt_fields_and_confidence():
    lines = [
        OCRLine("Amount EGP 500.00", 0.98),
        OCRLine("Reference Number: 123456789", 0.97),
        OCRLine("Date: 2026-11-30", 0.95),
        OCRLine("Time: 14:35", 0.91),
        OCRLine("Transfer successful", 0.93),
    ]
    data, confidence, warnings = extract_receipt(lines)

    assert data.amount == 500.0
    assert data.reference_number == "123456789"
    assert data.transaction_date == "2026-11-30"
    assert data.transaction_time == "14:35:00"
    assert data.transaction_status == "SUCCESS"
    assert confidence["amount"] == 0.98
    assert warnings and "does not verify payment" in warnings[-1]


def test_missing_fields_remain_null():
    data, confidence, _ = extract_receipt([OCRLine("InstaPay", 0.99)])
    assert data.amount is None
    assert data.reference_number is None
    assert confidence == {}


def test_ambiguous_values_remain_null_with_warning():
    lines = [OCRLine("Amount: 100 EGP", 0.9), OCRLine("Total: 200 EGP", 0.9)]
    data, _, warnings = extract_receipt(lines)
    assert data.amount is None
    assert data.receiver_name is None
    assert any("Multiple possible values" in warning for warning in warnings)


def test_low_confidence_value_is_not_returned():
    data, confidence, warnings = extract_receipt([OCRLine("Amount: 100 EGP", 0.2)])
    assert data.amount is None
    assert "amount" not in confidence
    assert any("Low OCR confidence" in warning for warning in warnings)


def test_extracts_sender_name_and_phone_from_labelled_line():
    data, _, _ = extract_receipt([OCRLine("Sender: Example Person 01012345678", 0.9)])
    assert data.sender_name == "Example Person"
    assert data.sender_identifier == "01012345678"


def test_does_not_take_next_reference_line_as_amount():
    lines = [
        OCRLine("Amount", 0.9),
        OCRLine("رقم المرجع ١٢٣٤٥٦٧٨٩", 0.9),
    ]
    data, _, _ = extract_receipt(lines)
    assert data.amount is None
    assert data.reference_number == "123456789"


def test_extracts_amount_on_following_numeric_line():
    data, _, _ = extract_receipt([OCRLine("Amount", 0.9), OCRLine("500.00 EGP", 0.9)])
    assert data.amount == 500.0
