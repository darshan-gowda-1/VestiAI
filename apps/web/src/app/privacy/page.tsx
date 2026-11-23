import Link from "next/link";

export const metadata = {
  title: "Privacy Policy — VestiAI",
  description: "How VestiAI protects your privacy and handles image data.",
};

export default function PrivacyPage() {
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
        <h1 className="text-4xl font-bold tracking-tight">Privacy Policy</h1>
        <p className="mt-2 text-sm text-muted-foreground">Last updated: November 2026</p>

        <div className="mt-8 space-y-8 text-sm leading-relaxed text-muted-foreground">
          <section>
            <h2 className="text-lg font-semibold text-foreground">1. Introduction</h2>
            <p className="mt-2">
              VestiAI (&quot;we&quot;, &quot;our&quot;, or &quot;us&quot;) provides an AI-powered virtual try-on platform. We are committed to being transparent about how we process, store, and protect your personal photographs and data.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-foreground">2. Photographic Data We Collect</h2>
            <p className="mt-2">
              When you use VestiAI, you may upload photographs of yourself (&quot;Person Images&quot;) and clothing reference images (&quot;Garment Images&quot;). These images are stored securely in private cloud storage and are only accessible by you when signed into your account.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-foreground">3. Third-Party AI Processing (Decart)</h2>
            <p className="mt-2">
              To provide virtual try-on editing, VestiAI transmits your uploaded person photograph and garment reference to <strong>Decart Inc.</strong> via the <strong>Lucy Image 2 API</strong>.
            </p>
            <div className="mt-3 rounded-xl border border-border bg-muted/30 p-4">
              <p className="text-xs">
                <strong>Important Notice:</strong> We require your explicit consent before your photograph is transmitted to Decart. Generated try-on results are synthesized by AI and returned to our secure storage.
              </p>
            </div>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-foreground">4. Storage &amp; Security</h2>
            <p className="mt-2">
              Images are stored in private Cloudflare R2 buckets with pre-signed, short-lived URLs. We never store raw passwords (all passwords are cryptographic hashes using bcrypt) and we enforce strict access control so no customer can view another customer&apos;s images.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-foreground">5. Your Deletion Rights</h2>
            <p className="mt-2">
              You can delete any try-on result or uploaded photo at any time from your account dashboard. Deleting an image permanently removes it from our database and cloud storage.
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
