"use client";

import Link from "next/link";
import { ArrowRight, Minus, Plus, ShoppingBag, Sparkles, Trash2, X } from "lucide-react";
import { useStore } from "@/components/StoreProvider";

export function CartDrawer() {
  const { cart, cartOpen, setCartOpen, updateCartQuantity, removeCartItem } = useStore();

  if (!cartOpen) return null;

  const freeShippingThreshold = 250;
  const remainingForFreeShipping = Math.max(0, freeShippingThreshold - cart.subtotal_usd);
  const progressPct = Math.min(100, (cart.subtotal_usd / freeShippingThreshold) * 100);

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        className="fixed inset-0 bg-black/70 backdrop-blur-xs transition-opacity"
        onClick={() => setCartOpen(false)}
      />

      <aside className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-border bg-background text-foreground shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-border px-6 py-5">
          <div className="flex items-center gap-2.5">
            <ShoppingBag className="h-4 w-4 text-accent" strokeWidth={1.5} />
            <h2 className="font-serif text-xl font-medium">Atelier Shopping Bag</h2>
            <span className="border border-border bg-surface px-2 py-0.5 font-mono text-[10px] text-accent">
              {cart.item_count}
            </span>
          </div>
          <button
            type="button"
            onClick={() => setCartOpen(false)}
            aria-label="Close bag"
            className="p-1 text-muted-foreground transition-colors hover:text-foreground"
          >
            <X className="h-5 w-5" strokeWidth={1.5} />
          </button>
        </div>

        {/* Free Shipping Progress */}
        <div className="border-b border-border bg-surface/60 px-6 py-3">
          <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
            {remainingForFreeShipping === 0
              ? "Complimentary white-glove courier shipping unlocked"
              : `Add $${remainingForFreeShipping.toFixed(0)} more for complimentary atelier courier`}
          </p>
          <div className="mt-2 h-1 w-full overflow-hidden bg-muted">
            <div
              className="h-full bg-accent transition-all duration-500"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>

        {/* Items */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {cart.items.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center py-12">
              <ShoppingBag className="h-10 w-10 text-muted-foreground/40" strokeWidth={1.2} />
              <p className="mt-4 font-serif text-2xl italic text-muted-foreground">
                Your bag is currently empty
              </p>
              <p className="mt-2 max-w-xs text-xs text-muted-foreground">
                Explore the curated luxury collection and preview any silhouette with Try On Anywhere before adding to bag.
              </p>
              <Link
                href="/products"
                onClick={() => setCartOpen(false)}
                className="mt-6 inline-flex items-center gap-2 rounded-lg border border-primary bg-primary px-6 py-3 font-mono text-[11px] uppercase tracking-[0.16em] text-primary-foreground"
              >
                <span>Browse Collection</span>
                <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.5} />
              </Link>
            </div>
          ) : (
            cart.items.map((item) => (
              <div key={item.id} className="flex gap-4 border-b border-border pb-5">
                <Link
                  href={`/products/${item.product_id}`}
                  onClick={() => setCartOpen(false)}
                  className="h-28 w-22 shrink-0 overflow-hidden border border-border bg-surface"
                >
                  <img
                    src={item.tryon_result_url || item.image_url || "/images/garment-blazer.png"}
                    alt={item.product_name}
                    className="h-full w-full object-cover"
                  />
                </Link>

                <div className="flex flex-1 flex-col justify-between">
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <Link
                        href={`/products/${item.product_id}`}
                        onClick={() => setCartOpen(false)}
                        className="font-serif text-base font-medium leading-snug hover:text-accent"
                      >
                        {item.product_name}
                      </Link>
                      <button
                        type="button"
                        onClick={() => removeCartItem(item.id)}
                        aria-label="Remove item"
                        className="text-muted-foreground hover:text-destructive"
                      >
                        <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                      </button>
                    </div>

                    <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
                      Size {item.size} · {item.color_name}
                    </p>

                    {item.tryon_job_id && (
                      <span className="mt-1.5 inline-flex items-center gap-1 border border-accent/40 bg-accent/10 px-2 py-0.5 font-mono text-[9px] uppercase tracking-[0.12em] text-accent">
                        <Sparkles className="h-2.5 w-2.5" strokeWidth={1.5} />
                        <span>Verified via Leffa Try-On</span>
                      </span>
                    )}
                  </div>

                  <div className="mt-3 flex items-center justify-between">
                    <div className="inline-flex items-center border border-border">
                      <button
                        type="button"
                        onClick={() =>
                          item.quantity > 1
                            ? updateCartQuantity(item.id, item.quantity - 1)
                            : removeCartItem(item.id)
                        }
                        className="px-2 py-1 text-muted-foreground hover:text-foreground"
                        aria-label="Decrease quantity"
                      >
                        <Minus className="h-3 w-3" />
                      </button>
                      <span className="px-3 font-mono text-xs">{item.quantity}</span>
                      <button
                        type="button"
                        onClick={() => updateCartQuantity(item.id, Math.min(10, item.quantity + 1))}
                        className="px-2 py-1 text-muted-foreground hover:text-foreground"
                        aria-label="Increase quantity"
                      >
                        <Plus className="h-3 w-3" />
                      </button>
                    </div>

                    <span className="font-mono text-sm font-medium text-foreground">
                      ${item.line_total_usd.toFixed(0)}
                    </span>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Footer Checkout */}
        {cart.items.length > 0 && (
          <div className="border-t border-border bg-surface/60 px-6 py-5 space-y-4">
            <div className="flex items-center justify-between text-xs text-muted-foreground">
              <span className="font-mono uppercase tracking-[0.14em]">Promo Hint</span>
              <span className="font-mono text-accent">Use ATELIER20 for 20% off</span>
            </div>
            <div className="flex items-baseline justify-between">
              <span className="font-mono text-xs uppercase tracking-[0.16em] text-muted-foreground">
                Subtotal
              </span>
              <span className="font-serif text-2xl font-medium">
                ${cart.subtotal_usd.toFixed(2)}
              </span>
            </div>
            <Link
              href="/checkout"
              onClick={() => setCartOpen(false)}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-primary bg-primary py-3.5 font-mono text-xs font-medium uppercase tracking-[0.18em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent hover:text-accent-foreground"
            >
              <span>Proceed to Checkout</span>
              <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
            </Link>
          </div>
        )}
      </aside>
    </div>
  );
}
