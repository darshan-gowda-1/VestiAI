"""
VestiAI Shared Image Normalization & Validation Helpers for AI Providers
"""
from io import BytesIO
from typing import Optional
from PIL import Image, ImageOps


def _ensure_rgb(img: Image.Image) -> Image.Image:
    """Flatten alpha/indexed modes onto a crisp white RGB canvas."""
    if img.mode in ("RGBA", "P", "LA"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
        return background
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def inspect_image_size(raw_bytes: bytes) -> tuple[int, int]:
    """Return (width, height) after applying EXIF orientation."""
    opened = Image.open(BytesIO(raw_bytes))
    img = ImageOps.exif_transpose(opened) or opened
    return img.size


def normalize_to_jpeg(raw_bytes: bytes, max_dim: int = 2048, quality: int = 95) -> bytes:
    """Normalize input image (PNG/WebP/EXIF-rotated JPEG) into crisp 4:4:4 RGB JPEG bytes."""
    opened = Image.open(BytesIO(raw_bytes))
    img = _ensure_rgb(ImageOps.exif_transpose(opened) or opened)
    img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=quality, subsampling=0)
    return buf.getvalue()


def validate_and_format_output(
    data: bytes,
    provider_label: str = "AI provider",
    resolution: Optional[str] = None,
) -> bytes:
    """
    Verify provider response bytes decode as a real image and normalize to 4:4:4 JPEG.
    Applies bounded dimensions when resolution ('480p' or '720p') is specified.
    """
    if not data or len(data) < 1000:
        raise RuntimeError(f"{provider_label} returned an empty or truncated response")

    try:
        verified = Image.open(BytesIO(data))
        verified.verify()
        opened = Image.open(BytesIO(data))
        img = _ensure_rgb(ImageOps.exif_transpose(opened) or opened)
    except Exception as exc:
        raise RuntimeError(f"{provider_label} response is not a valid image: {exc}") from exc

    if resolution == "480p":
        img.thumbnail((720, 720), Image.Resampling.LANCZOS)
    elif resolution == "720p":
        img.thumbnail((1536, 1536), Image.Resampling.LANCZOS)

    out = BytesIO()
    img.save(out, format="JPEG", quality=95, subsampling=0)
    return out.getvalue()
