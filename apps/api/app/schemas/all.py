"""
VestiAI Pydantic Schemas - Auth, Users, Uploads, TryOn, Product, Admin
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


# ── Try-On Schemas ───────────────────────────────────────────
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


class TryOnResultResponse(BaseModel):
    id: uuid.UUID
    result_storage_key: str
    result_url: Optional[str] = None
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
    queued_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    person_url: Optional[str] = None
    garment_url: Optional[str] = None
    result: Optional[TryOnResultResponse] = None

    model_config = ConfigDict(from_attributes=True)


# ── Product Schemas ──────────────────────────────────────────
class ProductImageResponse(BaseModel):
    id: uuid.UUID
    storage_key: str
    is_primary: bool
    sort_order: int
    url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ProductResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    category_id: Optional[uuid.UUID] = None
    category_slug: Optional[str] = None
    category_name: Optional[str] = None
    price: Optional[float] = None
    status: str
    images: List[ProductImageResponse] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CategoryResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
