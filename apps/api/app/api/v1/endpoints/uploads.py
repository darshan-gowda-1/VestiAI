"""
VestiAI API v1 - Image Upload Endpoints
"""
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession
from PIL import Image
from io import BytesIO

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User, UserImage
from app.storage.r2 import storage

router = APIRouter(prefix="/uploads", tags=["uploads"])

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}


def validate_image_bytes(data: bytes) -> tuple[int, int, str]:
    """Validate image bytes, check dimensions, and verify file integrity."""
    if len(data) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB}MB",
        )

    try:
        img = Image.open(BytesIO(data))
        img.verify()
        # Re-open for size (verify closes or invalidates some attributes)
        img = Image.open(BytesIO(data))
        width, height = img.size
        img_format = img.format.lower() if img.format else "jpeg"
        return width, height, img_format
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or invalid image file",
        )


@router.post("/person", status_code=status.HTTP_201_CREATED)
async def upload_person_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload and validate a person photo for virtual try-on."""
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format {file.content_type}. Allowed: JPEG, PNG, WebP",
        )

    data = await file.read()
    width, height, img_format = validate_image_bytes(data)

    image_id = uuid.uuid4()
    storage_key = f"vestiai/users/{current_user.id}/person-uploads/{image_id}.{img_format}"

    # If R2 is configured, upload bytes
    if storage.is_configured:
        storage.upload_bytes(storage_key, data, content_type=file.content_type)

    user_image = UserImage(
        id=image_id,
        user_id=current_user.id,
        storage_key=storage_key,
        image_type="person",
        original_filename=file.filename,
        content_type=file.content_type,
        size_bytes=len(data),
        width=width,
        height=height,
    )
    db.add(user_image)
    await db.flush()
    await db.refresh(user_image)

    return {
        "id": str(user_image.id),
        "storage_key": storage_key,
        "width": width,
        "height": height,
        "content_type": file.content_type,
        "size_bytes": len(data),
    }


@router.post("/garment", status_code=status.HTTP_201_CREATED)
async def upload_garment_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload and validate a garment reference image."""
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format {file.content_type}. Allowed: JPEG, PNG, WebP",
        )

    data = await file.read()
    width, height, img_format = validate_image_bytes(data)

    image_id = uuid.uuid4()
    storage_key = f"vestiai/users/{current_user.id}/garment-uploads/{image_id}.{img_format}"

    if storage.is_configured:
        storage.upload_bytes(storage_key, data, content_type=file.content_type)

    user_image = UserImage(
        id=image_id,
        user_id=current_user.id,
        storage_key=storage_key,
        image_type="garment",
        original_filename=file.filename,
        content_type=file.content_type,
        size_bytes=len(data),
        width=width,
        height=height,
    )
    db.add(user_image)
    await db.flush()
    await db.refresh(user_image)

    return {
        "id": str(user_image.id),
        "storage_key": storage_key,
        "width": width,
        "height": height,
        "content_type": file.content_type,
        "size_bytes": len(data),
    }
