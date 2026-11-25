"""
VestiAI - Prompt & Garment Description Service

Manages versioned prompt templates for multimodal editors (Gemini, Decart)
and clean garment-only descriptors for dedicated VTON diffusion encoders
(IDM-VTON, FitDiT, Leffa).
"""

# Current prompt template version
PROMPT_VERSION = "1.1.0"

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

DEFAULT_GARMENT_LABELS = {
    "tshirt": "casual crewneck top or knit sweater",
    "shirt": "tailored long-sleeve button-down collared shirt",
    "jacket": "tailored outerwear jacket, blazer, or trench coat worn over torso",
    "dress": "full-length editorial dress",
    "trousers": "tailored full-length trousers",
    "skirt": "midi or structured skirt",
}


def build_prompt(
    category: str,
    product_description: str | None = None,
) -> str:
    """
    Build the full instruction prompt for multimodal virtual try-on models.

    Args:
        category: Garment category (e.g., 'tshirt', 'shirt', 'jacket')
        product_description: Optional product description or user styling note

    Returns:
        Complete prompt string
    """
    parts = [BASE_PROMPT]

    category_key = category.lower().strip()
    if category_key in CATEGORY_PROMPTS:
        parts.append(CATEGORY_PROMPTS[category_key])

    if product_description:
        sanitized = product_description.strip()[:500]
        if sanitized:
            parts.append(f"The garment is described as: {sanitized}")

    return " ".join(parts)


def build_garment_description(
    category: str,
    product_name: str | None = None,
    product_description: str | None = None,
    garment_note: str | None = None,
) -> str:
    """
    Build a clean, concise garment-only descriptor for VTON models (IDM-VTON / Leffa).
    Unlike edit-instruction prompts, VTON encoders expect text describing only the garment itself.
    """
    parts: list[str] = []
    if product_name:
        parts.append(product_name.strip()[:100])
    if product_description:
        parts.append(product_description.strip()[:160])
    if garment_note:
        cleaned_note = garment_note.strip()[:140]
        if cleaned_note:
            parts.append(cleaned_note)

    if parts:
        return ", ".join(parts)[:240]

    category_key = (category or "jacket").lower().strip()
    return DEFAULT_GARMENT_LABELS.get(category_key, f"{category_key} garment")


def get_available_categories() -> list[str]:
    """Return all supported garment categories."""
    return list(CATEGORY_PROMPTS.keys())
