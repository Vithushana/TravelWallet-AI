import re
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Any


class OCRUnavailableError(RuntimeError):
    pass


def _extract_lines(image_bytes: bytes) -> list[str]:
    try:
        from paddleocr import PaddleOCR
    except ImportError as error:
        raise OCRUnavailableError(
            "PaddleOCR is not installed. Install backend/requirements-ocr.txt and its model dependencies."
        ) from error

    with tempfile.NamedTemporaryFile(suffix=".receipt-image", delete=False) as image_file:
        image_file.write(image_bytes)
        image_path = Path(image_file.name)
    try:
        engine = PaddleOCR(use_angle_cls=True, lang="en")
        pages = engine.ocr(str(image_path), cls=True)
    finally:
        image_path.unlink(missing_ok=True)

    lines: list[str] = []
    for page in pages or []:
        for item in page or []:
            if isinstance(item, (list, tuple)) and len(item) > 1:
                details = item[1]
                if isinstance(details, (list, tuple)) and details and isinstance(details[0], str):
                    lines.append(details[0].strip())
    return [line for line in lines if line]


def parse_receipt_text(lines: list[str]) -> dict[str, Any]:
    joined = "\n".join(lines)
    currency_patterns = (
        (r"\bSGD\b|S\$", "SGD"),
        (r"\bLKR\b", "LKR"),
        (r"\bUSD\b|US\$", "USD"),
        (r"\bMYR\b", "MYR"),
        (r"\bINR\b|₹", "INR"),
        (r"\bEUR\b|€", "EUR"),
        (r"\bGBP\b|£", "GBP"),
        (r"\bAUD\b", "AUD"),
        (r"\bTHB\b|฿", "THB"),
        (r"\bJPY\b|¥", "JPY"),
    )
    currency = next(
        (code for pattern, code in currency_patterns if re.search(pattern, joined, re.IGNORECASE)),
        None,
    )
    amount_pattern = re.compile(r"(?<!\w)(\d{1,8}(?:,\d{3})*(?:\.\d{1,2})?)(?!\w)")
    amounts: list[tuple[str, Decimal]] = []
    for line in lines:
        for match in amount_pattern.finditer(line):
            try:
                amounts.append((line, Decimal(match.group(1).replace(",", ""))))
            except ArithmeticError:
                continue
    total_candidates = [
        amount
        for line, amount in amounts
        if re.search(r"\b(total|amount due|grand total|balance due)\b", line, re.IGNORECASE)
    ]
    total = max(total_candidates or [amount for _, amount in amounts], default=None)
    tax = next(
        (
            amount
            for line, amount in amounts
            if re.search(r"\b(tax|gst|vat)\b", line, re.IGNORECASE)
        ),
        None,
    )
    date_match = re.search(
        r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b",
        joined,
    )
    return {
        "merchant": lines[0][:120] if lines else None,
        "date_text": date_match.group(0) if date_match else None,
        "total_amount": str(total) if total is not None else None,
        "currency": currency,
        "tax_amount": str(tax) if tax is not None else None,
        "items": lines[1:61],
        "raw_text": joined[:12000],
        "requires_review": True,
    }


def scan_receipt(image_bytes: bytes) -> dict[str, Any]:
    lines = _extract_lines(image_bytes)
    if not lines:
        return {
            "merchant": None,
            "date_text": None,
            "total_amount": None,
            "currency": None,
            "tax_amount": None,
            "items": [],
            "raw_text": "",
            "requires_review": True,
        }
    return parse_receipt_text(lines)
