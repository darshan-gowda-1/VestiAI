"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, Package, Sparkles } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { api, OrderRecord } from "@/lib/api";

export default function OrdersPage() {
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = api.getToken();
    if (!token) {
      Promise.resolve().then(() => setLoading(false));
      return;
    }
    api.orders
      .list()
      .then((res) => setOrders(res))
      .catch(() => setOrders([]))
      .finally(() => setLoading(false));
  }, []);

  const handleCancelOrder = async (orderId: string) => {
    try {
      const updated = await api.orders.cancel(orderId);
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch {
      // ignore
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-12 sm:px-8">
        <div className="border-b border-border pb-6">
          <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-accent">
            Atelier Fulfillment
          </p>
          <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight">
            Order History
          </h1>
        </div>

        {loading ? (
          <div className="mt-10 space-y-4">
            {[1, 2].map((i) => (
              <div key={i} className="h-36 border border-border bg-surface/40 animate-pulse" />
            ))}
          </div>
        ) : orders.length === 0 ? (
          <div className="mt-12 border border-border bg-surface/30 p-16 text-center">
            <Package className="mx-auto h-9 w-9 text-muted-foreground/50" strokeWidth={1.3} />
            <p className="mt-4 font-serif text-2xl italic text-muted-foreground">
              No orders placed yet
            </p>
            <Link
              href="/products"
              className="mt-6 inline-flex items-center gap-2 border border-accent bg-accent px-6 py-3 font-mono text-[11px] uppercase tracking-[0.16em] text-accent-foreground"
            >
              <span>Shop Collection</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        ) : (
          <div className="mt-10 space-y-6">
            {orders.map((order) => (
              <div key={order.id} className="border border-border bg-card p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
                  <div className="flex items-center gap-3">
                    <CheckCircle2 className="h-4 w-4 text-accent" />
                    <span className="font-mono text-sm font-semibold">{order.order_number}</span>
                    <span className="border border-accent/40 bg-accent/10 px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-accent">
                      {order.status}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 font-mono text-xs text-muted-foreground">
                    <span>
                      {new Date(order.created_at).toLocaleDateString()} · Tax ${order.tax_usd?.toFixed(2) || "0.00"} ·{" "}
                      <strong className="text-foreground">${order.total_usd.toFixed(2)}</strong>
                    </span>
                    {order.status !== "cancelled" && (
                      <button
                        type="button"
                        onClick={() => handleCancelOrder(order.id)}
                        className="rounded-lg border border-border px-2.5 py-1 text-[10px] uppercase tracking-wider text-muted-foreground hover:border-destructive hover:text-destructive"
                      >
                        Cancel &amp; Restock
                      </button>
                    )}
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {order.items.map((item) => (
                    <div key={item.id} className="flex gap-3 border border-border/70 bg-surface/40 p-3">
                      <img
                        src={item.product_image_url || "/images/garment-blazer.png"}
                        alt={item.product_name}
                        className="h-16 w-12 object-cover border border-border"
                      />
                      <div className="text-xs">
                        <p className="font-serif text-base leading-snug">{item.product_name}</p>
                        <p className="font-mono text-[10px] text-muted-foreground">
                          Size {item.size} · {item.color_name} × {item.quantity}
                        </p>
                        {item.tryon_job_id && (
                          <span className="inline-flex items-center gap-1 font-mono text-[9px] text-accent">
                            <Sparkles className="h-2.5 w-2.5" /> Pre-fitted via Leffa
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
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
