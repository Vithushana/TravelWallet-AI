import base64
import hashlib
import logging
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from gridfs import GridFSBucket
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.database.mongo import get_database
from app.models.serialization import serialize_document
from app.routes.transactions import _transaction_document
from app.schemas.receipts import ReceiptConfirmRequest
from app.schemas.transactions import TransactionCreate
from app.services.ocr import OCRUnavailableError, scan_receipt
from app.utils.security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/receipts", tags=["receipts"])
MAX_RECEIPT_BYTES = 8 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _valid_image(content_type: str, data: bytes) -> bool:
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def _parse_ocr_date(date_text: str | None) -> datetime | None:
    if not date_text:
        return None
    formats = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%m-%d-%Y", "%d/%m/%y")
    for date_format in formats:
        try:
            return datetime.strptime(date_text, date_format).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


@router.get("")
def list_receipts(
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    return [
        serialize_document(receipt)
        for receipt in database.receipts.find({"user_id": user["_id"]}).sort("created_at", -1).limit(100)
    ]


@router.post("/scan", status_code=status.HTTP_201_CREATED)
async def scan_uploaded_receipt(
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Upload a JPEG, PNG, or WebP receipt image.")
    image = await file.read(MAX_RECEIPT_BYTES + 1)
    if len(image) > MAX_RECEIPT_BYTES:
        raise HTTPException(status_code=413, detail="Receipt images must be 8 MB or smaller.")
    if not _valid_image(file.content_type or "", image):
        raise HTTPException(status_code=415, detail="The uploaded file does not match an allowed image format.")

    content_hash = hashlib.sha256(image).hexdigest()
    existing = database.receipts.find_one({"user_id": user["_id"], "content_hash": content_hash})
    if existing:
        raise HTTPException(
            status_code=409,
            detail={"message": "A receipt with identical image content already exists.", "receipt_id": str(existing["_id"])},
        )
    try:
        extracted = scan_receipt(image)
    except OCRUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except (OSError, RuntimeError, ValueError) as error:
        logger.warning("PaddleOCR processing failed (%s).", type(error).__name__)
        raise HTTPException(status_code=503, detail="Receipt OCR could not process this image.") from error

    file_id = GridFSBucket(database, bucket_name="private_receipts").upload_from_stream(
        f"{user['_id']}/{content_hash}",
        BytesIO(image),
        metadata={"user_id": user["_id"], "content_type": file.content_type},
    )
    date_value = _parse_ocr_date(extracted["date_text"])
    now = datetime.now(timezone.utc)
    receipt = {
        "user_id": user["_id"],
        "file_id": file_id,
        "content_hash": content_hash,
        "merchant": extracted["merchant"],
        "receipt_date": date_value,
        "extracted_data": extracted,
        "review_status": "pending",
        "transaction_id": None,
        "created_at": now,
        "updated_at": now,
    }
    receipt["_id"] = database.receipts.insert_one(receipt).inserted_id
    return serialize_document(receipt)


@router.post("/{receipt_id}/confirm", status_code=status.HTTP_201_CREATED)
def confirm_receipt(
    receipt_id: str,
    payload: ReceiptConfirmRequest,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(receipt_id):
        raise HTTPException(status_code=404, detail="Receipt draft not found.")
    receipt = database.receipts.find_one(
        {"_id": ObjectId(receipt_id), "user_id": user["_id"]}
    )
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt draft not found.")
    if receipt.get("review_status") == "confirmed" and receipt.get("transaction_id"):
        existing_transaction = database.transactions.find_one(
            {"_id": receipt["transaction_id"], "user_id": user["_id"]}
        )
        if existing_transaction:
            return serialize_document(existing_transaction)
    if receipt.get("review_status") != "pending":
        raise HTTPException(status_code=409, detail="Receipt is already being processed.")

    claimed = database.receipts.update_one(
        {"_id": receipt["_id"], "user_id": user["_id"], "review_status": "pending"},
        {"$set": {"review_status": "confirming", "updated_at": datetime.now(timezone.utc)}},
    )
    if claimed.modified_count != 1:
        raise HTTPException(status_code=409, detail="Receipt has already been confirmed.")
    transaction_payload = TransactionCreate(
        kind="expense",
        amount=payload.amount,
        currency=payload.currency,
        exchange_rate=payload.exchange_rate,
        description=payload.merchant,
        category=payload.category,
        occurred_at=payload.occurred_at,
        payment_method=payload.payment_method,
    )
    try:
        transaction = _transaction_document(transaction_payload, user, database)
        transaction["receipt_id"] = receipt["_id"]
        transaction["_id"] = database.transactions.insert_one(transaction).inserted_id
    except (HTTPException, DuplicateKeyError, PyMongoError):
        database.receipts.update_one(
            {"_id": receipt["_id"], "user_id": user["_id"], "review_status": "confirming"},
            {"$set": {"review_status": "pending", "updated_at": datetime.now(timezone.utc)}},
        )
        raise

    database.receipts.update_one(
        {"_id": receipt["_id"], "user_id": user["_id"], "review_status": "confirming"},
        {
            "$set": {
                "review_status": "confirmed",
                "transaction_id": transaction["_id"],
                "merchant": payload.merchant,
                "receipt_date": payload.occurred_at,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
    return serialize_document(transaction)


@router.get("/{receipt_id}/image")
def get_receipt_image(
    receipt_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    if not ObjectId.is_valid(receipt_id):
        raise HTTPException(status_code=404, detail="Receipt not found.")
    receipt = database.receipts.find_one(
        {"_id": ObjectId(receipt_id), "user_id": user["_id"]}
    )
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    stored = GridFSBucket(database, bucket_name="private_receipts").open_download_stream(
        receipt["file_id"]
    )
    content_type = stored.metadata.get("content_type", "application/octet-stream")
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Stored receipt format is not supported.")
    return {
        "content_type": content_type,
        "image_base64": base64.b64encode(stored.read()).decode("ascii"),
    }
