"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Check,
  Heart,
  Rotate3D,
  Ruler,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Star,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { Garment3DShowcase } from "@/components/Garment3DShowcase";
import { api, ProductItem } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";

function ProductDetailContent() {
  const params = useParams<{ id: string }>();
  const productId = params?.id;
  const { openTryOnAnywhere, addToCart, toggleWishlist, wishlistIds } = useStore();

  const [product, setProduct] = useState<ProductItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"photo" | "3d">("photo");
  const [selectedSize, setSelectedSize] = useState("M");
  const [selectedColor, setSelectedColor] = useState("Atelier Default");
  const [adding, setAdding] = useState(false);

  // Interactive Size Recommender
  const [heightCm, setHeightCm] = useState(172);
  const [weightKg, setWeightKg] = useState(65);
  const [drapePref, setDrapePref] = useState<"Fitted" | "Balanced" | "Relaxed">("Balanced");

  // Review Form
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewFit, setReviewFit] = useState("True to Size");
  const [reviewComment, setReviewComment] = useState("");
  const [reviewAuthor, setReviewAuthor] = useState("");
  const [reviewBusy, setReviewBusy] = useState(false);

  useEffect(() => {
    if (!productId) return;
    let active = true;
    api.products
      .get(productId)
      .then((p) => {
        if (!active) return;
        setProduct(p);
        setSelectedSize(p.sizes?.[1] || p.sizes?.[0] || "M");
        setSelectedColor(p.colors?.[0]?.name || "Atelier Default");
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Product not found");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [productId]);

  const computeRecommendedSize = () => {
    const score = (heightCm - 155) * 0.4 + (weightKg - 50) * 0.6 + (drapePref === "Relaxed" ? 8 : drapePref === "Fitted" ? -6 : 0);
    if (score < 10) return "XS";
    if (score < 20) return "S";
    if (score < 32) return "M";
    if (score < 44) return "L";
    return "XL";
  };

  const recommendedSize = computeRecommendedSize();

  const handleAddToBag = async () => {
    if (!product) return;
    setAdding(true);
    try {
      await addToCart({
        productId: product.id,
        size: selectedSize,
        colorName: selectedColor,
        quantity: 1,
      });
    } finally {
      setAdding(false);
    }
  };

  const handleReviewSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!product || !reviewComment.trim()) return;
    setReviewBusy(true);
    try {
      await api.ensureSession();
      const created = await api.products.addReview(product.id, {
        author_name: reviewAuthor.trim() || undefined,
        rating: reviewRating,
        fit_feedback: reviewFit,
        comment: reviewComment.trim(),
      });
      setProduct((prev) =>
        prev
          ? {
              ...prev,
              review_count: (prev.review_count || 0) + 1,
              reviews: [created, ...(prev.reviews || [])],
            }
          : prev
      );
      setReviewComment("");
    } catch {
      // ignore
    } finally {
      setReviewBusy(false);
    }
  };

  const imgUrl = product?.images?.[0]?.url || "/images/garment-blazer.png";
  const inWish = product ? wishlistIds.has(product.id) : false;

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-10 sm:px-8">
        <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] uppercase tracking-[0.16em] text-muted-foreground">
          <Link href="/products" className="inline-flex items-center gap-2 hover:text-accent">
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Collection</span>
          </Link>
          {product && (product.gender === "men" || product.gender === "women") && (
            <>
              <span>/</span>
              <Link href={`/products?gender=${product.gender}`} className="text-accent hover:underline">
                {product.gender === "men" ? "Men's Wear" : "Women's Wear"}
              </Link>
            </>
          )}
        </div>

        {loading ? (
          <div className="mt-8 grid gap-10 lg:grid-cols-12">
            <div className="lg:col-span-6 aspect-[3/4] bg-muted animate-pulse" />
            <div className="lg:col-span-6 space-y-4">
              <div className="h-10 w-2/3 bg-muted animate-pulse" />
              <div className="h-24 w-full bg-muted animate-pulse" />
            </div>
          </div>
        ) : error || !product ? (
          <div className="mt-10 border border-border p-12 text-center">
            <p className="font-serif text-2xl">{error || "Garment unavailable"}</p>
          </div>
        ) : (
          <>
            <div className="mt-8 grid gap-12 lg:grid-cols-12">
              {/* Left Column: High-Res Photo OR 3D Stage */}
              <div className="lg:col-span-6 space-y-4">
                <div className="flex items-center justify-between border border-border bg-card px-4 py-2.5">
                  <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                    Inspection Mode
                  </span>
                  <div className="inline-flex border border-border">
                    <button
                      type="button"
                      onClick={() => setViewMode("photo")}
                      className={`px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] ${
                        viewMode === "photo"
                          ? "bg-accent text-accent-foreground"
                          : "text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      Studio Photo
                    </button>
                    <button
                      type="button"
                      onClick={() => setViewMode("3d")}
                      className={`inline-flex items-center gap-1 px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] ${
                        viewMode === "3d"
                          ? "bg-accent text-accent-foreground"
                          : "text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      <Rotate3D className="h-3 w-3" />
                      <span>3D Orbit Stage</span>
                    </button>
                  </div>
                </div>

                {viewMode === "photo" ? (
                  <div className="aspect-[3/4] overflow-hidden border border-border bg-surface">
                    <img
                      src={imgUrl}
                      alt={product.name}
                      className="h-full w-full object-cover"
                    />
                  </div>
                ) : (
                  <Garment3DShowcase
                    imageUrl={imgUrl}
                    title={product.name}
                    subtitle={product.material || product.category_name}
                  />
                )}
              </div>

              {/* Right Column: Commerce Controls, Fit Recommender & Try On */}
              <div className="lg:col-span-6 space-y-6">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-accent">
                      {product.gender === "men" ? "Men's Wear" : product.gender === "women" ? "Women's Wear" : "Atelier"} · {product.category_name}
                    </span>
                    <span className="inline-flex items-center gap-1 font-mono text-xs text-accent">
                      <Star className="h-3.5 w-3.5 fill-accent" />
                      <span>{(product.rating_avg || 4.9).toFixed(1)}</span>
                      <span className="text-muted-foreground">
                        ({product.review_count || product.reviews?.length || 0} reviews)
                      </span>
                    </span>
                  </div>

                  <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight">
                    {product.name}
                  </h1>
                  <p className="mt-3 font-mono text-2xl font-medium text-foreground">
                    ${(product.price || 0).toFixed(2)}
                  </p>
                  <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
                    {product.description}
                  </p>
                </div>

                {/* Colorway Picker */}
                {product.colors && product.colors.length > 0 && (
                  <div className="space-y-2 border-t border-border pt-5">
                    <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                      Colorway: <strong className="text-foreground">{selectedColor}</strong>
                    </span>
                    <div className="flex gap-2.5">
                      {product.colors.map((c) => (
                        <button
                          key={c.name}
                          type="button"
                          onClick={() => setSelectedColor(c.name)}
                          className={`flex items-center gap-2 border px-3 py-1.5 font-mono text-[11px] ${
                            selectedColor === c.name
                              ? "border-accent bg-accent/10 text-foreground"
                              : "border-border text-muted-foreground hover:border-foreground"
                          }`}
                        >
                          <span
                            className="h-3 w-3 rounded-full border border-border"
                            style={{ backgroundColor: c.hex }}
                          />
                          <span>{c.name}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Size Picker */}
                <div className="space-y-2 border-t border-border pt-5">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                      Select Size · Fit: <strong className="text-foreground">{product.fit_type || "Tailored"}</strong>
                    </span>
                    <span className="font-mono text-[10px] text-accent">
                      {product.stock_count ?? 18} in atelier stock
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {(product.sizes || ["XS", "S", "M", "L", "XL"]).map((sz) => (
                      <button
                        key={sz}
                        type="button"
                        onClick={() => setSelectedSize(sz)}
                        className={`min-w-12 border px-4 py-2.5 font-mono text-xs transition-colors ${
                          selectedSize === sz
                            ? "border-accent bg-accent text-accent-foreground"
                            : "border-border bg-card text-foreground hover:border-accent"
                        }`}
                      >
                        {sz}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Primary CTAs */}
                <div className="space-y-3 pt-2">
                  <button
                    type="button"
                    onClick={() => openTryOnAnywhere(product)}
                    className="flex w-full items-center justify-center gap-2 rounded-lg border border-accent bg-accent py-4 font-mono text-xs font-medium uppercase tracking-[0.18em] text-accent-foreground transition-opacity hover:opacity-90"
                  >
                    <Sparkles className="h-4 w-4" />
                    <span>Try On Anywhere · Live Leffa + Video Preview</span>
                  </button>

                  <div className="grid grid-cols-5 gap-3">
                    <button
                      type="button"
                      onClick={handleAddToBag}
                      disabled={adding || (product.stock_count ?? 1) <= 0}
                      className="col-span-4 flex items-center justify-center gap-2 rounded-lg border border-primary bg-primary py-3.5 font-mono text-xs font-medium uppercase tracking-[0.18em] text-primary-foreground transition-colors hover:bg-transparent hover:text-foreground disabled:opacity-50"
                    >
                      <ShoppingBag className="h-4 w-4" />
                      <span>
                        {(product.stock_count ?? 1) <= 0
                          ? "Out of Stock"
                          : adding
                          ? "Adding..."
                          : `Add Size ${selectedSize} to Bag`}
                      </span>
                    </button>

                    <button
                      type="button"
                      onClick={() => toggleWishlist(product.id)}
                      aria-label="Toggle wishlist"
                      className="col-span-1 flex items-center justify-center rounded-lg border border-border bg-card hover:border-accent"
                    >
                      <Heart
                        className={`h-4 w-4 ${inWish ? "fill-accent text-accent" : "text-foreground"}`}
                      />
                    </button>
                  </div>
                </div>

                {/* Prototype Size Suggestion + Garment Measurements Chart */}
                <div className="rounded-xl border border-border bg-surface/50 p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Ruler className="h-4 w-4 text-accent" />
                      <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-foreground">
                        Prototype Size Suggestion (Heuristic — Verify Chart)
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedSize(recommendedSize)}
                      className="rounded-lg border border-accent/50 bg-accent/15 px-2.5 py-1 font-mono text-[10px] text-foreground hover:bg-accent hover:text-accent-foreground"
                    >
                      Apply Size {recommendedSize}
                    </button>
                  </div>

                  <div className="grid grid-cols-3 gap-3 text-xs">
                    <div>
                      <label className="font-mono text-[9px] uppercase text-muted-foreground">
                        Height ({heightCm} cm)
                      </label>
                      <input
                        type="range"
                        min={150}
                        max={200}
                        value={heightCm}
                        onChange={(e) => setHeightCm(Number(e.target.value))}
                        className="mt-1 w-full accent-accent"
                      />
                    </div>
                    <div>
                      <label className="font-mono text-[9px] uppercase text-muted-foreground">
                        Weight ({weightKg} kg)
                      </label>
                      <input
                        type="range"
                        min={45}
                        max={115}
                        value={weightKg}
                        onChange={(e) => setWeightKg(Number(e.target.value))}
                        className="mt-1 w-full accent-accent"
                      />
                    </div>
                    <div>
                      <label className="font-mono text-[9px] uppercase text-muted-foreground">
                        Preference
                      </label>
                      <select
                        value={drapePref}
                        onChange={(e) => setDrapePref(e.target.value as "Fitted" | "Balanced" | "Relaxed")}
                        className="mt-1 w-full rounded border border-border bg-card px-2 py-1 text-[11px]"
                      >
                        <option value="Fitted">Fitted</option>
                        <option value="Balanced">Balanced</option>
                        <option value="Relaxed">Relaxed</option>
                      </select>
                    </div>
                  </div>

                  {product.size_chart && product.size_chart.length > 0 && (
                    <div className="border-t border-border pt-3 overflow-x-auto">
                      <p className="mb-2 font-mono text-[9px] uppercase tracking-[0.14em] text-muted-foreground">
                        Garment Measurements ({product.fit_type || "Tailored"} Fit · cm)
                      </p>
                      <table className="w-full text-left font-mono text-[10px]">
                        <thead>
                          <tr className="border-b border-border text-muted-foreground">
                            {Object.keys(product.size_chart[0]).map((col) => (
                              <th key={col} className="py-1 pr-3 uppercase">
                                {col.replace("_cm", "")}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {product.size_chart.map((row, idx) => (
                            <tr
                              key={idx}
                              className={`border-b border-border/40 ${
                                String(row.size) === selectedSize ? "bg-accent/15 font-semibold text-foreground" : "text-muted-foreground"
                              }`}
                            >
                              {Object.values(row).map((val, cIdx) => (
                                <td key={cIdx} className="py-1 pr-3">
                                  {String(val)}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                {/* Fabric & Care Specs */}
                <div className="border-t border-border pt-5 space-y-2.5 text-xs">
                  {product.material && (
                    <div className="flex justify-between gap-4">
                      <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                        Composition
                      </span>
                      <span className="text-right text-foreground">{product.material}</span>
                    </div>
                  )}
                  {product.care_instructions && (
                    <div className="flex justify-between gap-4">
                      <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                        Atelier Care
                      </span>
                      <span className="text-right text-muted-foreground">{product.care_instructions}</span>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Verified Try-On Reviews */}
            <section className="mt-16 border-t border-border pt-12">
              <div className="grid gap-10 lg:grid-cols-12">
                <div className="lg:col-span-7 space-y-5">
                  <h2 className="font-serif text-3xl font-normal">
                    Client &amp; Fit Reviews
                  </h2>
                  <div className="space-y-4">
                    {(product.reviews || []).map((rev) => (
                      <div key={rev.id} className="border border-border bg-card p-5 space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="font-medium text-sm">{rev.author_name}</span>
                            {rev.verified_tryon && (
                              <span className="inline-flex items-center gap-1 border border-accent/40 bg-accent/10 px-2 py-0.5 font-mono text-[9px] uppercase tracking-wider text-accent">
                                <Check className="h-2.5 w-2.5" />
                                <span>Verified Try-On</span>
                              </span>
                            )}
                          </div>
                          <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                            {rev.fit_feedback} · {"★".repeat(rev.rating)}
                          </span>
                        </div>
                        <p className="text-xs leading-relaxed text-muted-foreground">{rev.comment}</p>
                      </div>
                    ))}
                  </div>
                </div>

                <form
                  onSubmit={handleReviewSubmit}
                  className="lg:col-span-5 border border-border bg-surface/40 p-6 space-y-4 h-fit"
                >
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-accent" />
                    <h3 className="font-serif text-xl">Leave Fit Feedback</h3>
                  </div>
                  <input
                    type="text"
                    value={reviewAuthor}
                    onChange={(e) => setReviewAuthor(e.target.value)}
                    placeholder="Your name (optional)"
                    className="w-full border border-border bg-card px-3 py-2 text-xs focus:border-accent focus:outline-none"
                  />
                  <div className="grid grid-cols-2 gap-3">
                    <select
                      value={reviewRating}
                      onChange={(e) => setReviewRating(Number(e.target.value))}
                      className="border border-border bg-card px-3 py-2 text-xs"
                    >
                      <option value={5}>5 Stars — Exceptional</option>
                      <option value={4}>4 Stars — Very Good</option>
                      <option value={3}>3 Stars — Good</option>
                      <option value={2}>2 Stars — Fair</option>
                    </select>
                    <select
                      value={reviewFit}
                      onChange={(e) => setReviewFit(e.target.value)}
                      className="border border-border bg-card px-3 py-2 text-xs"
                    >
                      <option value="True to Size">True to Size</option>
                      <option value="Runs Small">Runs Small</option>
                      <option value="Runs Large">Runs Large</option>
                    </select>
                  </div>
                  <textarea
                    rows={3}
                    required
                    value={reviewComment}
                    onChange={(e) => setReviewComment(e.target.value)}
                    placeholder="Share how the silhouette and Leffa preview compared..."
                    className="w-full border border-border bg-card px-3 py-2 text-xs focus:border-accent focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={reviewBusy}
                    className="w-full rounded-lg border border-primary bg-primary py-2.5 font-mono text-[11px] uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent hover:text-accent-foreground"
                  >
                    {reviewBusy ? "Submitting..." : "Publish Review"}
                  </button>
                </form>
              </div>
            </section>
          </>
        )}
      </main>

      <Footer />
    </div>
  );
}

export default function ProductDetailPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" />}>
      <ProductDetailContent />
    </Suspense>
  );
}
