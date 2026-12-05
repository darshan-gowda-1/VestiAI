"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle2, Lock, ShoppingBag, Sparkles, Tag } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { api, OrderRecord } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";

export default function CheckoutPage() {
  const router = useRouter();
  const { cart, refreshStore } = useStore();

  const [shippingName, setShippingName] = useState("");
  const [shippingEmail, setShippingEmail] = useState("");
  const [shippingAddress, setShippingAddress] = useState("");
  const [shippingCity, setShippingCity] = useState("");
  const [shippingCountry, setShippingCountry] = useState("United States");
  const [promoCode, setPromoCode] = useState("ATELIER20");
  const [cardLast4, setCardLast4] = useState("4242");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmedOrder, setConfirmedOrder] = useState<OrderRecord | null>(null);

  const normalizedPromo = promoCode.trim().toUpperCase();
  const discountRate =
    normalizedPromo === "ATELIER20"
      ? 0.2
      : normalizedPromo === "VESTIAI15"
      ? 0.15
      : normalizedPromo === "RUNWAY10"
      ? 0.1
      : 0;
  const discountUsd = cart.subtotal_usd * discountRate;
  const taxableUsd = Math.max(0, cart.subtotal_usd - discountUsd);
  const taxUsd = taxableUsd * 0.085;
  const shippingUsd = taxableUsd >= 250 || cart.subtotal_usd === 0 ? 0 : 18;
  const totalUsd = Math.max(0, taxableUsd + taxUsd + shippingUsd);

  const handleCheckout = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.ensureSession();
      const order = await api.orders.create({
        shipping_name: shippingName,
        shipping_email: shippingEmail,
        shipping_address: shippingAddress,
        shipping_city: shippingCity,
        shipping_country: shippingCountry,
        promo_code: normalizedPromo || undefined,
        payment_last4: cardLast4.slice(-4).padStart(4, "4"),
      });
      await refreshStore();
      setConfirmedOrder(order);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Checkout failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-12 sm:px-8">
        {confirmedOrder ? (
          <div className="mx-auto max-w-2xl border border-accent/50 bg-card p-10 text-center space-y-5">
            <CheckCircle2 className="mx-auto h-12 w-12 text-accent" strokeWidth={1.4} />
            <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-accent">
              Atelier Order Confirmed · {confirmedOrder.order_number}
            </p>
            <h1 className="font-serif text-4xl font-normal">
              Thank you, {confirmedOrder.shipping_name}
            </h1>
            <p className="text-xs leading-relaxed text-muted-foreground">
              Your curated order has been recorded. Dispatch confirmation sent to{" "}
              <strong className="text-foreground">{confirmedOrder.shipping_email}</strong>.
            </p>
            <div className="border-t border-b border-border py-4 text-left space-y-2 text-xs">
              {confirmedOrder.items.map((it) => (
                <div key={it.id} className="flex justify-between">
                  <span>
                    {it.product_name} ({it.size} × {it.quantity})
                  </span>
                  <span className="font-mono">${(it.unit_price_usd * it.quantity).toFixed(2)}</span>
                </div>
              ))}
              <div className="flex justify-between border-t border-border pt-2 font-mono font-semibold text-accent">
                <span>Total Paid (•••• {confirmedOrder.payment_last4})</span>
                <span>${confirmedOrder.total_usd.toFixed(2)}</span>
              </div>
            </div>
            <div className="flex flex-wrap justify-center gap-3 pt-2">
              <button
                type="button"
                onClick={() => router.push("/orders")}
                className="border border-accent bg-accent px-6 py-3 font-mono text-xs uppercase tracking-[0.16em] text-accent-foreground"
              >
                Track Order
              </button>
              <Link
                href="/products"
                className="border border-border px-6 py-3 font-mono text-xs uppercase tracking-[0.16em]"
              >
                Continue Shopping
              </Link>
            </div>
          </div>
        ) : cart.items.length === 0 ? (
          <div className="border border-border bg-surface/40 p-16 text-center space-y-4">
            <ShoppingBag className="mx-auto h-9 w-9 text-muted-foreground" strokeWidth={1.3} />
            <h1 className="font-serif text-3xl">Your Shopping Bag is Empty</h1>
            <Link
              href="/products"
              className="inline-block border border-accent bg-accent px-6 py-3 font-mono text-xs uppercase tracking-[0.16em] text-accent-foreground"
            >
              Explore Garments
            </Link>
          </div>
        ) : (
          <div className="grid gap-10 lg:grid-cols-12">
            <form onSubmit={handleCheckout} className="lg:col-span-7 space-y-6 rounded-xl border border-border bg-card p-6 sm:p-8">
              <div className="border-b border-border pb-4 space-y-2">
                <span className="inline-block rounded border border-accent/50 bg-accent/15 px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.18em] text-foreground">
                  Simulated Purchase · No Real Payment Processed
                </span>
                <h1 className="font-serif text-3xl font-normal">Shipping &amp; Atelier Dispatch</h1>
              </div>

              {error && (
                <div className="flex items-center gap-2 border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Full Name
                  </label>
                  <input
                    required
                    value={shippingName}
                    onChange={(e) => setShippingName(e.target.value)}
                    placeholder="Alex Mercer"
                    className="mt-1 w-full border border-border bg-background px-3 py-2.5 text-xs focus:border-accent focus:outline-none"
                  />
                </div>
                <div>
                  <label className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Email Address
                  </label>
                  <input
                    required
                    type="email"
                    value={shippingEmail}
                    onChange={(e) => setShippingEmail(e.target.value)}
                    placeholder="alex@atelier.com"
                    className="mt-1 w-full border border-border bg-background px-3 py-2.5 text-xs focus:border-accent focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                  Street Address
                </label>
                <input
                  required
                  value={shippingAddress}
                  onChange={(e) => setShippingAddress(e.target.value)}
                  placeholder="450 Mercer Street, Suite 4B"
                  className="mt-1 w-full border border-border bg-background px-3 py-2.5 text-xs focus:border-accent focus:outline-none"
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    City
                  </label>
                  <input
                    required
                    value={shippingCity}
                    onChange={(e) => setShippingCity(e.target.value)}
                    placeholder="New York"
                    className="mt-1 w-full border border-border bg-background px-3 py-2.5 text-xs focus:border-accent focus:outline-none"
                  />
                </div>
                <div>
                  <label className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Country
                  </label>
                  <input
                    required
                    value={shippingCountry}
                    onChange={(e) => setShippingCountry(e.target.value)}
                    className="mt-1 w-full border border-border bg-background px-3 py-2.5 text-xs focus:border-accent focus:outline-none"
                  />
                </div>
              </div>

              <div className="border-t border-border pt-5 grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    <Tag className="h-3 w-3 text-accent" />
                    <span>Promo Code (Try ATELIER20)</span>
                  </label>
                  <input
                    value={promoCode}
                    onChange={(e) => setPromoCode(e.target.value)}
                    className="mt-1 w-full border border-border bg-background px-3 py-2.5 font-mono text-xs uppercase focus:border-accent focus:outline-none"
                  />
                </div>
                <div>
                  <label className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    <Lock className="h-3 w-3 text-accent" />
                    <span>Demo Card Last 4 Digits</span>
                  </label>
                  <input
                    maxLength={4}
                    pattern="\d{4}"
                    value={cardLast4}
                    onChange={(e) => setCardLast4(e.target.value.replace(/\D/g, "").slice(0, 4))}
                    className="mt-1 w-full border border-border bg-background px-3 py-2.5 font-mono text-xs focus:border-accent focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-lg border border-primary bg-primary py-4 font-mono text-xs font-medium uppercase tracking-[0.18em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent hover:text-accent-foreground disabled:opacity-50"
              >
                {submitting ? "Confirming Atelier Order..." : `Complete Simulated Order · $${totalUsd.toFixed(2)}`}
              </button>
            </form>

            {/* Right Summary */}
            <div className="lg:col-span-5 border border-border bg-surface/50 p-6 space-y-5 h-fit">
              <h2 className="font-serif text-2xl">Order Summary</h2>
              <div className="space-y-4 border-b border-border pb-4">
                {cart.items.map((item) => (
                  <div key={item.id} className="flex gap-3">
                    <img
                      src={item.tryon_result_url || item.image_url || "/images/garment-blazer.png"}
                      alt={item.product_name}
                      className="h-16 w-12 object-cover border border-border"
                    />
                    <div className="flex-1 text-xs">
                      <p className="font-serif text-base">{item.product_name}</p>
                      <p className="font-mono text-[10px] text-muted-foreground">
                        {item.size} · {item.color_name} × {item.quantity}
                      </p>
                      {item.tryon_job_id && (
                        <span className="inline-flex items-center gap-1 font-mono text-[9px] text-accent">
                          <Sparkles className="h-2.5 w-2.5" /> Fitted via Leffa
                        </span>
                      )}
                    </div>
                    <span className="font-mono text-xs">${item.line_total_usd.toFixed(2)}</span>
                  </div>
                ))}
              </div>

              <div className="space-y-2 text-xs font-mono">
                <div className="flex justify-between text-muted-foreground">
                  <span>Subtotal</span>
                  <span>${cart.subtotal_usd.toFixed(2)}</span>
                </div>
                {discountUsd > 0 && (
                  <div className="flex justify-between text-accent">
                    <span>Promo ({normalizedPromo})</span>
                    <span>-${discountUsd.toFixed(2)}</span>
                  </div>
                )}
                <div className="flex justify-between text-muted-foreground">
                  <span>Estimated Tax (8.5%)</span>
                  <span>${taxUsd.toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-muted-foreground">
                  <span>White-Glove Courier</span>
                  <span>{shippingUsd === 0 ? "COMPLIMENTARY" : `$${shippingUsd.toFixed(2)}`}</span>
                </div>
                <div className="flex justify-between border-t border-border pt-3 text-base font-semibold text-foreground">
                  <span>Total</span>
                  <span className="text-accent">${totalUsd.toFixed(2)}</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}
