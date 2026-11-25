"""
VestiAI API v1 - Products & Catalogue Endpoints
"""
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.product import Category, Product
from app.schemas.all import CategoryResponse, ProductImageResponse, ProductResponse
from app.storage.r2 import storage

router = APIRouter(prefix="/products", tags=["products"])


def _serialize_product(prod: Product) -> ProductResponse:
    return ProductResponse(
        id=prod.id,
        name=prod.name,
        description=prod.description,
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
        created_at=prod.created_at,
    )


@router.get("", response_model=List[ProductResponse])
async def list_products(
    category_slug: Optional[str] = Query(None, description="Filter by category slug"),
    search: Optional[str] = Query(None, description="Search query"),
    db: AsyncSession = Depends(get_db),
):
    """Browse the garment catalogue."""
    stmt = (
        select(Product)
        .options(selectinload(Product.images), selectinload(Product.category))
        .where(Product.status == "active")
    )

    if category_slug and category_slug != "all":
        stmt = stmt.join(Category).where(Category.slug == category_slug)

    if search:
        stmt = stmt.where(Product.name.ilike(f"%{search}%"))

    stmt = stmt.order_by(Product.created_at.desc())
    products = (await db.execute(stmt)).scalars().all()
    return [_serialize_product(p) for p in products]


@router.get("/categories", response_model=List[CategoryResponse])
async def list_categories(db: AsyncSession = Depends(get_db)):
    """List all product categories."""
    stmt = select(Category).order_by(Category.name)
    return (await db.execute(stmt)).scalars().all()


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Get single product details."""
    stmt = (
        select(Product)
        .options(selectinload(Product.images), selectinload(Product.category))
        .where(Product.id == product_id)
    )
    product = (await db.execute(stmt)).scalar_one_or_none()

    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    return _serialize_product(product)
