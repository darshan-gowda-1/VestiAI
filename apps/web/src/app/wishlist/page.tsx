"use client";

import Link from "next/link";
import { ArrowRight, Heart, ShoppingBag, Sparkles, Trash2 } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { useStore } from "@/components/StoreProvider";

export default function WishlistPage() {
  const { wishlistItems, toggleWishlist, addToCart, openTryOnAnywhere } = useStore();

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-12 sm:px-8">
        <div className="border-b border-border pb-6">
          <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-accent">
            Saved Curations
          </p>
          <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight">
            Atelier Wishlist ({wishlistItems.length})
          </h1>
        </div>

        {wishlistItems.length === 0 ? (
          <div className="mt-12 border border-border bg-surface/30 p-16 text-center">
            <Heart className="mx-auto h-8 w-8 text-muted-foreground/50" strokeWidth={1.3} />
            <p className="mt-4 font-serif text-2xl italic text-muted-foreground">
              Your wishlist is empty
            </p>
            <p className="mt-2 text-xs text-muted-foreground">
              Save pieces from the collection to compare silhouettes with Try On Anywhere.
            </p>
            <Link
              href="/products"
              className="mt-6 inline-flex items-center gap-2 border border-accent bg-accent px-6 py-3 font-mono text-[11px] uppercase tracking-[0.16em] text-accent-foreground"
            >
              <span>Explore Collection</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        ) : (
          <div className="mt-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
            {wishlistItems.map((p) => (
              <div key={p.id} className="border border-border bg-card flex flex-col">
                <Link href={`/products/${p.id}`} className="aspect-[3/4] overflow-hidden bg-surface block">
                  <img
                    src={p.images[0]?.url || "/images/garment-blazer.png"}
                    alt={p.name}
                    className="h-full w-full object-cover"
                  />
                </Link>
                <div className="p-5 flex-1 flex flex-col justify-between space-y-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
                        {p.category_name} · ${(p.price || 0).toFixed(0)}
                      </p>
                      <h2 className="mt-1 font-serif text-xl font-normal">{p.name}</h2>
                    </div>
                    <button
                      type="button"
                      onClick={() => toggleWishlist(p.id)}
                      aria-label="Remove from wishlist"
                      className="text-muted-foreground hover:text-destructive"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="grid grid-cols-2 gap-2.5">
                    <button
                      type="button"
                      onClick={() => openTryOnAnywhere(p)}
                      className="flex items-center justify-center gap-1.5 rounded-lg border border-accent bg-accent py-2.5 font-mono text-[10px] uppercase tracking-[0.14em] text-accent-foreground"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>Try On</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        addToCart({
                          productId: p.id,
                          size: p.sizes?.[1] || "M",
                          colorName: p.colors?.[0]?.name || "Atelier Default",
                        })
                      }
                      className="flex items-center justify-center gap-1.5 rounded-lg border border-primary bg-primary py-2.5 font-mono text-[10px] uppercase tracking-[0.14em] text-primary-foreground"
                    >
                      <ShoppingBag className="h-3.5 w-3.5" />
                      <span>Add Bag</span>
                    </button>
                  </div>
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
