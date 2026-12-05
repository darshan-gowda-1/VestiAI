"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Check,
  Cpu,
  Film,
  ShoppingBag,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import { api, SystemStatus, TryOnJobItem } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";
import { CompareSlider } from "@/components/CompareSlider";
import { ImageToVideoPlayer } from "@/components/ImageToVideoPlayer";

export function TryOnAnywhereModal() {
  const {
    tryOnProduct,
    closeTryOnAnywhere,
    savedModel,
    setSavedModel,
    addToCart,
  } = useStore();

  const [selectedSize, setSelectedSize] = useState("M");
  const [selectedColor, setSelectedColor] = useState("Atelier Default");
  const [uploading, setUploading] = useState(false);
  const [running, setRunning] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [gpuHealth, setGpuHealth] = useState<SystemStatus | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [completedJob, setCompletedJob] = useState<TryOnJobItem | null>(null);
  const [viewMode, setViewMode] = useState<"slider" | "video">("slider");

  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!tryOnProduct) return;
    api.system.status().then(setGpuHealth).catch(() => null);
    Promise.resolve().then(() => {
      setSelectedSize(tryOnProduct.sizes?.[1] || tryOnProduct.sizes?.[0] || "M");
      setSelectedColor(tryOnProduct.colors?.[0]?.name || "Atelier Default");
      setActiveJobId(null);
      setCompletedJob(null);
      setError(null);
      setStatusMsg("");
      setViewMode("slider");
    });
  }, [tryOnProduct]);

  if (!tryOnProduct) return null;

  const productImgUrl = tryOnProduct.images?.[0]?.url || "/images/garment-blazer.png";

  const handleUploadPerson = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      await api.ensureSession();
      await api.users.recordConsent("1.0.0");
      const uploaded = await api.uploads.uploadPerson(file);
      setSavedModel({ imageId: uploaded.id, previewUrl: uploaded.url });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not upload portrait photo.");
    } finally {
      setUploading(false);
    }
  };

  const handleRunQuickTryOn = async () => {
    if (!savedModel) {
      setError("Upload your portrait photo once to enable instant Try On Anywhere.");
      return;
    }
    setError(null);
    setRunning(true);
    setStatusMsg("Queuing franciszzj/Leffa fitting...");
    try {
      await api.ensureSession();
      await api.users.recordConsent("1.0.0");
      const cat =
        (tryOnProduct.category_slug as "tshirt" | "shirt" | "jacket" | "dress" | "trousers" | "skirt") ||
        "jacket";

      const job = await api.tryons.create({
        person_image_id: savedModel.imageId,
        product_id: tryOnProduct.id,
        category: cat,
        resolution: "720p",
        leffa_model_type: "auto",
        steps: 30,
        scale: 2.5,
        seed: 42,
      });
      setActiveJobId(job.id);

      const finished = await api.tryons.poll(job.id, (u) => {
        if (u.status === "processing") setStatusMsg("Running DensePose + Leffa Flow-Field Attention...");
      });
      if (finished.status !== "completed" || !finished.result?.result_url) {
        throw new Error(finished.error_message || "Try-on synthesis failed.");
      }
      setCompletedJob(finished);
      setActiveJobId(null);
      setStatusMsg("");
    } catch (err: unknown) {
      setActiveJobId(null);
      setError(err instanceof Error ? err.message : "Could not run Try On Anywhere.");
    } finally {
      setRunning(false);
    }
  };

  const handleCancelActiveJob = async () => {
    if (!activeJobId) return;
    try {
      await api.tryons.cancel(activeJobId);
    } catch {
      // ignore
    }
    setActiveJobId(null);
    setRunning(false);
    setStatusMsg("");
  };

  const handleAddFittedToCart = async () => {
    await addToCart({
      productId: tryOnProduct.id,
      size: selectedSize,
      colorName: selectedColor,
      quantity: 1,
      tryonJobId: completedJob?.id,
    });
    closeTryOnAnywhere();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6">
      <div
        className="fixed inset-0 bg-black/75 backdrop-blur-sm"
        onClick={closeTryOnAnywhere}
      />

      <div className="relative z-10 flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-xl border border-border bg-background text-foreground shadow-2xl">
        {/* Top Bar */}
        <div className="flex items-center justify-between border-b border-border bg-surface/80 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Sparkles className="h-4 w-4 text-accent" strokeWidth={1.5} />
            <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-accent">
              Try On Anywhere · Instant Garment Fitting
            </span>
          </div>
          <button
            type="button"
            onClick={closeTryOnAnywhere}
            className="p-1 text-muted-foreground hover:text-foreground"
            aria-label="Close Try On Anywhere"
          >
            <X className="h-5 w-5" strokeWidth={1.5} />
          </button>
        </div>

        <div className="grid flex-1 overflow-y-auto md:grid-cols-12">
          {/* Left: Garment + Saved Model Setup */}
          <div className="border-b border-border p-6 md:col-span-5 md:border-b-0 md:border-r space-y-5">
            <div className="flex gap-4">
              <div className="h-24 w-20 shrink-0 overflow-hidden border border-border bg-surface">
                <img
                  src={productImgUrl}
                  alt={tryOnProduct.name}
                  className="h-full w-full object-cover"
                />
              </div>
              <div>
                <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                  {tryOnProduct.category_name || "Atelier Piece"}
                </p>
                <h3 className="mt-1 font-serif text-xl font-medium">{tryOnProduct.name}</h3>
                {tryOnProduct.price !== undefined && (
                  <p className="mt-1 font-mono text-sm text-accent">${tryOnProduct.price.toFixed(0)}</p>
                )}
              </div>
            </div>

            {/* Size & Color Quick Pick */}
            <div className="space-y-3 border-t border-border pt-4">
              <div>
                <label className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                  Select Size
                </label>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {(tryOnProduct.sizes || ["XS", "S", "M", "L", "XL"]).map((sz) => (
                    <button
                      key={sz}
                      type="button"
                      onClick={() => setSelectedSize(sz)}
                      className={`rounded-lg border px-3 py-1 font-mono text-xs transition-colors ${
                        selectedSize === sz
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border text-muted-foreground hover:border-foreground"
                      }`}
                    >
                      {sz}
                    </button>
                  ))}
                </div>
              </div>

              {tryOnProduct.colors && tryOnProduct.colors.length > 0 && (
                <div>
                  <label className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                    Colorway: <span className="text-foreground">{selectedColor}</span>
                  </label>
                  <div className="mt-1.5 flex gap-2">
                    {tryOnProduct.colors.map((c) => (
                      <button
                        key={c.name}
                        type="button"
                        onClick={() => setSelectedColor(c.name)}
                        title={c.name}
                        className={`h-6 w-6 rounded-full border-2 ${
                          selectedColor === c.name ? "border-accent scale-110" : "border-border"
                        }`}
                        style={{ backgroundColor: c.hex }}
                      />
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Saved Portrait */}
            <div className="space-y-2 border-t border-border pt-4">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                  Your Fitting Model
                </span>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="font-mono text-[10px] uppercase tracking-[0.14em] text-accent underline"
                >
                  {savedModel ? "Change Photo" : "Upload Photo"}
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  onChange={handleUploadPerson}
                  className="hidden"
                />
              </div>

              {savedModel ? (
                <div className="relative aspect-[3/4] max-h-48 overflow-hidden border border-border bg-surface">
                  <img
                    src={savedModel.previewUrl}
                    alt="Saved fitting model"
                    className="h-full w-full object-cover"
                  />
                  <span className="absolute bottom-2 left-2 flex items-center gap-1 bg-background/85 px-2 py-0.5 font-mono text-[9px] uppercase tracking-wider text-accent">
                    <Check className="h-2.5 w-2.5" />
                    <span>Saved Across Store</span>
                  </span>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={uploading}
                  className="flex h-36 w-full flex-col items-center justify-center border border-dashed border-border bg-surface/50 text-center transition-colors hover:border-accent"
                >
                  <Upload className="h-5 w-5 text-accent" strokeWidth={1.5} />
                  <span className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em]">
                    {uploading ? "Uploading..." : "Upload Portrait Once"}
                  </span>
                  <span className="mt-1 text-[11px] text-muted-foreground">
                    Reused on every garment in VestiAI
                  </span>
                </button>
              )}
            </div>

            {/* Pre-Flight GPU Status */}
            {gpuHealth && (
              <div className="flex items-center justify-between rounded-lg border border-border bg-surface/60 px-3 py-2 text-[11px]">
                <span className="inline-flex items-center gap-1.5 font-mono uppercase tracking-wider text-muted-foreground">
                  <Cpu className="h-3.5 w-3.5 text-accent" />
                  <span>
                    {gpuHealth.remote_gpu_configured
                      ? `GPU Ready (${gpuHealth.remote_gpu_name || "CUDA"})`
                      : gpuHealth.provider === "mock"
                      ? "Test Mock Provider"
                      : "GPU Offline"}
                  </span>
                </span>
                {!gpuHealth.remote_gpu_configured && gpuHealth.provider !== "mock" && (
                  <Link href="/studio" onClick={closeTryOnAnywhere} className="font-mono text-[10px] underline text-accent">
                    Connect
                  </Link>
                )}
              </div>
            )}

            {error && (
              <div className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div className="space-y-2.5 pt-1">
              {running && activeJobId ? (
                <button
                  type="button"
                  onClick={handleCancelActiveJob}
                  className="flex w-full items-center justify-center gap-2 rounded-lg border border-destructive bg-destructive/10 py-3 font-mono text-xs uppercase tracking-[0.16em] text-destructive"
                >
                  <X className="h-3.5 w-3.5" />
                  <span>Cancel Running Job</span>
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleRunQuickTryOn}
                  disabled={running || uploading}
                  className="flex w-full items-center justify-center gap-2 rounded-lg border border-accent bg-accent py-3 font-mono text-xs font-medium uppercase tracking-[0.16em] text-accent-foreground transition-opacity hover:opacity-90 disabled:opacity-50"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>{running ? "Synthesizing Look..." : "Try On With Leffa"}</span>
                </button>
              )}

              <button
                type="button"
                onClick={handleAddFittedToCart}
                className="flex w-full items-center justify-center gap-2 rounded-lg border border-primary bg-primary py-3 font-mono text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-transparent hover:text-foreground"
              >
                <ShoppingBag className="h-3.5 w-3.5" />
                <span>Add Size {selectedSize} to Bag</span>
              </button>

              <Link
                href={`/studio?productId=${tryOnProduct.id}`}
                onClick={closeTryOnAnywhere}
                className="block text-center font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground hover:text-accent"
              >
                Open Full Pro Studio &amp; Custom Mask →
              </Link>
            </div>
          </div>

          {/* Right: Interactive Result & Live Video Transition */}
          <div className="p-6 md:col-span-7 flex flex-col justify-between bg-surface/30">
            {completedJob?.result?.result_url && (completedJob.person_url || savedModel?.previewUrl) ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="inline-flex border border-border bg-card">
                    <button
                      type="button"
                      onClick={() => setViewMode("slider")}
                      className={`px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.14em] ${
                        viewMode === "slider"
                          ? "bg-accent text-accent-foreground"
                          : "text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      Compare Still
                    </button>
                    <button
                      type="button"
                      onClick={() => setViewMode("video")}
                      className={`inline-flex items-center gap-1.5 px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.14em] ${
                        viewMode === "video"
                          ? "bg-accent text-accent-foreground"
                          : "text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      <Film className="h-3 w-3" />
                      <span>Image → Live Video</span>
                    </button>
                  </div>

                  {typeof completedJob.result.background_ssim === "number" && (
                    <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-accent">
                      SSIM {completedJob.result.background_ssim.toFixed(3)} · PSNR{" "}
                      {completedJob.result.background_psnr?.toFixed(1)} dB
                    </span>
                  )}
                </div>

                {viewMode === "slider" ? (
                  <div className="mx-auto max-w-sm space-y-2">
                    <CompareSlider
                      beforeSrc={completedJob.person_url || savedModel?.previewUrl || productImgUrl}
                      afterSrc={completedJob.result.result_url}
                      beforeLabel="ORIGINAL PORTRAIT"
                      afterLabel="AI GENERATED (LEFFA)"
                    />
                    <p className="text-center font-mono text-[9px] uppercase tracking-wider text-muted-foreground">
                      AI-generated fitting preview · EXIF stripped · Deletable in Look Archive
                    </p>
                  </div>
                ) : (
                  <ImageToVideoPlayer
                    jobId={completedJob.id}
                    personUrl={completedJob.person_url || savedModel?.previewUrl || productImgUrl}
                    resultUrl={completedJob.result.result_url}
                    maskUrl={completedJob.result.mask_url}
                    initialVideoUrl={completedJob.result.video_url}
                  />
                )}
              </div>
            ) : (
              <div className="flex h-full min-h-[360px] flex-col items-center justify-center border border-dashed border-border p-8 text-center">
                {running ? (
                  <>
                    <div className="h-12 w-12 animate-spin rounded-full border-2 border-border border-t-accent" />
                    <p className="mt-4 font-mono text-xs uppercase tracking-[0.18em] text-accent">
                      {statusMsg}
                    </p>
                  </>
                ) : (
                  <>
                    <div className="h-44 w-36 overflow-hidden border border-border bg-surface mb-4">
                      <img
                        src={productImgUrl}
                        alt={tryOnProduct.name}
                        className="h-full w-full object-cover opacity-80"
                      />
                    </div>
                    <p className="font-serif text-2xl">Ready for Instant Fitting</p>
                    <p className="mt-2 max-w-sm text-xs text-muted-foreground">
                      Click <strong className="text-foreground">Try On With Leffa</strong> to generate your fitted look, then launch the{" "}
                      <strong className="text-accent">Image → Live Video Transition</strong> right here.
                    </p>
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
