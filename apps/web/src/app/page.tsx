import Link from "next/link";

/* ── Navigation ──────────────────────────────────────────── */
function Navbar() {
  return (
    <header className="sticky top-0 z-50 w-full border-b border-border bg-background/80 backdrop-blur-lg">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2">
          <span className="text-2xl font-bold tracking-tight">
            Vesti<span className="text-brand">AI</span>
          </span>
        </Link>

        <nav className="hidden items-center gap-8 md:flex">
          <Link
            href="/studio"
            className="text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            Try-On Studio
          </Link>
          <Link
            href="/products"
            className="text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            Catalogue
          </Link>
          <Link
            href="/how-it-works"
            className="text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            How It Works
          </Link>
        </nav>

        <div className="flex items-center gap-3">
          <Link
            href="/login"
            className="text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            Sign In
          </Link>
          <Link
            href="/studio"
            className="rounded-full bg-brand px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-dark hover:shadow-md"
          >
            Try It Free
          </Link>
        </div>
      </div>
    </header>
  );
}

/* ── Hero Section ────────────────────────────────────────── */
function HeroSection() {
  return (
    <section className="relative overflow-hidden">
      <div className="mx-auto max-w-7xl px-4 py-24 sm:px-6 sm:py-32 lg:px-8">
        <div className="mx-auto max-w-3xl text-center">
          <h1 className="text-5xl font-bold tracking-tight sm:text-6xl lg:text-7xl">
            See yourself in{" "}
            <span className="bg-gradient-to-r from-brand to-brand-light bg-clip-text text-transparent">
              any outfit
            </span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-lg leading-relaxed text-muted-foreground sm:text-xl">
            Upload your photo. Pick a garment. VestiAI uses advanced AI to show
            you wearing it — instantly. No fitting room required.
          </p>
          <div className="mt-10 flex items-center justify-center gap-4">
            <Link
              href="/studio"
              className="rounded-full bg-brand px-8 py-3.5 text-base font-semibold text-white shadow-lg transition-all hover:bg-brand-dark hover:shadow-xl"
            >
              Try On Now →
            </Link>
            <Link
              href="/how-it-works"
              className="rounded-full border border-border px-8 py-3.5 text-base font-semibold transition-all hover:bg-muted"
            >
              How It Works
            </Link>
          </div>
        </div>
      </div>
      {/* Decorative gradient */}
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute left-1/2 top-0 h-[500px] w-[800px] -translate-x-1/2 rounded-full bg-brand/5 blur-3xl" />
      </div>
    </section>
  );
}

/* ── How It Works ────────────────────────────────────────── */
const steps = [
  {
    num: "01",
    title: "Upload Your Photo",
    desc: "Take or upload a clear photo of yourself — front-facing or slightly angled.",
    icon: "📸",
  },
  {
    num: "02",
    title: "Pick a Garment",
    desc: "Browse our catalogue or upload any garment reference image you like.",
    icon: "👕",
  },
  {
    num: "03",
    title: "AI Try-On",
    desc: "Our AI generates a realistic preview of you wearing the selected garment.",
    icon: "✨",
  },
  {
    num: "04",
    title: "Compare & Download",
    desc: "View the before/after, download your result, or try another outfit.",
    icon: "⬇️",
  },
];

function HowItWorksSection() {
  return (
    <section className="border-t border-border bg-muted/40 py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">
            How It Works
          </h2>
          <p className="mt-4 text-lg text-muted-foreground">
            Four simple steps to your virtual fitting room.
          </p>
        </div>
        <div className="mt-16 grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map((s) => (
            <div
              key={s.num}
              className="group relative rounded-2xl border border-border bg-background p-8 shadow-sm transition-all hover:shadow-md"
            >
              <span className="text-4xl">{s.icon}</span>
              <p className="mt-4 text-xs font-bold uppercase tracking-widest text-brand">
                Step {s.num}
              </p>
              <h3 className="mt-2 text-lg font-semibold">{s.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                {s.desc}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/* ── Features ────────────────────────────────────────────── */
function FeaturesSection() {
  const features = [
    {
      title: "Realistic AI Preview",
      desc: "Powered by Decart Lucy Image 2 — preserves your identity, pose, and background while changing only the clothing.",
    },
    {
      title: "Any Garment",
      desc: "T-shirts, shirts, jackets, dresses, trousers, skirts — upload or browse from our curated catalogue.",
    },
    {
      title: "Instant Results",
      desc: "Get your try-on preview in seconds. Compare side-by-side and download in full resolution.",
    },
    {
      title: "Private & Secure",
      desc: "Your photos are stored securely with encrypted access. Only you can see your images.",
    },
  ];

  return (
    <section className="py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Why VestiAI?
          </h2>
        </div>
        <div className="mt-16 grid gap-8 sm:grid-cols-2">
          {features.map((f) => (
            <div
              key={f.title}
              className="rounded-2xl border border-border p-8 transition-all hover:border-brand/30"
            >
              <h3 className="text-xl font-semibold">{f.title}</h3>
              <p className="mt-3 text-muted-foreground leading-relaxed">
                {f.desc}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/* ── CTA ─────────────────────────────────────────────────── */
function CTASection() {
  return (
    <section className="border-t border-border bg-muted/40 py-24">
      <div className="mx-auto max-w-3xl px-4 text-center sm:px-6 lg:px-8">
        <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">
          Ready to try it on?
        </h2>
        <p className="mt-4 text-lg text-muted-foreground">
          No signup required for your first try-on. See the difference AI makes.
        </p>
        <Link
          href="/studio"
          className="mt-8 inline-block rounded-full bg-brand px-10 py-4 text-lg font-semibold text-white shadow-lg transition-all hover:bg-brand-dark hover:shadow-xl"
        >
          Open Try-On Studio →
        </Link>
      </div>
    </section>
  );
}

/* ── Footer ──────────────────────────────────────────────── */
function Footer() {
  return (
    <footer className="border-t border-border py-12">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col items-center justify-between gap-6 sm:flex-row">
          <span className="text-lg font-bold tracking-tight">
            Vesti<span className="text-brand">AI</span>
          </span>
          <div className="flex gap-6 text-sm text-muted-foreground">
            <Link href="/about" className="hover:text-foreground">
              About
            </Link>
            <Link href="/privacy" className="hover:text-foreground">
              Privacy
            </Link>
            <Link href="/terms" className="hover:text-foreground">
              Terms
            </Link>
          </div>
          <p className="text-sm text-muted-foreground">
            © 2026 VestiAI. All rights reserved.
          </p>
        </div>
        <p className="mt-6 text-center text-xs text-muted-foreground">
          Results are AI-generated previews and do not guarantee exact garment
          appearance, fit, or sizing.
        </p>
      </div>
    </footer>
  );
}

/* ── Home Page ───────────────────────────────────────────── */
export default function HomePage() {
  return (
    <>
      <Navbar />
      <main className="flex-1">
        <HeroSection />
        <HowItWorksSection />
        <FeaturesSection />
        <CTASection />
      </main>
      <Footer />
    </>
  );
}
