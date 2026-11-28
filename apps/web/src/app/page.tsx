import Link from "next/link";
import { ArrowRight, ArrowUpRight, ShieldCheck, Layers, SlidersHorizontal } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { CompareSlider } from "@/components/CompareSlider";

const editorialGarments = [
  {
    name: "Atelier Charcoal Wool Blazer",
    category: "Outerwear",
    price: "$340",
    image: "/images/garment-blazer.png",
  },
  {
    name: "Brushed Oxford Poplin Shirt",
    category: "Shirting",
    price: "$145",
    image: "/images/garment-shirt.png",
  },
  {
    name: "Double-Breasted Gabardine Trench",
    category: "Outerwear",
    price: "$490",
    image: "/images/garment-trench.png",
  },
  {
    name: "Bias-Cut Matte Silk Midi Dress",
    category: "Dresses",
    price: "$295",
    image: "/images/garment-dress.png",
  },
];

const processSteps = [
  {
    index: "01",
    title: "Submit Portrait",
    copy: "Upload a natural, front-facing photograph. EXIF metadata is stripped and orientation normalized automatically.",
  },
  {
    index: "02",
    title: "Select Garment",
    copy: "Choose a piece from the curated collection or supply any clean flat-lay reference photograph.",
  },
  {
    index: "03",
    title: "CatVTON Synthesis",
    copy: "Powered exclusively by ComfyUI_CatVTON_Wrapper (SD 1.5 Inpainting + SkipAttnProcessor + aspect-safe padding) with automatic garment masking.",
  },
  {
    index: "04",
    title: "Inspect & Archive",
    copy: "Scrub the interactive split frame to compare original versus fitted silhouette, then download or archive.",
  },
];

export default function HomePage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="flex-1">
        {/* ── Asymmetric Editorial Hero ─────────────────────────────── */}
        <section className="border-b border-border">
          <div className="mx-auto grid max-w-7xl gap-12 px-5 py-14 sm:px-8 lg:grid-cols-12 lg:items-center lg:gap-16 lg:py-20">
            <div className="lg:col-span-7 space-y-8">
              <div className="inline-flex items-center gap-3 border-b border-border pb-2">
                <span className="h-1.5 w-1.5 rounded-full bg-accent" />
                <span className="font-mono text-[11px] uppercase tracking-[0.22em] text-muted-foreground">
                  Digital Fitting Room · Issue 01
                </span>
              </div>

              <h1 className="font-serif text-5xl font-normal leading-[1.04] tracking-tight sm:text-6xl lg:text-7xl">
                See the silhouette <br />
                <span className="italic text-accent">before</span> it arrives.
              </h1>

              <p className="max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
                VestiAI pairs luxury editorial curation with{" "}
                <strong>ComfyUI_CatVTON_Wrapper</strong> still-image synthesis on external CUDA GPUs. Preview how cut, colour, and proportion sit on your own portrait—quietly, privately, without guesswork.
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <Link
                  href="/studio"
                  className="inline-flex items-center gap-2.5 border border-primary bg-primary px-7 py-3.5 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent hover:text-accent-foreground"
                >
                  <span>Open Fitting Studio</span>
                  <ArrowUpRight className="h-4 w-4" strokeWidth={1.5} />
                </Link>
                <Link
                  href="/live"
                  className="inline-flex items-center gap-2 border border-border bg-card px-7 py-3.5 text-xs font-medium uppercase tracking-[0.16em] text-foreground transition-colors hover:border-foreground"
                >
                  <span>Live Camera Mirror</span>
                  <ArrowUpRight className="h-4 w-4" strokeWidth={1.5} />
                </Link>
                <Link
                  href="/products"
                  className="inline-flex items-center gap-2 border border-transparent px-4 py-3.5 text-xs font-medium uppercase tracking-[0.16em] text-muted-foreground transition-colors hover:text-foreground"
                >
                  <span>Collection</span>
                  <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
                </Link>
              </div>

              <div className="grid grid-cols-3 gap-6 border-t border-border pt-8 max-w-lg">
                <div>
                  <p className="font-mono text-xs text-foreground">720P HD</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">Output fidelity</p>
                </div>
                <div>
                  <p className="font-mono text-xs text-foreground">0% 3D MESH</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">Direct pixel synthesis</p>
                </div>
                <div>
                  <p className="font-mono text-xs text-foreground">PRIVATE R2</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">Signed-URL storage</p>
                </div>
              </div>
            </div>

            {/* Interactive Comparison Frame */}
            <div className="lg:col-span-5">
              <div className="mx-auto max-w-md">
                <CompareSlider
                  beforeSrc="/images/model-portrait.png"
                  afterSrc="/images/model-after.png"
                  beforeLabel="ORIGINAL"
                  afterLabel="TAILORED BLAZER"
                />
                <div className="mt-3 flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                  <span>Drag handle to compare</span>
                  <span>Atelier Charcoal Wool Blazer</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ── Curated Garment Strip ─────────────────────────────────── */}
        <section className="border-b border-border bg-surface/40 py-20">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="flex flex-col items-start justify-between gap-4 border-b border-border pb-6 sm:flex-row sm:items-end">
              <div>
                <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
                  Curated Wardrobe
                </p>
                <h2 className="mt-2 font-serif text-3xl font-normal tracking-tight sm:text-4xl">
                  Ready for immediate fitting
                </h2>
              </div>
              <Link
                href="/products"
                className="inline-flex items-center gap-1.5 text-xs uppercase tracking-[0.16em] text-foreground hover:text-accent transition-colors"
              >
                <span>View all garments</span>
                <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.5} />
              </Link>
            </div>

            <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {editorialGarments.map((item) => (
                <Link
                  key={item.name}
                  href="/products"
                  className="group block border border-border bg-card transition-colors hover:border-foreground/40"
                >
                  <div className="aspect-[3/4] overflow-hidden bg-surface">
                    <img
                      src={item.image}
                      alt={item.name}
                      className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
                    />
                  </div>
                  <div className="p-4">
                    <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                      <span>{item.category}</span>
                      <span>{item.price}</span>
                    </div>
                    <h3 className="mt-1.5 font-serif text-lg font-medium text-foreground group-hover:text-accent transition-colors">
                      {item.name}
                    </h3>
                  </div>
                </Link>
              ))}
            </div>
          </div>
        </section>

        {/* ── Four-Stage Fitting Method ─────────────────────────────── */}
        <section className="border-b border-border py-20">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="max-w-xl">
              <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
                The Pipeline
              </p>
              <h2 className="mt-2 font-serif text-3xl font-normal tracking-tight sm:text-4xl">
                Measured, deliberate image synthesis
              </h2>
            </div>

            <div className="mt-12 grid gap-px bg-border sm:grid-cols-2 lg:grid-cols-4 border border-border">
              {processSteps.map((step) => (
                <div key={step.index} className="bg-background p-8 flex flex-col justify-between">
                  <div>
                    <span className="font-mono text-xs tracking-[0.2em] text-accent">
                      {step.index}
                    </span>
                    <h3 className="mt-5 font-serif text-2xl font-normal text-foreground">
                      {step.title}
                    </h3>
                    <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
                      {step.copy}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ── Editorial Principles ──────────────────────────────────── */}
        <section className="py-20">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="grid gap-10 md:grid-cols-3">
              <div className="space-y-3 border-t border-border pt-6">
                <Layers className="h-5 w-5 text-accent" strokeWidth={1.3} />
                <h3 className="font-serif text-xl font-medium">
                  Identity &amp; Light Preservation
                </h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Category-aware garment masking and server-built prompts instruct our VTON models to replace only the target piece while keeping facial geometry, posture, skin tone, and ambient light untouched.
                </p>
              </div>

              <div className="space-y-3 border-t border-border pt-6">
                <SlidersHorizontal className="h-5 w-5 text-accent" strokeWidth={1.3} />
                <h3 className="font-serif text-xl font-medium">
                  Honest Preview Boundaries
                </h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  We present every output transparently as an AI-rendered preview—never making unverified claims around exact tailoring measurements or physical cloth simulation.
                </p>
              </div>

              <div className="space-y-3 border-t border-border pt-6">
                <ShieldCheck className="h-5 w-5 text-accent" strokeWidth={1.3} />
                <h3 className="font-serif text-xl font-medium">
                  Private Vault Architecture
                </h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Uploads are validated by file signature, stripped of EXIF GPS tags, isolated per account, and removable from both database and cloud storage at any time.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* ── Closing CTA ───────────────────────────────────────────── */}
        <section className="border-t border-border bg-surface py-20">
          <div className="mx-auto max-w-3xl px-5 text-center sm:px-8">
            <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
              Begin Fitting
            </p>
            <h2 className="mt-3 font-serif text-4xl font-normal tracking-tight sm:text-5xl">
              Step into the studio
            </h2>
            <p className="mx-auto mt-4 max-w-lg text-sm leading-relaxed text-muted-foreground">
              Upload a portrait, choose a silhouette from the collection or your own reference, and review the fitting in seconds.
            </p>
            <div className="mt-8">
              <Link
                href="/studio"
                className="inline-flex items-center gap-2 border border-primary bg-primary px-8 py-4 text-xs font-medium uppercase tracking-[0.18em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent hover:text-accent-foreground"
              >
                <span>Launch Try-On Studio</span>
                <ArrowUpRight className="h-4 w-4" strokeWidth={1.5} />
              </Link>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
