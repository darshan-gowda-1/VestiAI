import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import LiveMirror from "@/components/LiveMirror";

export const metadata = {
  title: "Live Mirror — VestiAI",
  description: "Real-time virtual garment try-on powered by Decart Lucy 2.6.",
};

export default function LivePage() {
  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-10 sm:px-8">
        <div className="mb-8 border-b border-border pb-6">
          <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
            Real-Time WebRTC Stream · @decartai/sdk
          </p>
          <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight">
            Live Fitting Mirror
          </h1>
        </div>

        <LiveMirror />
      </main>

      <Footer />
    </div>
  );
}
