import Link from "next/link";

export const metadata = {
  title: "Catalogue — VestiAI",
  description: "Browse our collection of garments available for virtual try-on.",
};

const sampleProducts = [
  { id: "1", name: "Classic White T-Shirt", category: "T-Shirt", price: 29.99 },
  { id: "2", name: "Oxford Blue Shirt", category: "Shirt", price: 59.99 },
  { id: "3", name: "Leather Biker Jacket", category: "Jacket", price: 189.99 },
  { id: "4", name: "Summer Floral Dress", category: "Dress", price: 79.99 },
  { id: "5", name: "Slim Fit Chinos", category: "Trousers", price: 49.99 },
  { id: "6", name: "Pleated Midi Skirt", category: "Skirt", price: 54.99 },
  { id: "7", name: "Oversized Hoodie", category: "T-Shirt", price: 44.99 },
  { id: "8", name: "Denim Jacket", category: "Jacket", price: 99.99 },
];

export default function ProductsPage() {
  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-50 w-full border-b border-border bg-background/80 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="text-2xl font-bold tracking-tight">
            Vesti<span className="text-brand">AI</span>
          </Link>
          <nav className="flex items-center gap-6">
            <Link href="/studio" className="text-sm font-medium text-muted-foreground hover:text-foreground">
              Studio
            </Link>
            <Link href="/login" className="text-sm font-medium text-muted-foreground hover:text-foreground">
              Sign In
            </Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold tracking-tight">Garment Catalogue</h1>
        <p className="mt-2 text-muted-foreground">
          Browse our collection. Click any garment to try it on.
        </p>

        {/* Category Filters */}
        <div className="mt-6 flex flex-wrap gap-2">
          {["All", "T-Shirt", "Shirt", "Jacket", "Dress", "Trousers", "Skirt"].map((cat) => (
            <button
              key={cat}
              className="rounded-full border border-border px-4 py-1.5 text-sm font-medium transition-all hover:border-brand/40 hover:bg-muted"
            >
              {cat}
            </button>
          ))}
        </div>

        {/* Product Grid */}
        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {sampleProducts.map((p) => (
            <div
              key={p.id}
              className="group overflow-hidden rounded-2xl border border-border transition-all hover:shadow-md"
            >
              <div className="aspect-[3/4] bg-muted/50 flex items-center justify-center">
                <span className="text-6xl opacity-30">👕</span>
              </div>
              <div className="p-4">
                <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  {p.category}
                </p>
                <h3 className="mt-1 font-semibold">{p.name}</h3>
                <div className="mt-2 flex items-center justify-between">
                  <span className="font-bold">${p.price}</span>
                  <Link
                    href="/studio"
                    className="rounded-full bg-brand px-4 py-1.5 text-xs font-semibold text-white transition-all hover:bg-brand-dark"
                  >
                    Try On
                  </Link>
                </div>
              </div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
