import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

export const metadata = {
  title: "Terms of Service — VestiAI",
  description: "Terms and conditions for using VestiAI virtual try-on.",
};

export default function TermsPage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto max-w-3xl flex-1 px-5 py-16 sm:px-8">
        <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
          Terms · v1.0.0
        </p>
        <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight">
          Terms of Service
        </h1>

        <div className="mt-10 space-y-8 text-sm leading-relaxed text-muted-foreground">
          <section className="border-t border-border pt-6">
            <h2 className="font-serif text-xl font-medium text-foreground">
              1. Service Scope
            </h2>
            <p className="mt-2">
              VestiAI provides AI-rendered still-image virtual try-on previews. By uploading media and submitting a fitting request, you agree to these terms.
            </p>
          </section>

          <section className="border-t border-border pt-6">
            <h2 className="font-serif text-xl font-medium text-foreground">
              2. AI-Generated Preview Disclaimer
            </h2>
            <p className="mt-2">
              Virtual fittings are generative visual previews produced by open virtual try-on diffusion models (IDM-VTON / OOTDiffusion) or configured multimodal providers. VestiAI does not measure body dimensions, simulate fabric physics, or guarantee exact garment fit or colour match in physical reality.
            </p>
          </section>

          <section className="border-t border-border pt-6">
            <h2 className="font-serif text-xl font-medium text-foreground">
              3. Content Ownership &amp; Consent
            </h2>
            <p className="mt-2">
              You must hold lawful rights and consent for any portrait uploaded to VestiAI. Uploading non-consensual or unlawful imagery is strictly prohibited.
            </p>
          </section>
        </div>
      </main>

      <Footer />
    </div>
  );
}
