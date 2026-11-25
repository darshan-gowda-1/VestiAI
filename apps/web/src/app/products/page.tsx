"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Search } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { api, ProductItem } from "@/lib/api";

const FILTER_CATEGORIES = [
  { slug: "all", label: "All Pieces" },
  { slug: "jacket", label: "Outerwear" },
  { slug: "shirt", label: "Shirting" },
  { slug: "tshirt", label: "Knit & Tees" },
  { slug: "dress", label: "Dresses" },
  { slug: "trousers", label: "Trousers" },
  { slug: "skirt", label: "Skirts" },
];

export default function ProductsPage() {
  const [products, setProducts] = useState<ProductItem[]>([]);
  const [activeCategory, setActiveCategory] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.resolve()
      .then(() => {
        if (active) setLoading(true);
        return api.products.list(activeCategory, searchQuery.trim() || undefined);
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
  }, [activeCategory, searchQuery]);

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-12 sm:px-8">
        <div className="flex flex-col justify-between gap-6 border-b border-border pb-8 md:flex-row md:items-end">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
              Seasonal Archive
            </p>
            <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight sm:text-5xl">
              Garment Collection
            </h1>
          </div>

          <div className="relative w-full md:w-72">
            <Search
              className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              strokeWidth={1.5}
            />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search garments..."
              className="w-full border border-border bg-card py-2.5 pl-10 pr-4 text-xs focus:border-foreground focus:outline-none"
            />
          </div>
        </div>

        {/* Category Tabs */}
        <div className="mt-6 flex flex-wrap gap-2">
          {FILTER_CATEGORIES.map((cat) => {
            const active = activeCategory === cat.slug;
            return (
              <button
                key={cat.slug}
                type="button"
                onClick={() => setActiveCategory(cat.slug)}
                className={`border px-4 py-2 font-mono text-[11px] uppercase tracking-[0.14em] transition-colors ${
                  active
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-transparent text-muted-foreground hover:border-foreground/50 hover:text-foreground"
                }`}
              >
                {cat.label}
              </button>
            );
          })}
        </div>

        {error && (
          <div className="mt-8 border border-destructive/40 bg-destructive/5 p-4 text-xs text-destructive">
            {error}
          </div>
        )}

        {/* Product Grid */}
        {loading ? (
          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="border border-border bg-surface/40 p-4">
                <div className="aspect-[3/4] bg-muted animate-pulse" />
                <div className="mt-4 h-4 w-2/3 bg-muted animate-pulse" />
              </div>
            ))}
          </div>
        ) : products.length === 0 ? (
          <div className="mt-12 border border-border bg-surface/30 p-16 text-center">
            <p className="font-serif text-2xl italic text-muted-foreground">
              No matching garments found
            </p>
            <p className="mt-2 text-xs text-muted-foreground">
              Try clearing your search or selecting another category, or upload your own reference directly in the studio.
            </p>
            <Link
              href="/studio"
              className="mt-6 inline-flex items-center gap-2 border border-primary bg-primary px-6 py-3 text-xs uppercase tracking-[0.16em] text-primary-foreground"
            >
              <span>Upload Custom Garment</span>
              <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
            </Link>
          </div>
        ) : (
          <div className="mt-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
            {products.map((p) => (
              <div
                key={p.id}
                className="group flex flex-col border border-border bg-card transition-colors hover:border-foreground/40"
              >
                <div className="aspect-[3/4] overflow-hidden bg-surface">
                  <img
                    src={p.images[0]?.url || "/images/garment-blazer.png"}
                    alt={p.name}
                    className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
                  />
                </div>
                <div className="flex flex-1 flex-col justify-between p-5">
                  <div>
                    <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                      <span>{p.category_name || "Garment"}</span>
                      {p.price !== undefined && p.price !== null && (
                        <span>${p.price.toFixed(0)}</span>
                      )}
                    </div>
                    <h3 className="mt-2 font-serif text-2xl font-normal text-foreground">
                      {p.name}
                    </h3>
                    {p.description && (
                      <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-muted-foreground">
                        {p.description}
                      </p>
                    )}
                  </div>

                  <Link
                    href={`/studio?productId=${p.id}`}
                    className="mt-5 flex w-full items-center justify-center gap-2 border border-primary bg-primary py-3 font-mono text-[11px] uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent"
                  >
                    <span>Try in Studio</span>
                    <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}
