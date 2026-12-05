"""
VestiAI Backend - Database Engine, Session & Seed Initialization
"""
import json
import logging
from collections.abc import AsyncIterator
from typing import Any
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import select, text

from app.core.config import settings

logger = logging.getLogger("vestiai.database")

engine_kwargs: dict = {
    "echo": False,
}

if not settings.is_sqlite:
    engine_kwargs.update({
        "pool_size": 10,
        "max_overflow": 20,
        "pool_pre_ping": True,
    })

engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""
    pass


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency that yields an async database session."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def _ensure_sqlite_columns(conn) -> None:
    """Safely add newly introduced columns on pre-existing local SQLite databases."""
    if not settings.is_sqlite:
        return

    migrations: dict[str, list[tuple[str, str]]] = {
        "products": [
            ("slug", "VARCHAR(160)"),
            ("gender", "VARCHAR(20) NOT NULL DEFAULT 'unisex'"),
            ("brand", "VARCHAR(100) NOT NULL DEFAULT 'VestiAI Atelier'"),
            ("material", "VARCHAR(255)"),
            ("fit_type", "VARCHAR(40) NOT NULL DEFAULT 'Tailored'"),
            ("care_instructions", "VARCHAR(255)"),
            ("sizes_json", "VARCHAR(255) NOT NULL DEFAULT '[\"XS\",\"S\",\"M\",\"L\",\"XL\"]'"),
            (
                "colors_json",
                "TEXT NOT NULL DEFAULT '[{\"name\":\"Obsidian Noir\",\"hex\":\"#171614\"},{\"name\":\"Champagne\",\"hex\":\"#D4AF75\"}]'",
            ),
            ("stock_count", "INTEGER NOT NULL DEFAULT 24"),
            ("rating_avg", "FLOAT NOT NULL DEFAULT 4.9"),
            ("review_count", "INTEGER NOT NULL DEFAULT 0"),
            ("is_featured", "BOOLEAN NOT NULL DEFAULT 0"),
        ],
        "tryon_jobs": [
            ("converted_to_cart", "BOOLEAN NOT NULL DEFAULT 0"),
        ],
        "tryon_results": [
            ("densepose_storage_key", "VARCHAR(500)"),
            ("mask_storage_key", "VARCHAR(500)"),
            ("video_storage_key", "VARCHAR(500)"),
            ("video_provider", "VARCHAR(60)"),
            ("video_status", "VARCHAR(24) NOT NULL DEFAULT 'none'"),
            ("video_error", "TEXT"),
            ("video_generation_time_ms", "INTEGER"),
            ("background_ssim", "FLOAT"),
            ("background_psnr", "FLOAT"),
            ("leffa_model_variant", "VARCHAR(40)"),
            ("inference_breakdown_json", "TEXT"),
        ],
        "orders": [
            ("tax_usd", "NUMERIC(10, 2) NOT NULL DEFAULT 0.0"),
        ],
    }

    for table, cols in migrations.items():
        res = await conn.execute(text(f"PRAGMA table_info({table})"))
        existing = {row[1] for row in res.fetchall()}
        for col_name, col_def in cols:
            if col_name not in existing:
                await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}"))
                logger.info("Migrated SQLite column %s.%s", table, col_name)


async def init_db() -> None:
    """Create tables if needed, sync SQLite schema columns, and seed default editorial catalogue."""
    import app.models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _ensure_sqlite_columns(conn)

    await seed_catalogue()


async def seed_catalogue() -> None:
    """Seed or enrich curated luxury categories, products, and reviews idempotently."""
    from app.models.product import Category, Product, ProductImage, ProductReview

    async with async_session_factory() as session:
        categories_data = [
            ("T-Shirt", "tshirt", "Heavyweight organic jersey and tailored everyday essentials"),
            ("Shirt", "shirt", "Crisp poplin, mulberry silk, and architectural shirting"),
            ("Jacket", "jacket", "Structured tailoring, leather outerwear, and trench coats"),
            ("Dress", "dress", "Architectural silhouettes, velvet gowns, and fluid silk dresses"),
            ("Trousers", "trousers", "Pleated wool and relaxed Japanese twill trousers"),
            ("Skirt", "skirt", "Bias-cut satin midi and structured A-line skirts"),
        ]

        existing_cats = (await session.execute(select(Category))).scalars().all()
        cat_map: dict[str, Category] = {c.slug: c for c in existing_cats}
        for name, slug, desc in categories_data:
            if slug not in cat_map:
                cat = Category(name=name, slug=slug, description=desc)
                session.add(cat)
                cat_map[slug] = cat
        await session.flush()

        products_data: list[dict[str, Any]] = [
            {
                "name": "Atelier Charcoal Wool Blazer",
                "slug": "atelier-charcoal-wool-blazer",
                "gender": "men",
                "description": "Single-breasted tailored blazer in fine Italian virgin wool with notched lapels, horn buttons, and sculpted shoulder line.",
                "category_slug": "jacket",
                "price": 340.00,
                "material": "100% Italian Virgin Wool · 290 GSM · Bemberg Cupro Lining",
                "fit_type": "Tailored",
                "care_instructions": "Dry clean only. Steam lightly on reverse.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Charcoal Noir", "hex": "#2A2927"},
                    {"name": "Espresso", "hex": "#3B2F2A"},
                ],
                "stock_count": 18,
                "is_featured": True,
                "image_key": "samples/garment-blazer.png",
            },
            {
                "name": "Brushed Oxford Poplin Shirt",
                "slug": "brushed-oxford-poplin-shirt",
                "gender": "men",
                "description": "Crisp pale-blue organic cotton oxford shirt with mother-of-pearl buttons, box pleat yoke, and relaxed drape.",
                "category_slug": "shirt",
                "price": 145.00,
                "material": "100% GOTS Organic Long-Staple Cotton · 165 GSM",
                "fit_type": "Relaxed",
                "care_instructions": "Machine wash cold gentle cycle. Hang dry.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Ice Oxford", "hex": "#D7E4EE"},
                    {"name": "Alabaster", "hex": "#F4F1EA"},
                ],
                "stock_count": 32,
                "is_featured": False,
                "image_key": "samples/garment-shirt.png",
            },
            {
                "name": "Double-Breasted Gabardine Trench",
                "slug": "double-breasted-gabardine-trench",
                "gender": "men",
                "description": "Classic sand-beige water-repellent cotton gabardine trench coat with storm flap, belted waist, and horn buckles.",
                "category_slug": "jacket",
                "price": 490.00,
                "material": "100% High-Density Water-Repellent Cotton Gabardine · 320 GSM",
                "fit_type": "Tailored",
                "care_instructions": "Specialist dry clean to preserve water-repellent finish.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Warm Sand", "hex": "#C8B69E"},
                    {"name": "Obsidian", "hex": "#181715"},
                ],
                "stock_count": 12,
                "is_featured": True,
                "image_key": "samples/garment-trench.png",
            },
            {
                "name": "Bias-Cut Matte Silk Midi Dress",
                "slug": "bias-cut-matte-silk-midi-dress",
                "gender": "women",
                "description": "Minimalist architectural midi dress crafted from heavyweight matte mulberry silk in obsidian black with fluid bias drape.",
                "category_slug": "dress",
                "price": 295.00,
                "material": "100% 30-Momme Matte Mulberry Silk",
                "fit_type": "Fluid",
                "care_instructions": "Dry clean with hydrocarbon solvent or hand wash cold with silk wash.",
                "sizes": ["XS", "S", "M", "L"],
                "colors": [
                    {"name": "Obsidian Black", "hex": "#141416"},
                    {"name": "Champagne", "hex": "#D4AF75"},
                ],
                "stock_count": 15,
                "is_featured": True,
                "image_key": "samples/garment-dress.png",
            },
            {
                "name": "Oatmeal Fine Merino Crewneck",
                "slug": "oatmeal-fine-merino-crewneck",
                "gender": "men",
                "description": "Soft 12-gauge extra-fine merino wool crewneck sweater in warm oatmeal with fully fashioned saddle shoulders.",
                "category_slug": "tshirt",
                "price": 175.00,
                "material": "100% ZQ-Certified Extra-Fine Merino Wool · 12 Gauge",
                "fit_type": "Relaxed",
                "care_instructions": "Hand wash cold flat dry. Reshape while damp.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Warm Oatmeal", "hex": "#D9CFC1"},
                    {"name": "Charcoal", "hex": "#2F2E2C"},
                ],
                "stock_count": 26,
                "is_featured": False,
                "image_key": "samples/garment-knit.png",
            },
            {
                "name": "Double-Pleated Slate Wool Trousers",
                "slug": "double-pleated-slate-wool-trousers",
                "gender": "men",
                "description": "High-waisted double-pleated tailored trousers cut with an architectural straight leg in brushed slate worsted wool.",
                "category_slug": "trousers",
                "price": 240.00,
                "material": "100% Australian Merino Worsted Wool · 260 GSM",
                "fit_type": "Tailored",
                "care_instructions": "Dry clean only. Press with damp cloth along crease.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Slate Grey", "hex": "#5B6068"},
                    {"name": "Obsidian", "hex": "#171614"},
                ],
                "stock_count": 22,
                "is_featured": True,
                "image_key": "samples/garment-trousers.png",
            },
            {
                "name": "Champagne Mulberry Silk Blouse",
                "slug": "champagne-mulberry-silk-blouse",
                "gender": "women",
                "description": "Draped luxury shirting in luminous champagne mulberry silk with elongated French cuffs and concealed placket.",
                "category_slug": "shirt",
                "price": 230.00,
                "material": "100% 22-Momme Charmeuse Mulberry Silk",
                "fit_type": "Fluid",
                "care_instructions": "Cool hand wash or delicate dry clean.",
                "sizes": ["XS", "S", "M", "L"],
                "colors": [
                    {"name": "Champagne Gold", "hex": "#D4AF75"},
                    {"name": "Ivory Pearl", "hex": "#EFE9DD"},
                ],
                "stock_count": 19,
                "is_featured": True,
                "image_key": "samples/garment-silk-blouse.png",
            },
            {
                "name": "Obsidian Lambskin Cropped Moto Jacket",
                "slug": "obsidian-lambskin-moto-jacket",
                "gender": "women",
                "description": "Supple full-grain lambskin leather jacket finished with brushed gunmetal zippers and clean atelier paneling.",
                "category_slug": "jacket",
                "price": 680.00,
                "material": "100% Ethical Full-Grain Lambskin · Silk Twill Lining",
                "fit_type": "Tailored",
                "care_instructions": "Specialist leather care only.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Obsidian Noir", "hex": "#111113"},
                ],
                "stock_count": 9,
                "is_featured": True,
                "image_key": "samples/garment-leather-jacket.png",
            },
            {
                "name": "Ivory Satin Bias Midi Skirt",
                "slug": "ivory-satin-bias-midi-skirt",
                "gender": "women",
                "description": "Clean high-rise bias-cut skirt in liquid ivory satin with invisible side zip and weight-balanced hem.",
                "category_slug": "skirt",
                "price": 195.00,
                "material": "78% Acetate / 22% Mulberry Silk Heavy Satin",
                "fit_type": "Fluid",
                "care_instructions": "Dry clean or steam delicately.",
                "sizes": ["XS", "S", "M", "L"],
                "colors": [
                    {"name": "Ivory Satin", "hex": "#EDE6D8"},
                    {"name": "Champagne", "hex": "#D4AF75"},
                ],
                "stock_count": 20,
                "is_featured": False,
                "image_key": "samples/garment-skirt.png",
            },
            {
                "name": "Espresso Heavyweight Atelier Tee",
                "slug": "espresso-heavyweight-atelier-tee",
                "gender": "men",
                "description": "Architectural boxy crewneck t-shirt knitted from 310 GSM combed organic cotton jersey with dense rib collar.",
                "category_slug": "tshirt",
                "price": 95.00,
                "material": "100% Supima Organic Cotton Jersey · 310 GSM",
                "fit_type": "Oversized",
                "care_instructions": "Machine wash cold inside out. Lay flat to dry.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Deep Espresso", "hex": "#332621"},
                    {"name": "Bone", "hex": "#ECE7DE"},
                ],
                "stock_count": 40,
                "is_featured": False,
                "image_key": "samples/garment-tee.png",
            },
            {
                "name": "Camel Hair Architectural Overcoat",
                "slug": "camel-hair-architectural-overcoat",
                "gender": "women",
                "description": "Full-length double-faced camel hair overcoat with sharp peak lapels and unconstructed Parisian drape.",
                "category_slug": "jacket",
                "price": 760.00,
                "material": "100% Double-Faced Baby Camel Hair · 480 GSM",
                "fit_type": "Oversized",
                "care_instructions": "Dry clean only. Brush lightly after wear.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Warm Camel", "hex": "#B78B5E"},
                ],
                "stock_count": 8,
                "is_featured": True,
                "image_key": "samples/garment-overcoat.png",
            },
            {
                "name": "Emerald Velvet Evening Column Dress",
                "slug": "emerald-velvet-column-dress",
                "gender": "women",
                "description": "Sculpted silk-blend velvet column dress in deep emerald-noir with architectural neckline and back vent.",
                "category_slug": "dress",
                "price": 420.00,
                "material": "82% Viscose / 18% Mulberry Silk Plush Velvet",
                "fit_type": "Tailored",
                "care_instructions": "Dry clean only. Steam without pressing pile.",
                "sizes": ["XS", "S", "M", "L"],
                "colors": [
                    {"name": "Emerald Noir", "hex": "#163029"},
                ],
                "stock_count": 11,
                "is_featured": True,
                "image_key": "samples/garment-gown.png",
            },
            {
                "name": "Midnight Twill Relaxed Wide Trousers",
                "slug": "midnight-twill-wide-trousers",
                "gender": "men",
                "description": "Relaxed wide-leg trousers woven from high-twist midnight charcoal Japanese cotton twill with crisp front pleats.",
                "category_slug": "trousers",
                "price": 265.00,
                "material": "100% High-Twist Japanese Cotton Twill · 310 GSM",
                "fit_type": "Oversized",
                "care_instructions": "Machine wash cold gentle cycle. Steam dry.",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": [
                    {"name": "Midnight Charcoal", "hex": "#1E2024"},
                    {"name": "Obsidian", "hex": "#121214"},
                ],
                "stock_count": 16,
                "is_featured": False,
                "image_key": "samples/garment-wide-trousers.png",
            },
        ]

        existing_prods = (await session.execute(select(Product))).scalars().all()
        by_name = {p.name: p for p in existing_prods}

        created_products: list[Product] = []
        for idx, p_data in enumerate(products_data):
            cat = cat_map[str(p_data["category_slug"])]
            prod = by_name.get(str(p_data["name"]))
            sizes_str = json.dumps(p_data["sizes"])
            colors_str = json.dumps(p_data["colors"])

            if prod is None:
                prod = Product(
                    name=str(p_data["name"]),
                    slug=str(p_data["slug"]),
                    gender=str(p_data["gender"]),
                    brand="VestiAI Atelier",
                    description=str(p_data["description"]),
                    material=str(p_data["material"]),
                    fit_type=str(p_data["fit_type"]),
                    care_instructions=str(p_data["care_instructions"]),
                    sizes_json=sizes_str,
                    colors_json=colors_str,
                    stock_count=int(p_data["stock_count"]),
                    rating_avg=4.8 if idx % 2 else 4.9,
                    review_count=2,
                    is_featured=bool(p_data["is_featured"]),
                    category_id=cat.id,
                    price=float(p_data["price"]),
                    status="active",
                )
                session.add(prod)
                await session.flush()

                img = ProductImage(
                    product_id=prod.id,
                    storage_key=str(p_data["image_key"]),
                    is_primary=True,
                    sort_order=0,
                )
                session.add(img)
                created_products.append(prod)
            else:
                # Enrich existing seeded rows cleanly if new fields were blank
                if not prod.slug:
                    prod.slug = str(p_data["slug"])
                if not prod.material:
                    prod.material = str(p_data["material"])
                if not prod.care_instructions:
                    prod.care_instructions = str(p_data["care_instructions"])
                prod.fit_type = str(p_data["fit_type"])
                prod.gender = str(p_data["gender"])
                prod.sizes_json = sizes_str
                prod.colors_json = colors_str
                prod.is_featured = bool(p_data["is_featured"])
                if prod.review_count == 0:
                    prod.review_count = 2
                    created_products.append(prod)

        await session.flush()

        # Seed thoughtful reviews once for newly enriched products
        for prod in created_products:
            existing_rev = (
                await session.execute(select(ProductReview).where(ProductReview.product_id == prod.id))
            ).scalars().first()
            if existing_rev is None:
                session.add_all([
                    ProductReview(
                        product_id=prod.id,
                        author_name="Elena V.",
                        rating=5,
                        fit_feedback="True to Size",
                        comment="Used Try On Anywhere before ordering—the shoulder drape and fabric weight matched the preview remarkably well.",
                        verified_tryon=True,
                    ),
                    ProductReview(
                        product_id=prod.id,
                        author_name="Marcus T.",
                        rating=5,
                        fit_feedback="True to Size",
                        comment="Refined silhouette and breathable construction. Worth every dollar.",
                        verified_tryon=True,
                    ),
                ])

        await session.commit()
        logger.info("Catalogue synced (%d curated garments ready)", len(products_data))
