"""
VestiAI Pydantic Schemas - Auth, Users, Uploads, TryOn, Product, E-Commerce, Analytics
"""
import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ── Auth & User Schemas ──────────────────────────────────────
class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=100)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConsentCreateRequest(BaseModel):
    consent_type: str = Field("ai_photo_processing", max_length=50)
    policy_version: str = Field("1.0.0", max_length=20)


class ConsentResponse(BaseModel):
    id: uuid.UUID
    consent_type: str
    policy_version: str
    accepted_at: datetime
    revoked_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# ── Upload Schemas ───────────────────────────────────────────
class UserImageResponse(BaseModel):
    id: uuid.UUID
    storage_key: str
    image_type: str
    original_filename: Optional[str] = None
    content_type: str
    size_bytes: int
    width: Optional[int] = None
    height: Optional[int] = None
    url: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ── Try-On & Image-to-Video Schemas ──────────────────────────
class TryOnCreateRequest(BaseModel):
    person_image_id: uuid.UUID
    garment_image_id: Optional[uuid.UUID] = None
    mask_image_id: Optional[uuid.UUID] = None
    product_id: Optional[uuid.UUID] = None
    category: str = Field(..., pattern="^(tshirt|shirt|jacket|dress|trousers|skirt)$")
    resolution: str = Field("720p", pattern="^(480p|720p)$")
    garment_note: Optional[str] = Field(None, max_length=240)
    leffa_model_type: str = Field("auto", pattern="^(auto|viton_hd|dress_code)$")
    ref_acceleration: bool = False
    repaint: bool = False
    preprocess_garment: bool = False
    steps: int = Field(35, ge=10, le=80)
    scale: float = Field(2.5, ge=0.0, le=14.0)
    seed: int = Field(42, ge=-1, le=2147483647)


class TryOnAnimateRequest(BaseModel):
    motion_style: str = Field("runway", pattern="^(runway|orbit|breeze|morph)$")
    num_frames: int = Field(14, ge=8, le=25)
    fps: int = Field(7, ge=4, le=24)
    motion_bucket_id: int = Field(96, ge=10, le=255)


class TryOnResultResponse(BaseModel):
    id: uuid.UUID
    result_storage_key: str
    result_url: Optional[str] = None
    densepose_url: Optional[str] = None
    mask_url: Optional[str] = None
    video_url: Optional[str] = None
    video_provider: Optional[str] = None
    video_status: str = "none"
    video_error: Optional[str] = None
    video_generation_time_ms: Optional[int] = None
    background_ssim: Optional[float] = None
    background_psnr: Optional[float] = None
    leffa_model_variant: Optional[str] = None
    inference_breakdown: Optional[dict[str, float]] = None
    generation_time_ms: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TryOnJobResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    person_image_id: uuid.UUID
    garment_image_id: Optional[uuid.UUID] = None
    product_id: Optional[uuid.UUID] = None
    category: str
    status: str
    provider: str
    model_name: str
    resolution: str
    converted_to_cart: bool = False
    queued_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    person_url: Optional[str] = None
    garment_url: Optional[str] = None
    result: Optional[TryOnResultResponse] = None

    model_config = ConfigDict(from_attributes=True)


# ── Product & E-Commerce Schemas ─────────────────────────────
class ProductColorOption(BaseModel):
    name: str
    hex: str


class ProductImageResponse(BaseModel):
    id: uuid.UUID
    storage_key: str
    is_primary: bool
    sort_order: int
    url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ProductReviewCreate(BaseModel):
    author_name: Optional[str] = Field(None, min_length=2, max_length=100)
    rating: int = Field(..., ge=1, le=5)
    fit_feedback: str = Field("True to Size", pattern="^(True to Size|Runs Small|Runs Large)$")
    comment: str = Field(..., min_length=4, max_length=800)


class ProductReviewResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    author_name: str
    rating: int
    fit_feedback: str
    comment: str
    verified_tryon: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProductResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: Optional[str] = None
    gender: str = "unisex"
    brand: str = "VestiAI Atelier"
    description: Optional[str] = None
    material: Optional[str] = None
    fit_type: str = "Tailored"
    care_instructions: Optional[str] = None
    sizes: List[str] = ["XS", "S", "M", "L", "XL"]
    colors: List[ProductColorOption] = []
    stock_count: int = 24
    rating_avg: float = 4.9
    review_count: int = 0
    is_featured: bool = False
    category_id: Optional[uuid.UUID] = None
    category_slug: Optional[str] = None
    category_name: Optional[str] = None
    price: Optional[float] = None
    status: str
    images: List[ProductImageResponse] = []
    reviews: List[ProductReviewResponse] = []
    size_chart: List[dict[str, float | str]] = []
    fit_summary: dict[str, int] = {}
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CategoryResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class GuestMergeRequest(BaseModel):
    guest_token: str = Field(..., min_length=10)


class GuestMergeResponse(BaseModel):
    merged_cart_items: int
    merged_wishlist_items: int
class CartAddRequest(BaseModel):
    product_id: uuid.UUID
    size: str = Field("M", min_length=1, max_length=16)
    color_name: str = Field("Atelier Default", min_length=1, max_length=60)
    quantity: int = Field(1, ge=1, le=10)
    tryon_job_id: Optional[uuid.UUID] = None


class CartUpdateRequest(BaseModel):
    quantity: int = Field(..., ge=1, le=10)


class CartItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    product_slug: Optional[str] = None
    category_slug: Optional[str] = None
    unit_price_usd: float
    line_total_usd: float
    image_url: Optional[str] = None
    size: str
    color_name: str
    quantity: int
    tryon_job_id: Optional[uuid.UUID] = None
    tryon_result_url: Optional[str] = None


class CartSummaryResponse(BaseModel):
    items: List[CartItemResponse]
    item_count: int
    subtotal_usd: float


class WishlistToggleRequest(BaseModel):
    product_id: uuid.UUID


class WishlistToggleResponse(BaseModel):
    product_id: uuid.UUID
    in_wishlist: bool


class OrderCreateRequest(BaseModel):
    shipping_name: str = Field(..., min_length=2, max_length=120)
    shipping_email: EmailStr
    shipping_address: str = Field(..., min_length=4, max_length=400)
    shipping_city: str = Field(..., min_length=2, max_length=100)
    shipping_country: str = Field("United States", min_length=2, max_length=100)
    promo_code: Optional[str] = Field(None, max_length=40)
    payment_last4: str = Field("4242", pattern="^\\d{4}$")


class OrderItemResponse(BaseModel):
    id: uuid.UUID
    product_id: Optional[uuid.UUID] = None
    product_name: str
    product_image_url: Optional[str] = None
    unit_price_usd: float
    size: str
    color_name: str
    quantity: int
    tryon_job_id: Optional[uuid.UUID] = None

    model_config = ConfigDict(from_attributes=True)


class OrderResponse(BaseModel):
    id: uuid.UUID
    order_number: str
    status: str
    subtotal_usd: float
    discount_usd: float
    tax_usd: float = 0.0
    shipping_usd: float
    total_usd: float
    promo_code: Optional[str] = None
    shipping_name: str
    shipping_email: str
    shipping_address: str
    shipping_city: str
    shipping_country: str
    payment_last4: str
    items: List[OrderItemResponse] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
