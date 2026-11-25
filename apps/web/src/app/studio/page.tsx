import { Suspense } from "react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import TryOnStudio from "@/components/TryOnStudio";

export const metadata = {
  title: "Fitting Studio — VestiAI",
  description: "Upload your portrait and preview garments for free with Open VTON synthesis.",
};

export default function StudioPage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-10 sm:px-8">
        <div className="mb-8 border-b border-border pb-6">
          <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
            Interactive Workbench
          </p>
          <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight">
            Virtual Fitting Studio
          </h1>
        </div>

        <Suspense
          fallback={
            <div className="border border-border bg-surface/40 p-12 text-center font-mono text-xs uppercase tracking-[0.16em] text-muted-foreground">
              Initializing Studio...
            </div>
          }
        >
          <TryOnStudio />
        </Suspense>
      </main>

      <Footer />
    </div>
  );
}
