import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-border bg-surface/50">
      <div className="mx-auto max-w-7xl px-5 py-14 sm:px-8">
        <div className="grid gap-10 md:grid-cols-12">
          <div className="md:col-span-5">
            <span className="font-serif text-2xl font-semibold tracking-tight">
              VestiAI
            </span>
            <p className="mt-3 max-w-sm text-xs leading-relaxed text-muted-foreground">
              An editorial virtual fitting room powered by Open VTON neural synthesis
              (IDM-VTON &amp; OOTDiffusion). Still-image garment visualization designed
              with respect for personal identity and privacy.
            </p>
          </div>

          <div className="md:col-span-3 space-y-2.5">
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
              Atelier
            </p>
            <div className="flex flex-col gap-2 text-xs">
              <Link href="/studio" className="hover:text-accent transition-colors">
                Fitting Studio
              </Link>
              <Link href="/products" className="hover:text-accent transition-colors">
                Garment Collection
              </Link>
              <Link href="/dashboard" className="hover:text-accent transition-colors">
                Look Archive
              </Link>
              <Link href="/how-it-works" className="hover:text-accent transition-colors">
                Method &amp; Fidelity
              </Link>
            </div>
          </div>

          <div className="md:col-span-4 space-y-2.5">
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
              Governance
            </p>
            <div className="flex flex-col gap-2 text-xs">
              <Link href="/privacy" className="hover:text-accent transition-colors">
                Privacy &amp; Image Retention Policy
              </Link>
              <Link href="/terms" className="hover:text-accent transition-colors">
                Terms of Service &amp; AI Preview Notice
              </Link>
            </div>
            <p className="pt-3 text-[11px] leading-relaxed text-muted-foreground">
              Generated imagery is an AI-rendered visual preview and does not guarantee exact garment weave, sizing, or physical fit.
            </p>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-start justify-between gap-4 border-t border-border pt-6 text-[11px] text-muted-foreground sm:flex-row sm:items-center">
          <span className="font-mono uppercase tracking-[0.14em]">
            © 2026 VestiAI
          </span>
          <span className="font-mono">
            Engine: Open VTON Studio (IDM-VTON / OOTDiffusion)
          </span>
        </div>
      </div>
    </footer>
  );
}
