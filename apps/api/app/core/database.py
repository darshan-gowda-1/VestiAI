"""
VestiAI Backend - Database Engine, Session & Seed Initialization
"""
import logging
from collections.abc import AsyncIterator
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import select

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


async def init_db() -> None:
    """Create tables if needed and seed default editorial catalogue in dev."""
    import app.models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    await seed_catalogue()


async def seed_catalogue() -> None:
    """Seed curated editorial categories and garments if empty."""
    from app.models.product import Category, Product, ProductImage

    async with async_session_factory() as session:
        existing = (await session.execute(select(Category))).scalars().first()
        if existing:
            return

        categories_data = [
            ("T-Shirt", "tshirt", "Heavyweight jersey and tailored everyday tees"),
            ("Shirt", "shirt", "Crisp poplin, oxford, and relaxed linen shirting"),
            ("Jacket", "jacket", "Structured tailoring, outerwear, and trench coats"),
            ("Dress", "dress", "Architectural silhouettes and fluid silk midi dresses"),
            ("Trousers", "trousers", "Pleated wool and relaxed tailored trousers"),
            ("Skirt", "skirt", "Bias-cut midi and structured A-line skirts"),
        ]

        cat_map: dict[str, Category] = {}
        for name, slug, desc in categories_data:
            cat = Category(name=name, slug=slug, description=desc)
            session.add(cat)
            cat_map[slug] = cat

        await session.flush()

        products_data = [
            {
                "name": "Atelier Charcoal Wool Blazer",
                "description": "Single-breasted tailored blazer in fine Italian virgin wool with notched lapels and horn buttons.",
                "category_slug": "jacket",
                "price": 340.00,
                "image_key": "samples/garment-blazer.png",
            },
            {
                "name": "Brushed Oxford Poplin Shirt",
                "description": "Crisp pale-blue organic cotton oxford shirt with mother-of-pearl buttons and relaxed drape.",
                "category_slug": "shirt",
                "price": 145.00,
                "image_key": "samples/garment-shirt.png",
            },
            {
                "name": "Double-Breasted Gabardine Trench",
                "description": "Classic sand-beige water-repellent cotton gabardine trench coat with storm flap and belted waist.",
                "category_slug": "jacket",
                "price": 490.00,
                "image_key": "samples/garment-trench.png",
            },
            {
                "name": "Bias-Cut Matte Silk Midi Dress",
                "description": "Minimalist architectural midi dress crafted from heavyweight matte mulberry silk in obsidian black.",
                "category_slug": "dress",
                "price": 295.00,
                "image_key": "samples/garment-dress.png",
            },
            {
                "name": "Oatmeal Fine Merino Crewneck",
                "description": "Soft 12-gauge extra-fine merino wool crewneck sweater in warm oatmeal with ribbed trims.",
                "category_slug": "tshirt",
                "price": 175.00,
                "image_key": "samples/garment-knit.png",
            },
        ]

        for p_data in products_data:
            cat = cat_map[str(p_data["category_slug"])]
            prod = Product(
                name=str(p_data["name"]),
                description=str(p_data["description"]),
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

        await session.commit()
        logger.info("Seeded %d curated editorial garments", len(products_data))
