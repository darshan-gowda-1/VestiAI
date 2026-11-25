import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

export const metadata = {
  title: "Privacy Policy — VestiAI",
  description: "How VestiAI protects your privacy and handles image data.",
};

export default function PrivacyPage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto max-w-3xl flex-1 px-5 py-16 sm:px-8">
        <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
          Governance · v1.0.0
        </p>
        <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight">
          Privacy &amp; Image Retention
        </h1>

        <div className="mt-10 space-y-8 text-sm leading-relaxed text-muted-foreground">
          <section className="border-t border-border pt-6">
            <h2 className="font-serif text-xl font-medium text-foreground">
              1. Photographic Data Handling
            </h2>
            <p className="mt-2">
              Customer portraits and garment references are treated as sensitive personal media. Uploads are stripped of EXIF and GPS location metadata before storage and isolated per user account.
            </p>
          </section>

          <section className="border-t border-border pt-6">
            <h2 className="font-serif text-xl font-medium text-foreground">
              2. AI Inference Processing
            </h2>
            <p className="mt-2">
              To synthesize virtual fittings at zero cost, VestiAI transmits your uploaded portrait and garment image solely during processing to our open-source VTON inference backends (IDM-VTON / OOTDiffusion on Hugging Face Spaces, or Gemini / Decart if configured). Explicit consent is recorded prior to submission.
            </p>
          </section>

          <section className="border-t border-border pt-6">
            <h2 className="font-serif text-xl font-medium text-foreground">
              3. Private Storage &amp; Deletion Rights
            </h2>
            <p className="mt-2">
              Images are stored in private Cloudflare R2 buckets accessed via expiring signed URLs. You may permanently remove any uploaded portrait or generated result from the Archive at any time.
            </p>
          </section>
        </div>
      </main>

      <Footer />
    </div>
  );
}
