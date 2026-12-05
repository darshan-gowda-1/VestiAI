"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Film, Heart, Rotate3D, ShoppingBag, Sparkles, Star } from "lucide-react";
import { api, ProductItem } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";
import { Garment3DShowcase } from "@/components/Garment3DShowcase";
import { ImageToVideoPlayer } from "@/components/ImageToVideoPlayer";

const FALLBACK_SHOWCASE = [
  {
    name: "Atelier Charcoal Wool Blazer",
    category: "Outerwear",
    price: 340,
    image: "/images/garment-blazer.png",
  },
  {
    name: "Champagne Mulberry Silk Blouse",
    category: "Shirting",
    price: 230,
    image: "/images/garment-silk-blouse.png",
  },
  {
    name: "Obsidian Lambskin Cropped Moto Jacket",
    category: "Outerwear",
    price: 680,
    image: "/images/garment-leather-jacket.png",
  },
  {
    name: "Emerald Velvet Evening Column Dress",
    category: "Dresses",
    price: 420,
    image: "/images/garment-gown.png",
  },
];

export function HomeShowcaseClient() {
  const { openTryOnAnywhere, addToCart, toggleWishlist, wishlistIds } = useStore();
  const [products, setProducts] = useState<ProductItem[]>([]);
  const [deptFilter, setDeptFilter] = useState<"all" | "men" | "women">("all");
  const [stageMode, setStageMode] = useState<"3d" | "video">("3d");
  const [active3DIdx, setActive3DIdx] = useState(0);

  useEffect(() => {
    api.products
      .list(undefined, undefined, { sort: "featured" })
      .then((items) => setProducts(items))
      .catch(() => setProducts([]));
  }, []);

  const filteredProducts =
    deptFilter === "all"
      ? products
      : products.filter((p) => p.gender === deptFilter);

  const showcasePool =
    products.length > 0
      ? products.slice(0, 4).map((p) => ({
          id: p.id,
          name: p.name,
          category: p.category_name || "Atelier",
          price: p.price || 0,
          image: p.images[0]?.url || "/images/garment-blazer.png",
          product: p,
        }))
      : FALLBACK_SHOWCASE.map((f, i) => ({
          id: `fallback-${i}`,
          name: f.name,
          category: f.category,
          price: f.price,
          image: f.image,
          product: null as ProductItem | null,
        }));

  const activePiece = showcasePool[active3DIdx] || showcasePool[0];

  return (
    <>
      {/* ── Interactive 3D & Image-to-Video Flagship Stage ───────────────── */}
      <section className="border-b border-border bg-surface/40 py-20">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
            <div className="lg:col-span-5 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3.5 py-1.5 font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
                <Rotate3D className="h-3.5 w-3.5 text-accent" />
                <span>3D Garment Stage &amp; Live Motion</span>
              </div>

              <h2 className="font-serif text-3xl font-normal tracking-tight sm:text-5xl">
                Inspect in <span className="italic text-accent">3D space</span>, then animate into runway motion.
              </h2>

              <p className="text-sm leading-relaxed text-muted-foreground">
                Every silhouette in VestiAI pairs physical fabric metadata with calm WebGL 3D inspection and our{" "}
                <strong className="text-foreground font-medium">Photo → Fitted Look → Live Runway Video</strong> transition engine.
              </p>

              {/* Mode Selector */}
              <div className="inline-flex rounded-xl border border-border bg-card p-1">
                <button
                  type="button"
                  onClick={() => setStageMode("3d")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 font-mono text-[11px] uppercase tracking-[0.14em] transition-all duration-300 ${
                    stageMode === "3d"
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <Rotate3D className="h-3.5 w-3.5" />
                  <span>3D Orbital Stage</span>
                </button>
                <button
                  type="button"
                  onClick={() => setStageMode("video")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 font-mono text-[11px] uppercase tracking-[0.14em] transition-all duration-300 ${
                    stageMode === "video"
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <Film className="h-3.5 w-3.5" />
                  <span>Image → Live Video</span>
                </button>
              </div>

              {/* Piece switcher for 3D Stage */}
              <div className="space-y-2 pt-2">
                <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                  Select Look to Inspect in 3D
                </p>
                <div className="grid grid-cols-2 gap-2.5">
                  {showcasePool.map((item, idx) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        setActive3DIdx(idx);
                        setStageMode("3d");
                      }}
                      className={`flex items-center gap-3 rounded-lg border p-2.5 text-left transition-all duration-300 ${
                        active3DIdx === idx && stageMode === "3d"
                          ? "border-accent bg-accent/10"
                          : "border-border bg-card hover:border-primary/40"
                      }`}
                    >
                      <img
                        src={item.image}
                        alt={item.name}
                        className="h-11 w-9 shrink-0 rounded object-cover border border-border"
                      />
                      <div className="min-w-0">
                        <p className="truncate font-serif text-sm font-medium">{item.name}</p>
                        <p className="font-mono text-[10px] text-accent">${item.price.toFixed(0)}</p>
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              {activePiece.product && (
                <div className="flex flex-wrap gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => activePiece.product && openTryOnAnywhere(activePiece.product)}
                    className="inline-flex items-center gap-2 rounded-lg border border-primary bg-primary px-5 py-3 font-mono text-[11px] uppercase tracking-[0.16em] text-primary-foreground transition-all duration-300 hover:bg-accent hover:border-accent hover:text-accent-foreground"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    <span>Try On This Look</span>
                  </button>
                  <Link
                    href={`/products/${activePiece.product.id}`}
                    className="inline-flex items-center gap-2 rounded-lg border border-border bg-card px-5 py-3 font-mono text-[11px] uppercase tracking-[0.16em] text-foreground transition-colors hover:border-primary"
                  >
                    <span>Product Specs</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              )}
            </div>

            <div className="lg:col-span-7">
              {stageMode === "3d" ? (
                <Garment3DShowcase
                  imageUrl={activePiece.image}
                  title={activePiece.name}
                  subtitle={`${activePiece.category} · $${activePiece.price.toFixed(0)}`}
                />
              ) : (
                <div className="border border-border bg-card p-5">
                  <div className="mb-3 flex items-center justify-between border-b border-border pb-3">
                    <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-accent">
                      Live Image-to-Video Demo · Photo → Leffa Blazer Fit → Motion
                    </span>
                    <span className="font-mono text-[10px] text-muted-foreground">60FPS Canvas / .webm</span>
                  </div>
                  <ImageToVideoPlayer
                    personUrl="/images/model-portrait.png"
                    resultUrl="/images/model-after.png"
                  />
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* ── Men's Wear vs Women's Wear Editorial Departments ─────────────── */}
      <section className="border-b border-border bg-background py-16">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="grid gap-8 md:grid-cols-2">
            <Link
              href="/products?gender=men"
              className="group relative flex min-h-[290px] items-end overflow-hidden rounded-xl border border-border bg-card p-8 transition-all duration-700 cinematic-ease hover:border-accent"
            >
              <img
                src="/images/garment-blazer.png"
                alt="Men's Wear"
                className="absolute right-0 top-0 h-full w-1/2 object-cover opacity-80 transition-transform duration-700 cinematic-ease group-hover:scale-[1.03]"
              />
              <div className="absolute inset-0 bg-gradient-to-r from-card via-card/90 to-transparent" />
              <div className="relative z-10 max-w-xs space-y-2">
                <span className="font-mono text-[10px] uppercase tracking-[0.22em] text-secondary">
                  Department 01
                </span>
                <h3 className="font-serif text-3xl font-normal text-foreground">
                  Men&apos;s Wear
                </h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Architectural wool blazers, brushed oxford shirting, heavyweight tees, and double-pleated trousers.
                </p>
                <span className="inline-flex items-center gap-1.5 pt-2 font-mono text-[11px] uppercase tracking-[0.16em] text-foreground group-hover:text-accent transition-colors">
                  <span>Shop Men&apos;s Atelier</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </div>
            </Link>

            <Link
              href="/products?gender=women"
              className="group relative flex min-h-[290px] items-end overflow-hidden rounded-xl border border-border bg-card p-8 transition-all duration-700 cinematic-ease hover:border-accent"
            >
              <img
                src="/images/garment-silk-blouse.png"
                alt="Women's Wear"
                className="absolute right-0 top-0 h-full w-1/2 object-cover opacity-80 transition-transform duration-700 cinematic-ease group-hover:scale-[1.03]"
              />
              <div className="absolute inset-0 bg-gradient-to-r from-card via-card/90 to-transparent" />
              <div className="relative z-10 max-w-xs space-y-2">
                <span className="font-mono text-[10px] uppercase tracking-[0.22em] text-secondary">
                  Department 02
                </span>
                <h3 className="font-serif text-3xl font-normal text-foreground">
                  Women&apos;s Wear
                </h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Bias-cut mulberry silk dresses, champagne blouses, satin midi skirts, lambskin moto &amp; camel overcoats.
                </p>
                <span className="inline-flex items-center gap-1.5 pt-2 font-mono text-[11px] uppercase tracking-[0.16em] text-foreground group-hover:text-accent transition-colors">
                  <span>Shop Women&apos;s Atelier</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </div>
            </Link>
          </div>
        </div>
      </section>

      {/* ── Curated E-Commerce Storefront Strip ──────────────────────────── */}
      <section className="border-b border-border py-20">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="flex flex-col items-start justify-between gap-4 border-b border-border pb-6 sm:flex-row sm:items-end">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-accent">
                Shop &amp; Try On Anywhere
              </p>
              <h2 className="mt-2 font-serif text-3xl font-normal tracking-tight sm:text-4xl">
                Curated Luxury Ready-to-Wear
              </h2>
            </div>

            <div className="flex flex-wrap items-center gap-4">
              <div className="inline-flex rounded-xl border border-border bg-card p-1">
                {(
                  [
                    ["all", "All"],
                    ["men", "Men"],
                    ["women", "Women"],
                  ] as const
                ).map(([g, lbl]) => (
                  <button
                    key={g}
                    type="button"
                    onClick={() => setDeptFilter(g)}
                    className={`rounded-lg px-3.5 py-1.5 font-mono text-[10px] uppercase tracking-[0.14em] transition-all duration-300 ${
                      deptFilter === g
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {lbl}
                  </button>
                ))}
              </div>

              <Link
                href={deptFilter === "all" ? "/products" : `/products?gender=${deptFilter}`}
                className="inline-flex items-center gap-1.5 font-mono text-xs uppercase tracking-[0.16em] text-foreground hover:text-accent transition-colors"
              >
                <span>View All ({filteredProducts.length || products.length})</span>
                <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.5} />
              </Link>
            </div>
          </div>

          <div className="mt-12 grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
            {(filteredProducts.length > 0 ? filteredProducts.slice(0, 8) : []).map((item) => {
              const inWish = wishlistIds.has(item.id);
              const imgUrl = item.images[0]?.url || "/images/garment-blazer.png";
              return (
                <div
                  key={item.id}
                  className="group relative flex flex-col overflow-hidden rounded-xl border border-border/80 bg-card transition-all duration-700 cinematic-ease hover:-translate-y-1 hover:border-accent/70 hover:shadow-[0_22px_50px_-18px_rgba(21,21,21,0.12)]"
                >
                  <div className="relative aspect-[3/4] overflow-hidden bg-surface">
                    <Link href={`/products/${item.id}`} className="block h-full w-full">
                      <img
                        src={imgUrl}
                        alt={item.name}
                        className="h-full w-full object-cover transition-transform duration-700 cinematic-ease group-hover:scale-[1.03]"
                      />
                    </Link>

                    <button
                      type="button"
                      onClick={() => toggleWishlist(item.id)}
                      aria-label="Toggle wishlist"
                      className="absolute right-3.5 top-3.5 flex h-8 w-8 items-center justify-center rounded-full border border-border/70 bg-background/85 backdrop-blur-md transition-colors hover:border-accent"
                    >
                      <Heart
                        className={`h-3.5 w-3.5 ${inWish ? "fill-accent text-accent" : "text-foreground"}`}
                        strokeWidth={1.5}
                      />
                    </button>
                  </div>

                  <div className="flex flex-1 flex-col justify-between p-5">
                    <div>
                      <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.16em] text-secondary">
                        <span>
                          {item.gender === "men" ? "Men · " : item.gender === "women" ? "Women · " : ""}
                          {item.category_name || "Atelier"}
                        </span>
                        <span className="flex items-center gap-1 text-muted-foreground">
                          <Star className="h-2.5 w-2.5 fill-accent text-accent" />
                          <span>{(item.rating_avg || 4.9).toFixed(1)}</span>
                        </span>
                      </div>
                      <Link href={`/products/${item.id}`}>
                        <h3 className="mt-2 font-serif text-xl font-normal text-foreground group-hover:text-accent transition-colors">
                          {item.name}
                        </h3>
                      </Link>
                    </div>
                    <div className="mt-4 space-y-3 border-t border-border/60 pt-3">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-sm font-medium text-foreground">
                          ${(item.price || 0).toFixed(0)}
                        </span>
                        <div className="flex items-center gap-1.5">
                          {(item.colors || []).slice(0, 3).map((c) => (
                            <span
                              key={c.name}
                              title={c.name}
                              className="h-2.5 w-2.5 rounded-full border border-border"
                              style={{ backgroundColor: c.hex }}
                            />
                          ))}
                        </div>
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <button
                          type="button"
                          onClick={() => openTryOnAnywhere(item)}
                          className="flex items-center justify-center gap-1.5 rounded-lg border border-accent bg-accent py-2 font-mono text-[10px] font-medium uppercase tracking-[0.12em] text-accent-foreground transition-opacity hover:opacity-90"
                        >
                          <Sparkles className="h-3 w-3" />
                          <span>Try On</span>
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            addToCart({
                              productId: item.id,
                              size: item.sizes?.[1] || "M",
                              colorName: item.colors?.[0]?.name || "Atelier Default",
                            })
                          }
                          className="flex items-center justify-center gap-1.5 rounded-lg border border-primary bg-primary py-2 font-mono text-[10px] font-medium uppercase tracking-[0.12em] text-primary-foreground transition-colors hover:bg-transparent hover:text-foreground"
                        >
                          <ShoppingBag className="h-3 w-3" />
                          <span>Add Bag</span>
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}

            {products.length === 0 &&
              FALLBACK_SHOWCASE.map((item) => (
                <Link
                  key={item.name}
                  href="/products"
                  className="group block border border-border bg-card transition-colors hover:border-accent"
                >
                  <div className="aspect-[3/4] overflow-hidden bg-surface">
                    <img
                      src={item.image}
                      alt={item.name}
                      className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                    />
                  </div>
                  <div className="p-4">
                    <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                      <span>{item.category}</span>
                      <span>${item.price}</span>
                    </div>
                    <h3 className="mt-1.5 font-serif text-lg font-medium text-foreground">
                      {item.name}
                    </h3>
                  </div>
                </Link>
              ))}
          </div>
        </div>
      </section>
    </>
  );
}
