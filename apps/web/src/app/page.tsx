import Link from "next/link";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Film,
  Layers,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { CompareSlider } from "@/components/CompareSlider";
import { AtelierHero3D } from "@/components/AtelierHero3D";
import { HomeShowcaseClient } from "@/components/HomeShowcaseClient";

const processSteps = [
  {
    index: "01",
    title: "DensePose & Parsing",
    copy: "Body surface UV coordinates (IUV) and human segmentation isolate target garment zones while preserving face, hair, and posture.",
  },
  {
    index: "02",
    title: "Leffa Flow-Field Attention",
    copy: "franciszzj/Leffa routes upper-body pieces to VITON-HD and dresses/trousers to DressCode on remote CUDA T4 GPUs.",
  },
  {
    index: "03",
    title: "Image → Live Video",
    copy: "Seamless photo-to-fit morph transitions and optional SVD-XT GPU runway clips bring static virtual fittings to life.",
  },
  {
    index: "04",
    title: "Try On Anywhere Checkout",
    copy: "Carry your saved model portrait across every product card, inspect fit telemetry (SSIM/PSNR), and check out verified sizes.",
  },
];

export default function HomePage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="flex-1">
        {/* ── Obsidian Noir & Champagne Gold 3D Hero ────────────────────── */}
        <section className="relative overflow-hidden border-b border-border">
          <AtelierHero3D />

          <div className="relative z-10 mx-auto grid max-w-7xl gap-14 px-5 py-16 sm:px-8 lg:grid-cols-12 lg:items-center lg:gap-16 lg:py-24">
            <div className="lg:col-span-7 space-y-8 animate-cinematic-reveal">
              <div className="inline-flex items-center gap-3 rounded-full border border-border bg-card/85 px-4 py-1.5 backdrop-blur-md">
                <span className="h-1.5 w-1.5 rounded-full bg-accent" />
                <span className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
                  Obsidian Atelier · Warm Ivory Collection
                </span>
              </div>

              <h1 className="font-serif text-5xl font-normal leading-[1.03] tracking-tight sm:text-6xl lg:text-7xl">
                Wear the silhouette{" "}
                <span className="italic text-accent">live</span> before checkout.
              </h1>

              <p className="max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
                VestiAI unites minimalist luxury fashion e-commerce with{" "}
                <strong className="text-foreground font-medium">Try On Anywhere</strong>,{" "}
                restrained <strong className="text-foreground font-medium">Three.js 3D stages</strong>, and{" "}
                <strong className="text-foreground font-medium">Image-to-Live-Video transitions</strong> powered by{" "}
                <span className="font-mono text-sm text-foreground">franciszzj/Leffa</span>.
              </p>

              <div className="flex flex-wrap items-center gap-3.5 pt-2">
                <Link
                  href="/products"
                  className="inline-flex items-center gap-2.5 rounded-lg border border-primary bg-primary px-7 py-3.5 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-all duration-300 hover:bg-accent hover:border-accent hover:text-accent-foreground"
                >
                  <Sparkles className="h-4 w-4" strokeWidth={1.5} />
                  <span>Explore Collection</span>
                </Link>
                <Link
                  href="/studio"
                  className="inline-flex items-center gap-2 rounded-lg border border-border bg-card/90 px-6 py-3.5 text-xs font-medium uppercase tracking-[0.16em] text-foreground backdrop-blur-md transition-all duration-300 hover:border-primary"
                >
                  <span>Fitting Studio</span>
                  <ArrowUpRight className="h-4 w-4" strokeWidth={1.5} />
                </Link>
                <Link
                  href="/live"
                  className="inline-flex items-center gap-2 rounded-lg border border-border bg-card/90 px-6 py-3.5 text-xs font-medium uppercase tracking-[0.16em] text-foreground backdrop-blur-md transition-all duration-300 hover:border-primary"
                >
                  <Film className="h-4 w-4 text-accent" strokeWidth={1.5} />
                  <span>Live Mirror</span>
                </Link>
              </div>

              <div className="grid grid-cols-2 gap-6 border-t border-border/80 pt-7 sm:grid-cols-4 max-w-2xl">
                <div>
                  <p className="font-mono text-xs text-accent">13+ PIECES</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">Full 6-category store</p>
                </div>
                <div>
                  <p className="font-mono text-xs text-foreground">3D WEBGL</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">Interactive cloth &amp; orbit</p>
                </div>
                <div>
                  <p className="font-mono text-xs text-foreground">I2V MOTION</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">SVD-XT + live morph</p>
                </div>
                <div>
                  <p className="font-mono text-xs text-foreground">SSIM / PSNR</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">Verified preservation</p>
                </div>
              </div>
            </div>

            {/* Interactive Split Hero Frame */}
            <div className="lg:col-span-5">
              <div className="mx-auto max-w-md overflow-hidden rounded-xl border border-border bg-card/90 p-3.5 backdrop-blur-md shadow-[0_24px_60px_-20px_rgba(21,21,21,0.14)]">
                <CompareSlider
                  beforeSrc="/images/model-portrait.png"
                  afterSrc="/images/model-after.png"
                  beforeLabel="ORIGINAL"
                  afterLabel="LEFFA FIT"
                />
                <div className="mt-3 flex items-center justify-between px-1 font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                  <span>Drag handle · Flow-Field Try-On</span>
                  <span className="text-foreground">Charcoal Wool Blazer</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ── Interactive 3D & Live Commerce Showcase ─────────────────────── */}
        <HomeShowcaseClient />

        {/* ── Four-Stage Architecture Pipeline ────────────────────────────── */}
        <section className="border-b border-border bg-surface/30 py-20">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
              <div className="max-w-xl">
                <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-accent">
                  End-to-End Architecture
                </p>
                <h2 className="mt-2 font-serif text-3xl font-normal tracking-tight sm:text-4xl">
                  From dense pose estimation to live runway video
                </h2>
              </div>
              <Link
                href="/analytics"
                className="inline-flex items-center gap-2 rounded-lg border border-border bg-card px-4 py-2.5 font-mono text-[11px] uppercase tracking-[0.16em] text-foreground transition-colors hover:border-primary"
              >
                <Activity className="h-3.5 w-3.5 text-accent" />
                <span>Inspect ML Telemetry Lab</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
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

        {/* ── Engineering Highlights ──────────────────────────────────────── */}
        <section className="py-20">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="grid gap-10 md:grid-cols-3">
              <div className="space-y-3 border-t border-border pt-6">
                <Layers className="h-5 w-5 text-accent" strokeWidth={1.3} />
                <h3 className="font-serif text-xl font-medium">
                  AI Explainability Inspector
                </h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Inspect intermediate DensePose UV coordinates, HumanParsing agnostic masks, and unmasked background SSIM/PSNR preservation alongside every generated result.
                </p>
              </div>

              <div className="space-y-3 border-t border-border pt-6">
                <Film className="h-5 w-5 text-accent" strokeWidth={1.3} />
                <h3 className="font-serif text-xl font-medium">
                  Hybrid Image-to-Live-Video
                </h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Generate Stable Video Diffusion (SVD-XT) runway reels on external Kaggle GPUs or run instant 60FPS WebGL morph transitions directly in browser with `.webm` export.
                </p>
              </div>

              <div className="space-y-3 border-t border-border pt-6">
                <ShieldCheck className="h-5 w-5 text-accent" strokeWidth={1.3} />
                <h3 className="font-serif text-xl font-medium">
                  Privacy-First E-Commerce
                </h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  EXIF-stripped uploads, SSRF-hardened Cloudflare tunnel routing, isolated per-user lookbook archives, and seamless try-on-to-bag cart conversion.
                </p>
              </div>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
