import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-border bg-surface/50">
      <div className="mx-auto max-w-7xl px-5 py-14 sm:px-8">
        <div className="grid gap-10 md:grid-cols-12">
          <div className="md:col-span-5">
            <span className="font-serif text-2xl font-semibold tracking-tight">
              Vesti<span className="text-accent">AI</span>
            </span>
            <p className="mt-3 max-w-sm text-xs leading-relaxed text-muted-foreground">
              Luxury AI fashion commerce powered by <strong className="text-foreground">franciszzj/Leffa</strong>{" "}
              flow-field attention, Three.js interactive 3D stages, and hybrid Image-to-Live-Video runway transitions.
            </p>
          </div>

          <div className="md:col-span-3 space-y-2.5">
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
              Commerce &amp; Atelier
            </p>
            <div className="flex flex-col gap-2 text-xs">
              <Link href="/products" className="hover:text-accent transition-colors">
                Garment Collection
              </Link>
              <Link href="/studio" className="hover:text-accent transition-colors">
                Fitting Studio
              </Link>
              <Link href="/live" className="hover:text-accent transition-colors">
                Live Video Mirror
              </Link>
              <Link href="/wishlist" className="hover:text-accent transition-colors">
                Saved Wishlist
              </Link>
              <Link href="/orders" className="hover:text-accent transition-colors">
                Orders &amp; Tracking
              </Link>
            </div>
          </div>

          <div className="md:col-span-4 space-y-2.5">
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
              Research &amp; Governance
            </p>
            <div className="flex flex-col gap-2 text-xs">
              <Link href="/analytics" className="hover:text-accent transition-colors">
                ML Research &amp; Telemetry Lab
              </Link>
              <Link href="/how-it-works" className="hover:text-accent transition-colors">
                Method, DensePose &amp; Fidelity
              </Link>
              <Link href="/privacy" className="hover:text-accent transition-colors">
                Privacy &amp; Image Retention Policy
              </Link>
              <Link href="/terms" className="hover:text-accent transition-colors">
                Terms of Service &amp; AI Preview Notice
              </Link>
            </div>
            <p className="pt-3 text-[11px] leading-relaxed text-muted-foreground">
              Generated try-on imagery and runway motion clips are AI-rendered visual previews.
            </p>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-start justify-between gap-4 border-t border-border pt-6 text-[11px] text-muted-foreground sm:flex-row sm:items-center">
          <span className="font-mono uppercase tracking-[0.14em]">
            © 2026 VestiAI · Obsidian Atelier
          </span>
          <span className="font-mono">
            Engine: franciszzj/Leffa + Three.js + Hybrid SVD-XT I2V
          </span>
        </div>
      </div>
    </footer>
  );
}
