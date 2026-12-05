"""
VestiAI API v1 - E-Commerce Endpoints (Cart, Wishlist, Orders, Stock & Guest Merge)
"""
import secrets
import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.api.v1.endpoints.products import _serialize_product
from app.core.database import get_db
from app.core.security import decode_token
from app.models.commerce import CartItem, Order, OrderItem, WishlistItem
from app.models.product import Product
from app.models.tryon import TryOnJob
from app.models.user import User
from app.schemas.all import (
    CartAddRequest,
    CartItemResponse,
    CartSummaryResponse,
    CartUpdateRequest,
    GuestMergeRequest,
    GuestMergeResponse,
    OrderCreateRequest,
    OrderItemResponse,
    OrderResponse,
    ProductResponse,
    WishlistToggleRequest,
    WishlistToggleResponse,
)
from app.storage.r2 import storage

router = APIRouter(tags=["commerce"])

PROMO_CODES: dict[str, float] = {
    "ATELIER20": 0.20,
    "VESTIAI15": 0.15,
    "RUNWAY10": 0.10,
}

ESTIMATED_TAX_RATE = 0.085


async def _build_cart_summary(user_id: uuid.UUID, db: AsyncSession) -> CartSummaryResponse:
    stmt = (
        select(CartItem)
        .where(CartItem.user_id == user_id)
        .order_by(CartItem.created_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    if not rows:
        return CartSummaryResponse(items=[], item_count=0, subtotal_usd=0.0)

    prod_ids = {r.product_id for r in rows}
    prods = (
        await db.execute(
            select(Product)
            .options(selectinload(Product.images), selectinload(Product.category))
            .where(Product.id.in_(prod_ids))
        )
    ).scalars().all()
    prod_map = {p.id: p for p in prods}

    job_ids = {r.tryon_job_id for r in rows if r.tryon_job_id}
    job_map: dict[uuid.UUID, TryOnJob] = {}
    if job_ids:
        jobs = (
            await db.execute(
                select(TryOnJob)
                .options(selectinload(TryOnJob.result))
                .where(TryOnJob.id.in_(job_ids))
            )
        ).scalars().all()
        job_map = {j.id: j for j in jobs}

    items: list[CartItemResponse] = []
    subtotal = 0.0
    total_qty = 0
    for row in rows:
        prod = prod_map.get(row.product_id)
        if not prod:
            continue
        unit_price = float(prod.price) if prod.price is not None else 0.0
        line_total = round(unit_price * row.quantity, 2)
        subtotal += line_total
        total_qty += row.quantity

        img_url = storage.get_access_url(prod.images[0].storage_key) if prod.images else None
        tryon_url = None
        if row.tryon_job_id and row.tryon_job_id in job_map:
            j = job_map[row.tryon_job_id]
            if j.result:
                tryon_url = storage.get_access_url(j.result.result_storage_key)

        items.append(
            CartItemResponse(
                id=row.id,
                product_id=prod.id,
                product_name=prod.name,
                product_slug=prod.slug,
                category_slug=prod.category.slug if prod.category else None,
                unit_price_usd=unit_price,
                line_total_usd=line_total,
                image_url=img_url,
                size=row.size,
                color_name=row.color_name,
                quantity=row.quantity,
                tryon_job_id=row.tryon_job_id,
                tryon_result_url=tryon_url,
            )
        )

    return CartSummaryResponse(
        items=items,
        item_count=total_qty,
        subtotal_usd=round(subtotal, 2),
    )


@router.get("/cart", response_model=CartSummaryResponse)
async def get_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the active user's shopping bag."""
    return await _build_cart_summary(current_user.id, db)


@router.post("/cart", response_model=CartSummaryResponse, status_code=status.HTTP_201_CREATED)
async def add_to_cart(
    payload: CartAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a garment (optionally linked with a TryOnJob) to the shopping bag with stock verification."""
    prod = (await db.execute(select(Product).where(Product.id == payload.product_id))).scalar_one_or_none()
    if not prod or prod.status != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    if prod.stock_count <= 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{prod.name} is currently out of stock.",
        )

    if payload.tryon_job_id:
        job = (
            await db.execute(
                select(TryOnJob).where(
                    TryOnJob.id == payload.tryon_job_id,
                    TryOnJob.user_id == current_user.id,
                )
            )
        ).scalar_one_or_none()
        if job:
            job.converted_to_cart = True

    existing = (
        await db.execute(
            select(CartItem).where(
                CartItem.user_id == current_user.id,
                CartItem.product_id == payload.product_id,
                CartItem.size == payload.size,
                CartItem.color_name == payload.color_name,
            )
        )
    ).scalar_one_or_none()

    target_qty = min(10, (existing.quantity if existing else 0) + payload.quantity)
    if target_qty > prod.stock_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only {prod.stock_count} unit(s) available in atelier stock for {prod.name}.",
        )

    if existing:
        existing.quantity = target_qty
        if payload.tryon_job_id:
            existing.tryon_job_id = payload.tryon_job_id
    else:
        db.add(
            CartItem(
                user_id=current_user.id,
                product_id=payload.product_id,
                size=payload.size,
                color_name=payload.color_name,
                quantity=target_qty,
                tryon_job_id=payload.tryon_job_id,
            )
        )

    await db.commit()
    return await _build_cart_summary(current_user.id, db)


@router.patch("/cart/{item_id}", response_model=CartSummaryResponse)
async def update_cart_item(
    item_id: uuid.UUID,
    payload: CartUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update quantity of a cart line item with stock check."""
    item = (
        await db.execute(
            select(CartItem).where(CartItem.id == item_id, CartItem.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    prod = (await db.execute(select(Product).where(Product.id == item.product_id))).scalar_one_or_none()
    if prod and payload.quantity > prod.stock_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only {prod.stock_count} unit(s) remaining in stock.",
        )

    item.quantity = payload.quantity
    await db.commit()
    return await _build_cart_summary(current_user.id, db)


@router.delete("/cart/{item_id}", response_model=CartSummaryResponse)
async def remove_cart_item(
    item_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove a single item from the shopping bag."""
    item = (
        await db.execute(
            select(CartItem).where(CartItem.id == item_id, CartItem.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    await db.delete(item)
    await db.commit()
    return await _build_cart_summary(current_user.id, db)


@router.delete("/cart", response_model=CartSummaryResponse)
async def clear_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Empty the user's shopping bag."""
    await db.execute(delete(CartItem).where(CartItem.user_id == current_user.id))
    await db.commit()
    return CartSummaryResponse(items=[], item_count=0, subtotal_usd=0.0)


@router.post("/commerce/merge-guest", response_model=GuestMergeResponse)
async def merge_guest_session(
    payload: GuestMergeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Merge an anonymous guest session's bag and wishlist into the authenticated account."""
    decoded = decode_token(payload.guest_token)
    if not decoded or not decoded.get("sub"):
        return GuestMergeResponse(merged_cart_items=0, merged_wishlist_items=0)
    try:
        guest_id = uuid.UUID(str(decoded["sub"]))
    except ValueError:
        return GuestMergeResponse(merged_cart_items=0, merged_wishlist_items=0)

    if guest_id == current_user.id:
        return GuestMergeResponse(merged_cart_items=0, merged_wishlist_items=0)

    guest_cart = (
        await db.execute(select(CartItem).where(CartItem.user_id == guest_id))
    ).scalars().all()
    merged_cart = 0
    for gc in guest_cart:
        existing = (
            await db.execute(
                select(CartItem).where(
                    CartItem.user_id == current_user.id,
                    CartItem.product_id == gc.product_id,
                    CartItem.size == gc.size,
                    CartItem.color_name == gc.color_name,
                )
            )
        ).scalar_one_or_none()
        if existing:
            existing.quantity = min(10, existing.quantity + gc.quantity)
            await db.delete(gc)
        else:
            gc.user_id = current_user.id
        merged_cart += 1

    guest_wish = (
        await db.execute(select(WishlistItem).where(WishlistItem.user_id == guest_id))
    ).scalars().all()
    merged_wish = 0
    for gw in guest_wish:
        exists_w = (
            await db.execute(
                select(WishlistItem).where(
                    WishlistItem.user_id == current_user.id,
                    WishlistItem.product_id == gw.product_id,
                )
            )
        ).scalar_one_or_none()
        if exists_w:
            await db.delete(gw)
        else:
            gw.user_id = current_user.id
            merged_wish += 1

    await db.commit()
    return GuestMergeResponse(merged_cart_items=merged_cart, merged_wishlist_items=merged_wish)


@router.get("/wishlist", response_model=List[ProductResponse])
async def get_wishlist(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List saved wishlist garments."""
    rows = (
        await db.execute(
            select(WishlistItem)
            .where(WishlistItem.user_id == current_user.id)
            .order_by(WishlistItem.created_at.desc())
        )
    ).scalars().all()
    if not rows:
        return []

    prod_ids = [r.product_id for r in rows]
    prods = (
        await db.execute(
            select(Product)
            .options(selectinload(Product.images), selectinload(Product.category))
            .where(Product.id.in_(prod_ids))
        )
    ).scalars().all()
    by_id = {p.id: p for p in prods}
    return [_serialize_product(by_id[pid]) for pid in prod_ids if pid in by_id]


@router.post("/wishlist/toggle", response_model=WishlistToggleResponse)
async def toggle_wishlist(
    payload: WishlistToggleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Toggle a product in/out of the user's wishlist."""
    prod = (await db.execute(select(Product).where(Product.id == payload.product_id))).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    existing = (
        await db.execute(
            select(WishlistItem).where(
                WishlistItem.user_id == current_user.id,
                WishlistItem.product_id == payload.product_id,
            )
        )
    ).scalar_one_or_none()

    if existing:
        await db.delete(existing)
        await db.commit()
        return WishlistToggleResponse(product_id=payload.product_id, in_wishlist=False)

    db.add(WishlistItem(user_id=current_user.id, product_id=payload.product_id))
    await db.commit()
    return WishlistToggleResponse(product_id=payload.product_id, in_wishlist=True)


def _serialize_order(order: Order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        order_number=order.order_number,
        status=order.status,
        subtotal_usd=float(order.subtotal_usd),
        discount_usd=float(order.discount_usd),
        tax_usd=float(getattr(order, "tax_usd", 0.0) or 0.0),
        shipping_usd=float(order.shipping_usd),
        total_usd=float(order.total_usd),
        promo_code=order.promo_code,
        shipping_name=order.shipping_name,
        shipping_email=order.shipping_email,
        shipping_address=order.shipping_address,
        shipping_city=order.shipping_city,
        shipping_country=order.shipping_country,
        payment_last4=order.payment_last4,
        items=[
            OrderItemResponse(
                id=it.id,
                product_id=it.product_id,
                product_name=it.product_name,
                product_image_url=it.product_image_url,
                unit_price_usd=float(it.unit_price_usd),
                size=it.size,
                color_name=it.color_name,
                quantity=it.quantity,
                tryon_job_id=it.tryon_job_id,
            )
            for it in order.items
        ],
        created_at=order.created_at,
    )


@router.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def checkout_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a simulated purchase order from the user's shopping bag:
    validates & deducts atelier inventory, computes estimated tax & shipping, and clears the cart.
    """
    summary = await _build_cart_summary(current_user.id, db)
    if not summary.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your shopping bag is empty. Add garments before checkout.",
        )

    code = (payload.promo_code or "").strip().upper() or None
    discount_rate = PROMO_CODES.get(code, 0.0) if code else 0.0
    if code and code not in PROMO_CODES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown promo code '{code}'. Try ATELIER20 for 20% off.",
        )

    # Atomic stock check & reservation inside transaction
    prod_ids = {line.product_id for line in summary.items}
    prods = (
        await db.execute(select(Product).where(Product.id.in_(prod_ids)))
    ).scalars().all()
    prod_map = {p.id: p for p in prods}

    for line in summary.items:
        prod = prod_map.get(line.product_id)
        if not prod or prod.stock_count < line.quantity:
            avail = prod.stock_count if prod else 0
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for {line.product_name} (requested {line.quantity}, available {avail}).",
            )
        prod.stock_count -= line.quantity

    subtotal = summary.subtotal_usd
    discount = round(subtotal * discount_rate, 2)
    taxable = max(0.0, subtotal - discount)
    tax = round(taxable * ESTIMATED_TAX_RATE, 2)
    shipping = 0.0 if taxable >= 250.0 else 18.0
    total = round(taxable + tax + shipping, 2)
    order_number = f"VST-{secrets.token_hex(3).upper()}"

    order = Order(
        order_number=order_number,
        user_id=current_user.id,
        status="simulated_confirmed",
        subtotal_usd=subtotal,
        discount_usd=discount,
        tax_usd=tax,
        shipping_usd=shipping,
        total_usd=total,
        promo_code=code,
        shipping_name=payload.shipping_name.strip(),
        shipping_email=str(payload.shipping_email),
        shipping_address=payload.shipping_address.strip(),
        shipping_city=payload.shipping_city.strip(),
        shipping_country=payload.shipping_country.strip(),
        payment_last4=payload.payment_last4,
    )
    db.add(order)
    await db.flush()

    for line in summary.items:
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=line.product_id,
                product_name=line.product_name,
                product_image_url=line.image_url,
                unit_price_usd=line.unit_price_usd,
                size=line.size,
                color_name=line.color_name,
                quantity=line.quantity,
                tryon_job_id=line.tryon_job_id,
            )
        )

    await db.execute(delete(CartItem).where(CartItem.user_id == current_user.id))
    await db.commit()

    created = (
        await db.execute(select(Order).options(selectinload(Order.items)).where(Order.id == order.id))
    ).scalar_one()
    return _serialize_order(created)


@router.get("/orders", response_model=List[OrderResponse])
async def list_orders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List orders belonging to the current user."""
    orders = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.user_id == current_user.id)
            .order_by(Order.created_at.desc())
        )
    ).scalars().all()
    return [_serialize_order(o) for o in orders]


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cancel a simulated order and restore garment inventory stock."""
    order = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.id == order_id, Order.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.status == "cancelled":
        return _serialize_order(order)

    for it in order.items:
        if it.product_id:
            prod = (await db.execute(select(Product).where(Product.id == it.product_id))).scalar_one_or_none()
            if prod:
                prod.stock_count += it.quantity

    order.status = "cancelled"
    await db.commit()
    return _serialize_order(order)
