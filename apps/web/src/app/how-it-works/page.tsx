import Link from "next/link";

export const metadata = {
  title: "How It Works — VestiAI",
};

export default function HowItWorksPage() {
  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-50 w-full border-b border-border bg-background/80 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="text-2xl font-bold tracking-tight">
            Vesti<span className="text-brand">AI</span>
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-16 sm:px-6 lg:px-8">
        <h1 className="text-4xl font-bold tracking-tight">How VestiAI Works</h1>

        <div className="mt-12 space-y-12">
          <section>
            <h2 className="text-2xl font-semibold">The Technology</h2>
            <p className="mt-4 text-muted-foreground leading-relaxed">
              VestiAI uses <strong>Decart Lucy Image 2</strong>, an advanced AI
              image editing model, to generate virtual try-on previews. The model
              takes your photograph and a reference garment image, then creates
              an edited version showing you wearing that garment.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-semibold">What to Expect</h2>
            <ul className="mt-4 space-y-3 text-muted-foreground">
              <li className="flex items-start gap-3">
                <span className="text-brand">✓</span>
                Your face, identity, pose and background are preserved
              </li>
              <li className="flex items-start gap-3">
                <span className="text-brand">✓</span>
                The garment&apos;s colour, pattern and shape are reproduced
              </li>
              <li className="flex items-start gap-3">
                <span className="text-brand">✓</span>
                Results look naturally worn with realistic folds and shadows
              </li>
            </ul>
          </section>

          <section>
            <h2 className="text-2xl font-semibold">Important Notes</h2>
            <div className="mt-4 rounded-xl border border-border bg-muted/40 p-6">
              <ul className="space-y-2 text-sm text-muted-foreground">
                <li>
                  • Results are <strong>AI-generated previews</strong>, not
                  guaranteed product replicas.
                </li>
                <li>
                  • Small details like logos, exact textures, or intricate
                  stitching may differ.
                </li>
                <li>
                  • We do not claim accurate sizing or physical fit simulation.
                </li>
                <li>
                  • For best results, use a clear, well-lit, front-facing photo.
                </li>
              </ul>
            </div>
          </section>
        </div>

        <div className="mt-16 text-center">
          <Link
            href="/studio"
            className="inline-block rounded-full bg-brand px-10 py-4 text-lg font-semibold text-white shadow-lg transition-all hover:bg-brand-dark"
          >
            Try It Now →
          </Link>
        </div>
      </main>
    </div>
  );
}
