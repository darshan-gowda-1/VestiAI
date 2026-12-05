"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowUpRight, Heart, Search, ShoppingBag, SlidersHorizontal, Sparkles, Star } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { api, ProductItem } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";

type Department = "all" | "men" | "women";

const DEPARTMENTS: { id: Department; label: string; subtitle: string }[] = [
  { id: "all", label: "All Collection", subtitle: "Complete Ready-to-Wear Archive" },
  { id: "men", label: "Men's Wear", subtitle: "Tailored Menswear, Shirting & Trousers" },
  { id: "women", label: "Women's Wear", subtitle: "Silk Dresses, Blouses, Skirts & Outerwear" },
];

const FILTER_CATEGORIES = [
  { slug: "all", label: "All Pieces", hideFor: [] as Department[] },
  { slug: "jacket", label: "Outerwear", hideFor: [] as Department[] },
  { slug: "shirt", label: "Shirting", hideFor: [] as Department[] },
  { slug: "tshirt", label: "Knit & Tees", hideFor: [] as Department[] },
  { slug: "dress", label: "Dresses", hideFor: ["men"] as Department[] },
  { slug: "trousers", label: "Trousers", hideFor: [] as Department[] },
  { slug: "skirt", label: "Skirts", hideFor: ["men"] as Department[] },
];

const FIT_FILTERS = ["all", "Tailored", "Relaxed", "Oversized", "Fluid"];

function ProductsStorefrontContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const urlGender = searchParams.get("gender");
  const department: Department =
    urlGender === "men" ? "men" : urlGender === "women" ? "women" : "all";

  const { openTryOnAnywhere, addToCart, toggleWishlist, wishlistIds } = useStore();

  const [products, setProducts] = useState<ProductItem[]>([]);
  const [activeCategory, setActiveCategory] = useState("all");
  const [fitType, setFitType] = useState("all");
  const [sort, setSort] = useState("featured");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const handleSelectDepartment = (dept: Department) => {
    if (dept === "men" && (activeCategory === "dress" || activeCategory === "skirt")) {
      setActiveCategory("all");
    }
    if (dept === "all") {
      router.push("/products");
    } else {
      router.push(`/products?gender=${dept}`);
    }
  };

  useEffect(() => {
    let active = true;
    Promise.resolve()
      .then(() => {
        if (active) setLoading(true);
        return api.products.list(activeCategory, searchQuery.trim() || undefined, {
          gender: department,
          fitType,
          sort,
        });
      })
      .then((data) => {
        if (active) {
          setProducts(data);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Could not load collection");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activeCategory, department, fitType, sort, searchQuery]);

  const activeDeptInfo = DEPARTMENTS.find((d) => d.id === department) || DEPARTMENTS[0];
  const visibleCategories = FILTER_CATEGORIES.filter((c) => !c.hideFor.includes(department));

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-12 sm:px-8">
        {/* Prominent Department Separation Bar */}
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4 border border-border bg-card p-2">
          <div className="flex flex-wrap gap-1.5">
            {DEPARTMENTS.map((d) => {
              const isSel = department === d.id;
              return (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => handleSelectDepartment(d.id)}
                  className={`px-5 py-2.5 font-mono text-xs uppercase tracking-[0.18em] transition-colors ${
                    isSel
                      ? "bg-accent text-accent-foreground font-semibold"
                      : "text-muted-foreground hover:bg-surface hover:text-foreground"
                  }`}
                >
                  {d.label}
                </button>
              );
            })}
          </div>
          <span className="hidden px-3 font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground md:inline">
            {activeDeptInfo.subtitle}
          </span>
        </div>

        <div className="flex flex-col justify-between gap-6 border-b border-border pb-8 md:flex-row md:items-end">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-accent">
              Ready-To-Wear · Try On Anywhere Enabled
            </p>
            <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight sm:text-5xl">
              {activeDeptInfo.label}
            </h1>
          </div>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div className="relative w-full sm:w-64">
              <Search
                className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                strokeWidth={1.5}
              />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search garments..."
                className="w-full border border-border bg-card py-2.5 pl-10 pr-4 text-xs focus:border-accent focus:outline-none"
              />
            </div>

            <select
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              aria-label="Sort products"
              className="border border-border bg-card px-3 py-2.5 font-mono text-[11px] uppercase tracking-wider text-foreground focus:border-accent focus:outline-none"
            >
              <option value="featured">Sort: Featured</option>
              <option value="price_asc">Price: Low → High</option>
              <option value="price_desc">Price: High → Low</option>
              <option value="rating">Top Rated</option>
              <option value="newest">Newest</option>
            </select>
          </div>
        </div>

        {/* Category Tabs + Fit Filter */}
        <div className="mt-6 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap gap-2">
            {visibleCategories.map((cat) => {
              const active = activeCategory === cat.slug;
              return (
                <button
                  key={cat.slug}
                  type="button"
                  onClick={() => setActiveCategory(cat.slug)}
                  className={`border px-4 py-2 font-mono text-[11px] uppercase tracking-[0.14em] transition-colors ${
                    active
                      ? "border-accent bg-accent text-accent-foreground"
                      : "border-border bg-transparent text-muted-foreground hover:border-foreground/50 hover:text-foreground"
                  }`}
                >
                  {cat.label}
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-3.5 w-3.5 text-muted-foreground" />
            <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
              Silhouette:
            </span>
            <div className="flex flex-wrap gap-1">
              {FIT_FILTERS.map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setFitType(f)}
                  className={`border px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider ${
                    fitType === f
                      ? "border-foreground bg-foreground text-background"
                      : "border-border text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>
        </div>

        {error && (
          <div className="mt-8 border border-destructive/40 bg-destructive/5 p-4 text-xs text-destructive">
            {error}
          </div>
        )}

        {/* Product Grid */}
        {loading ? (
          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <div key={n} className="border border-border bg-surface/40 p-4">
                <div className="aspect-[3/4] bg-muted animate-pulse" />
                <div className="mt-4 h-4 w-2/3 bg-muted animate-pulse" />
              </div>
            ))}
          </div>
        ) : products.length === 0 ? (
          <div className="mt-12 border border-border bg-surface/30 p-16 text-center">
            <p className="font-serif text-2xl italic text-muted-foreground">
              No matching garments found in {activeDeptInfo.label}
            </p>
            <p className="mt-2 text-xs text-muted-foreground">
              Clear your filters or switch department to browse all pieces.
            </p>
            <div className="mt-6 flex justify-center gap-3">
              <button
                type="button"
                onClick={() => {
                  setActiveCategory("all");
                  setFitType("all");
                  setSearchQuery("");
                }}
                className="border border-border px-5 py-3 text-xs uppercase tracking-[0.16em]"
              >
                Reset Filters
              </button>
              <Link
                href="/studio"
                className="inline-flex items-center gap-2 border border-accent bg-accent px-6 py-3 text-xs uppercase tracking-[0.16em] text-accent-foreground"
              >
                <span>Upload Custom Garment</span>
                <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
              </Link>
            </div>
          </div>
        ) : (
          <div className="mt-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
            {products.map((p) => {
              const inWish = wishlistIds.has(p.id);
              const imgUrl = p.images[0]?.url || "/images/garment-blazer.png";
              return (
                <div
                  key={p.id}
                  className="group flex flex-col border border-border bg-card transition-all duration-300 hover:-translate-y-1 hover:border-accent/60 hover:shadow-[0_18px_40px_-15px_rgba(212,175,117,0.18)]"
                >
                  <div className="relative aspect-[3/4] overflow-hidden bg-surface">
                    <Link href={`/products/${p.id}`} className="block h-full w-full">
                      <img
                        src={imgUrl}
                        alt={p.name}
                        className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-105"
                      />
                    </Link>

                    <div className="absolute left-3 top-3 flex items-center gap-1.5">
                      <span className="border border-border/80 bg-background/85 px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.14em] text-foreground backdrop-blur-md">
                        {p.gender === "men" ? "Men" : p.gender === "women" ? "Women" : "Unisex"}
                      </span>
                      <span className="border border-accent/40 bg-background/85 px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.14em] text-accent backdrop-blur-md">
                        {p.fit_type || "Tailored"}
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={() => toggleWishlist(p.id)}
                      aria-label="Save to wishlist"
                      className="absolute right-3 top-3 flex h-8 w-8 items-center justify-center border border-border/80 bg-background/80 backdrop-blur-md hover:border-accent"
                    >
                      <Heart
                        className={`h-3.5 w-3.5 ${inWish ? "fill-accent text-accent" : "text-foreground"}`}
                        strokeWidth={1.5}
                      />
                    </button>
                  </div>

                  <div className="flex flex-1 flex-col justify-between p-5">
                    <div>
                      <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                        <span>{p.category_name || "Garment"}</span>
                        <span className="flex items-center gap-2">
                          <span className="inline-flex items-center gap-1 text-accent">
                            <Star className="h-3 w-3 fill-accent" />
                            {(p.rating_avg || 4.9).toFixed(1)}
                          </span>
                          {p.price !== undefined && p.price !== null && (
                            <span className="text-foreground font-medium">${p.price.toFixed(0)}</span>
                          )}
                        </span>
                      </div>

                      <Link href={`/products/${p.id}`}>
                        <h3 className="mt-2 font-serif text-2xl font-normal text-foreground group-hover:text-accent transition-colors">
                          {p.name}
                        </h3>
                      </Link>

                      {p.description && (
                        <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-muted-foreground">
                          {p.description}
                        </p>
                      )}

                      {/* Color Swatches */}
                      {p.colors && p.colors.length > 0 && (
                        <div className="mt-3 flex items-center gap-1.5">
                          {p.colors.map((c) => (
                            <span
                              key={c.name}
                              title={c.name}
                              className="h-3 w-3 rounded-full border border-border"
                              style={{ backgroundColor: c.hex }}
                            />
                          ))}
                          <span className="ml-1 font-mono text-[10px] text-muted-foreground">
                            {(p.sizes || ["XS", "S", "M", "L"]).join(" · ")}
                          </span>
                        </div>
                      )}
                    </div>

                    <div className="mt-5 grid grid-cols-2 gap-2.5">
                      <button
                        type="button"
                        onClick={() => openTryOnAnywhere(p)}
                        className="flex items-center justify-center gap-1.5 border border-accent bg-accent py-2.5 font-mono text-[10px] font-medium uppercase tracking-[0.14em] text-accent-foreground transition-opacity hover:opacity-90"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        <span>Try On</span>
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          addToCart({
                            productId: p.id,
                            size: p.sizes?.[1] || p.sizes?.[0] || "M",
                            colorName: p.colors?.[0]?.name || "Atelier Default",
                          })
                        }
                        className="flex items-center justify-center gap-1.5 border border-primary bg-primary py-2.5 font-mono text-[10px] font-medium uppercase tracking-[0.14em] text-primary-foreground transition-colors hover:bg-transparent hover:text-foreground"
                      >
                        <ShoppingBag className="h-3.5 w-3.5" />
                        <span>Add to Bag</span>
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}

export default function ProductsPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" />}>
      <ProductsStorefrontContent />
    </Suspense>
  );
}
