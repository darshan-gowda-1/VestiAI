import Link from "next/link";

export const metadata = {
  title: "Terms of Service — VestiAI",
  description: "Terms and conditions for using VestiAI virtual try-on.",
};

export default function TermsPage() {
  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-50 w-full border-b border-border bg-background/80 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="text-2xl font-bold tracking-tight">
            Vesti<span className="text-brand">AI</span>
          </Link>
          <Link href="/studio" className="text-sm font-medium text-brand hover:underline">
            Open Studio →
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-16 sm:px-6 lg:px-8">
        <h1 className="text-4xl font-bold tracking-tight">Terms of Service</h1>
        <p className="mt-2 text-sm text-muted-foreground">Last updated: November 2026</p>

        <div className="mt-8 space-y-8 text-sm leading-relaxed text-muted-foreground">
          <section>
            <h2 className="text-lg font-semibold text-foreground">1. Service Description</h2>
            <p className="mt-2">
              VestiAI provides AI-generated virtual clothing try-on previews. By uploading an image and requesting a generation, you agree to these Terms.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-foreground">2. AI-Generated Previews — No Guarantee of Exact Fit</h2>
            <div className="mt-2 rounded-xl border border-border bg-muted/40 p-4">
              <p className="font-semibold text-foreground">Disclaimer on AI Previews:</p>
              <p className="mt-1">
                Virtual try-on results are artistic AI approximations powered by deep generative models. VestiAI does <strong>not</strong> provide body measurement services, cloth physical simulations, or guarantees that clothing will fit or look identical in real life.
              </p>
            </div>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-foreground">3. User Responsibilities &amp; Content Ownership</h2>
            <p className="mt-2">
              You must own or have lawful consent to upload any photograph containing a person&apos;s likeness. You agree not to upload explicit, non-consensual, offensive, or infringing imagery.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-foreground">4. Limitation of Liability</h2>
            <p className="mt-2">
              VestiAI is provided on an &quot;as is&quot; and &quot;as available&quot; basis without warranties of any kind.
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
