"""
VestiAI API v1 - Image Upload & Management Endpoints
"""
import uuid
from io import BytesIO
from typing import List
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User, UserImage
from app.schemas.all import UserImageResponse
from app.storage.r2 import storage

router = APIRouter(prefix="/uploads", tags=["uploads"])

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MIN_DIMENSION = 128


def sanitize_and_validate_image(data: bytes, as_png: bool = False) -> tuple[bytes, int, int, str, str]:
    """
    Validate image integrity & dimensions, apply EXIF orientation correction,
    and strip metadata before persisting. Saves binary/grayscale masks losslessly as PNG.
    """
    if len(data) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB}MB",
        )

    try:
        img = Image.open(BytesIO(data))
        img.verify()
        opened = Image.open(BytesIO(data))
        img = ImageOps.exif_transpose(opened) or opened
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or unsupported image file",
        )

    width, height = img.size
    if width < MIN_DIMENSION or height < MIN_DIMENSION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image is too small ({width}x{height}). Minimum {MIN_DIMENSION}x{MIN_DIMENSION}px required.",
        )

    if as_png:
        img = img.convert("L")
        output = BytesIO()
        img.save(output, format="PNG")
        return output.getvalue(), width, height, "png", "image/png"

    # Re-encode cleanly to strip EXIF / GPS metadata
    if img.mode in ("RGBA", "P", "LA"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        bg.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
        img = bg
    elif img.mode != "RGB":
        img = img.convert("RGB")

    output = BytesIO()
    img.save(output, format="JPEG", quality=92)
    clean_bytes = output.getvalue()
    return clean_bytes, width, height, "jpg", "image/jpeg"


async def _handle_upload(
    file: UploadFile,
    image_type: str,
    current_user: User,
    db: AsyncSession,
) -> dict:
    raw_ct = (file.content_type or "").split(";")[0].strip().lower()
    normalized_ct = "image/jpeg" if raw_ct == "image/jpg" else raw_ct
    if normalized_ct not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format {file.content_type}. Allowed: JPEG, PNG, WebP",
        )

    raw_data = await file.read()
    clean_data, width, height, ext, content_type = sanitize_and_validate_image(
        raw_data, as_png=(image_type == "mask")
    )

    image_id = uuid.uuid4()
    folder_map = {"person": "person-uploads", "garment": "garment-uploads", "mask": "mask-uploads"}
    folder = folder_map.get(image_type, "garment-uploads")
    storage_key = f"vestiai/users/{current_user.id}/{folder}/{image_id}.{ext}"

    storage.upload_bytes(storage_key, clean_data, content_type=content_type)

    user_image = UserImage(
        id=image_id,
        user_id=current_user.id,
        storage_key=storage_key,
        image_type=image_type,
        original_filename=file.filename,
        content_type=content_type,
        size_bytes=len(clean_data),
        width=width,
        height=height,
    )
    db.add(user_image)
    await db.flush()
    await db.refresh(user_image)

    return {
        "id": str(user_image.id),
        "storage_key": storage_key,
        "image_type": image_type,
        "width": width,
        "height": height,
        "content_type": content_type,
        "size_bytes": len(clean_data),
        "url": storage.get_access_url(storage_key),
    }


@router.post("/person", status_code=status.HTTP_201_CREATED)
async def upload_person_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload and validate a person photo for virtual try-on."""
    return await _handle_upload(file, "person", current_user, db)


@router.post("/garment", status_code=status.HTTP_201_CREATED)
async def upload_garment_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload and validate a garment reference image."""
    return await _handle_upload(file, "garment", current_user, db)


@router.post("/mask", status_code=status.HTTP_201_CREATED)
async def upload_mask_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload an optional binary clothing mask (white = replace region, black = preserve)."""
    return await _handle_upload(file, "mask", current_user, db)


@router.get("", response_model=List[UserImageResponse])
async def list_user_uploads(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List current user's uploaded person and garment photos."""
    stmt = (
        select(UserImage)
        .where(UserImage.user_id == current_user.id)
        .order_by(UserImage.created_at.desc())
    )
    images = (await db.execute(stmt)).scalars().all()
    return [
        UserImageResponse(
            id=img.id,
            storage_key=img.storage_key,
            image_type=img.image_type,
            original_filename=img.original_filename,
            content_type=img.content_type,
            size_bytes=img.size_bytes,
            width=img.width,
            height=img.height,
            url=storage.get_access_url(img.storage_key),
            created_at=img.created_at,
        )
        for img in images
    ]


@router.delete("/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_upload(
    image_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an uploaded image with strict ownership check."""
    stmt = select(UserImage).where(UserImage.id == image_id, UserImage.user_id == current_user.id)
    img = (await db.execute(stmt)).scalar_one_or_none()
    if not img:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")

    storage.delete_object(img.storage_key)
    await db.delete(img)
    return None
