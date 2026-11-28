import Link from "next/link";
import { ArrowUpRight, Check } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

export const metadata = {
  title: "Method & Fidelity — VestiAI",
};

export default function HowItWorksPage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto max-w-3xl flex-1 px-5 py-16 sm:px-8">
        <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
          Technical Overview
        </p>
        <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight sm:text-5xl">
          How VestiAI Works
        </h1>

        <div className="mt-12 space-y-12">
          <section className="border-t border-border pt-8">
            <h2 className="font-serif text-2xl font-normal">
              ComfyUI_CatVTON_Wrapper Neural Synthesis
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
              VestiAI runs exclusively on{" "}
              <strong>chflame163/ComfyUI_CatVTON_Wrapper</strong> (<strong>zhengchong/CatVTON</strong> mix-48k-1024 attention weights on Stable Diffusion Inpainting +{" "}
              <code>sd-vae-ft-mse</code>), executing on connected Kaggle / Colab T4 GPUs or a bridged ComfyUI server with aspect-ratio-safe padding and automatic category garment masking.
            </p>
          </section>

          <section className="border-t border-border pt-8">
            <h2 className="font-serif text-2xl font-normal">
              What the Pipeline Preserves
            </h2>
            <ul className="mt-5 space-y-3.5 text-sm text-muted-foreground">
              {[
                "Facial features, skin tone, hairstyle, and natural expression remain anchored to your portrait.",
                "Garment colour, collar shape, hemline, and fabric texture follow the selected reference.",
                "Ambient room lighting, camera perspective, and background geometry stay consistent.",
              ].map((item) => (
                <li key={item} className="flex items-start gap-3">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-accent" strokeWidth={1.75} />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </section>

          <section className="border-t border-border pt-8">
            <h2 className="font-serif text-2xl font-normal">
              Known Product Boundaries
            </h2>
            <div className="mt-4 border border-border bg-surface/50 p-6 text-xs leading-relaxed text-muted-foreground space-y-2.5">
              <p>
                • Outputs are <strong>AI-generated visual previews</strong>, not physical tailoring simulations.
              </p>
              <p>
                • Micro-details such as intricate embroidery, small brand insignia, or weave density may be approximated.
              </p>
              <p>
                • VestiAI does not compute body measurements or guarantee garment sizing.
              </p>
              <p>
                • For highest fidelity, upload a clear, well-lit, front-facing photograph with unobstructed posture.
              </p>
            </div>
          </section>
        </div>

        <div className="mt-14">
          <Link
            href="/studio"
            className="inline-flex items-center gap-2 border border-primary bg-primary px-8 py-4 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent"
          >
            <span>Open Fitting Studio</span>
            <ArrowUpRight className="h-4 w-4" strokeWidth={1.5} />
          </Link>
        </div>
      </main>

      <Footer />
    </div>
  );
}
