"""
VestiAI API v1 - Products, Variants & Reviews Endpoints
"""
import json
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models.product import Category, Product, ProductReview
from app.models.tryon import TryOnJob
from app.models.user import User
from app.schemas.all import (
    CategoryResponse,
    ProductColorOption,
    ProductImageResponse,
    ProductResponse,
    ProductReviewCreate,
    ProductReviewResponse,
)
from app.storage.r2 import storage

router = APIRouter(prefix="/products", tags=["products"])


def _safe_json_list(raw: Optional[str], fallback: list) -> list:
    if not raw:
        return fallback
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else fallback
    except ValueError:
        return fallback


def _serialize_product(prod: Product, include_reviews: bool = False) -> ProductResponse:
    sizes_raw = _safe_json_list(prod.sizes_json, ["XS", "S", "M", "L", "XL"])
    colors_raw = _safe_json_list(prod.colors_json, [{"name": "Obsidian Noir", "hex": "#171614"}])
    colors = [
        ProductColorOption(name=str(c.get("name", "Obsidian")), hex=str(c.get("hex", "#171614")))
        for c in colors_raw
        if isinstance(c, dict)
    ]

    reviews_list: list[ProductReviewResponse] = []
    if include_reviews and prod.reviews:
        reviews_list = [
            ProductReviewResponse(
                id=r.id,
                product_id=r.product_id,
                author_name=r.author_name,
                rating=r.rating,
                fit_feedback=r.fit_feedback,
                comment=r.comment,
                verified_tryon=r.verified_tryon,
                created_at=r.created_at,
            )
            for r in prod.reviews
        ]

    return ProductResponse(
        id=prod.id,
        name=prod.name,
        slug=prod.slug,
        gender=prod.gender,
        brand=prod.brand,
        description=prod.description,
        material=prod.material,
        fit_type=prod.fit_type,
        care_instructions=prod.care_instructions,
        sizes=[str(s) for s in sizes_raw],
        colors=colors,
        stock_count=prod.stock_count,
        rating_avg=float(prod.rating_avg),
        review_count=prod.review_count,
        is_featured=prod.is_featured,
        category_id=prod.category_id,
        category_slug=prod.category.slug if prod.category else None,
        category_name=prod.category.name if prod.category else None,
        price=float(prod.price) if prod.price is not None else None,
        status=prod.status,
        images=[
            ProductImageResponse(
                id=img.id,
                storage_key=img.storage_key,
                is_primary=img.is_primary,
                sort_order=img.sort_order,
                url=storage.get_access_url(img.storage_key),
            )
            for img in prod.images
        ],
        reviews=reviews_list,
        created_at=prod.created_at,
    )


@router.get("", response_model=List[ProductResponse])
async def list_products(
    category_slug: Optional[str] = Query(None, description="Filter by category slug"),
    gender: Optional[str] = Query(None, pattern="^(all|men|women|unisex)$", description="Filter by department (men/women)"),
    search: Optional[str] = Query(None, description="Search query"),
    fit_type: Optional[str] = Query(None, description="Filter by fit (Tailored, Relaxed, Oversized, Fluid)"),
    max_price: Optional[float] = Query(None, ge=0, description="Maximum price USD"),
    sort: str = Query("featured", pattern="^(featured|price_asc|price_desc|rating|newest)$"),
    db: AsyncSession = Depends(get_db),
):
    """Browse the luxury garment e-commerce catalogue."""
    stmt = (
        select(Product)
        .options(selectinload(Product.images), selectinload(Product.category))
        .where(Product.status == "active")
    )

    if category_slug and category_slug != "all":
        stmt = stmt.join(Category).where(Category.slug == category_slug)

    if gender and gender != "all":
        stmt = stmt.where(Product.gender == gender)

    if search:
        stmt = stmt.where(Product.name.ilike(f"%{search}%"))

    if fit_type and fit_type != "all":
        stmt = stmt.where(Product.fit_type == fit_type)

    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)

    if sort == "price_asc":
        stmt = stmt.order_by(Product.price.asc())
    elif sort == "price_desc":
        stmt = stmt.order_by(Product.price.desc())
    elif sort == "rating":
        stmt = stmt.order_by(Product.rating_avg.desc(), Product.created_at.desc())
    elif sort == "newest":
        stmt = stmt.order_by(Product.created_at.desc())
    else:
        stmt = stmt.order_by(Product.is_featured.desc(), Product.created_at.asc())

    products = (await db.execute(stmt)).scalars().all()
    return [_serialize_product(p, include_reviews=False) for p in products]


@router.get("/categories", response_model=List[CategoryResponse])
async def list_categories(db: AsyncSession = Depends(get_db)):
    """List all product categories."""
    stmt = select(Category).order_by(Category.name)
    return (await db.execute(stmt)).scalars().all()


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Get single product details including fabric specs, variants, and verified reviews."""
    stmt = (
        select(Product)
        .options(
            selectinload(Product.images),
            selectinload(Product.category),
            selectinload(Product.reviews),
        )
        .where(Product.id == product_id)
    )
    product = (await db.execute(stmt)).scalar_one_or_none()

    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    return _serialize_product(product, include_reviews=True)


@router.post("/{product_id}/reviews", response_model=ProductReviewResponse, status_code=status.HTTP_201_CREATED)
async def create_product_review(
    product_id: uuid.UUID,
    payload: ProductReviewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit a verified garment review & fit rating."""
    stmt = select(Product).options(selectinload(Product.reviews)).where(Product.id == product_id)
    product = (await db.execute(stmt)).scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    verified = (
        await db.execute(
            select(TryOnJob.id).where(
                TryOnJob.user_id == current_user.id,
                TryOnJob.product_id == product_id,
                TryOnJob.status == "completed",
            )
        )
    ).first() is not None

    author = payload.author_name or (current_user.name if current_user.role != "guest" else "Atelier Guest")
    review = ProductReview(
        product_id=product.id,
        user_id=current_user.id,
        author_name=author,
        rating=payload.rating,
        fit_feedback=payload.fit_feedback,
        comment=payload.comment.strip(),
        verified_tryon=verified,
    )
    db.add(review)
    await db.flush()

    all_ratings = [r.rating for r in product.reviews] + [payload.rating]
    product.review_count = len(all_ratings)
    product.rating_avg = round(sum(all_ratings) / len(all_ratings), 2)
    await db.commit()
    await db.refresh(review)
    return review
