"""
VestiAI - Prompt Template Service

Manages versioned prompt templates for virtual try-on generation.
The backend constructs prompts — the frontend never sends raw prompts to the AI.
"""


# Current prompt template version
PROMPT_VERSION = "1.0.0"

BASE_PROMPT = (
    "Edit the clothing worn by the person in the original image using the provided "
    "garment reference image. Replace only the specified clothing item with the garment "
    "shown in the reference image. Reproduce its main colour, pattern, fabric appearance, "
    "neckline, sleeves, collar, cut, length and visible design details as closely as "
    "possible. Preserve the person's identity, face, hairstyle, skin tone, body "
    "proportions, pose, hands, background, camera angle, lighting and image composition. "
    "Make the clothing look naturally worn by the person, with realistic folds, shadows "
    "and fabric placement. Keep all unrelated elements unchanged. Do not add accessories, "
    "logos, patterns or design details that are not visible in the reference garment. "
    "Do not change the person's age, facial features or body shape."
)

CATEGORY_PROMPTS = {
    "tshirt": (
        "Preserve the t-shirt's sleeve length, collar shape, any graphic prints, "
        "fit (tight, regular or loose) and hemline."
    ),
    "shirt": (
        "Preserve the shirt's buttons, collar style, cuffs, pocket details, "
        "and any pattern (stripes, checks, solid)."
    ),
    "jacket": (
        "Preserve the jacket's zipper or buttons, lapels, pockets, seam lines, "
        "material appearance and overall structure."
    ),
    "dress": (
        "Preserve the dress's neckline, waistline definition, sleeve style, "
        "hem length and overall silhouette."
    ),
    "trousers": (
        "Preserve the trouser's waistband, rise (high, mid, low), leg shape "
        "(straight, slim, wide), pockets and hem length."
    ),
    "skirt": (
        "Preserve the skirt's waistline, silhouette (A-line, pencil, flared), "
        "any pleats, and hem length."
    ),
}


def build_prompt(
    category: str,
    product_description: str | None = None,
) -> str:
    """
    Build the full prompt for a virtual try-on generation.

    Args:
        category: Garment category (e.g., 'tshirt', 'shirt', 'jacket')
        product_description: Optional additional product description

    Returns:
        Complete prompt string
    """
    parts = [BASE_PROMPT]

    # Add category-specific instructions
    category_key = category.lower().strip()
    if category_key in CATEGORY_PROMPTS:
        parts.append(CATEGORY_PROMPTS[category_key])

    # Add product description if provided
    if product_description:
        sanitized = product_description.strip()[:500]  # Limit length
        parts.append(f"The garment is described as: {sanitized}")

    return " ".join(parts)


def get_available_categories() -> list[str]:
    """Return all supported garment categories."""
    return list(CATEGORY_PROMPTS.keys())
