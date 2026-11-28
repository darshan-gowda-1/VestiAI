"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronUp,
  Cpu,
  Download,
  RefreshCw,
  SlidersHorizontal,
  Upload,
  X,
  ArrowRight,
} from "lucide-react";
import { api, downloadImageFile, ProductItem, SystemStatus } from "@/lib/api";
import { CompareSlider } from "@/components/CompareSlider";

type Category = "tshirt" | "shirt" | "jacket" | "dress" | "trousers" | "skirt";
type Precision = "fp16" | "bf16" | "fp32";
type Status = "idle" | "uploading" | "queued" | "processing" | "completed" | "failed";

const CATEGORIES: { id: Category; label: string }[] = [
  { id: "tshirt", label: "T-Shirt" },
  { id: "shirt", label: "Shirt" },
  { id: "jacket", label: "Jacket" },
  { id: "dress", label: "Dress" },
  { id: "trousers", label: "Trousers" },
  { id: "skirt", label: "Skirt" },
];

export default function TryOnStudio() {
  const searchParams = useSearchParams();
  const initialProductId = searchParams.get("productId");

  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [catalogue, setCatalogue] = useState<ProductItem[]>([]);

  const [personFile, setPersonFile] = useState<File | null>(null);
  const [personPreview, setPersonPreview] = useState<string | null>(null);

  const [garmentFile, setGarmentFile] = useState<File | null>(null);
  const [garmentPreview, setGarmentPreview] = useState<string | null>(null);
  const [selectedProduct, setSelectedProduct] = useState<ProductItem | null>(null);

  // Optional custom binary mask & CatVTONWrapper tuning parameters
  const [maskFile, setMaskFile] = useState<File | null>(null);
  const [maskPreview, setMaskPreview] = useState<string | null>(null);
  const [tuningOpen, setTuningOpen] = useState(false);
  const [maskGrow, setMaskGrow] = useState<number>(25);
  const [steps, setSteps] = useState<number>(40);
  const [cfg, setCfg] = useState<number>(2.5);
  const [mixedPrecision, setMixedPrecision] = useState<Precision>("fp16");
  const [seed, setSeed] = useState<number>(42);

  const [category, setCategory] = useState<Category>("jacket");
  const [garmentNote, setGarmentNote] = useState("");
  const [resolution, setResolution] = useState<"720p" | "480p">("720p");
  const [consentAccepted, setConsentAccepted] = useState(false);

  const [status, setStatus] = useState<Status>("idle");
  const [statusMessage, setStatusMessage] = useState("");
  const [resultUrl, setResultUrl] = useState<string | null>(null);
  const [resultModelName, setResultModelName] = useState<string | null>(null);
  const [generationTimeMs, setGenerationTimeMs] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"slider" | "side" | "result">("slider");

  const [gpuDrawerOpen, setGpuDrawerOpen] = useState(false);
  const [gpuUrl, setGpuUrl] = useState("");
  const [gpuToken, setGpuToken] = useState("");
  const [gpuBusy, setGpuBusy] = useState(false);
  const [gpuMessage, setGpuMessage] = useState<string | null>(null);
  const [gpuMessageIsError, setGpuMessageIsError] = useState(false);

  const personInputRef = useRef<HTMLInputElement>(null);
  const garmentInputRef = useRef<HTMLInputElement>(null);
  const maskInputRef = useRef<HTMLInputElement>(null);

  const selectCatalogueProduct = (prod: ProductItem) => {
    if (garmentPreview?.startsWith("blob:")) URL.revokeObjectURL(garmentPreview);
    setSelectedProduct(prod);
    setGarmentFile(null);
    setGarmentPreview(prod.images[0]?.url || null);
    if (prod.category_slug && CATEGORIES.some((c) => c.id === prod.category_slug)) {
      setCategory(prod.category_slug as Category);
    }
    if (status === "failed") setStatus("idle");
    setError(null);
  };

  useEffect(() => {
    api.system.status().then(setSystemStatus).catch(() => null);
    api.products
      .list()
      .then((items) => {
        setCatalogue(items);
        if (initialProductId) {
          const match = items.find((p) => p.id === initialProductId);
          if (match) {
            setSelectedProduct(match);
            setGarmentFile(null);
            setGarmentPreview(match.images[0]?.url || null);
            if (match.category_slug && CATEGORIES.some((c) => c.id === match.category_slug)) {
              setCategory(match.category_slug as Category);
            }
          }
        }
      })
      .catch(() => null);
  }, [initialProductId]);

  useEffect(() => {
    return () => {
      if (personPreview?.startsWith("blob:")) URL.revokeObjectURL(personPreview);
    };
  }, [personPreview]);

  useEffect(() => {
    return () => {
      if (garmentPreview?.startsWith("blob:")) URL.revokeObjectURL(garmentPreview);
    };
  }, [garmentPreview]);

  useEffect(() => {
    return () => {
      if (maskPreview?.startsWith("blob:")) URL.revokeObjectURL(maskPreview);
    };
  }, [maskPreview]);

  const handlePersonSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (personPreview?.startsWith("blob:")) URL.revokeObjectURL(personPreview);
    setPersonFile(file);
    setPersonPreview(URL.createObjectURL(file));
    if (status === "failed") setStatus("idle");
    setError(null);
  };

  const handleUseSamplePortrait = async () => {
    try {
      const res = await fetch("/images/model-portrait.png");
      if (!res.ok) throw new Error("Sample portrait unavailable");
      const blob = await res.blob();
      const file = new File([blob], "sample-portrait.png", { type: "image/png" });
      if (personPreview?.startsWith("blob:")) URL.revokeObjectURL(personPreview);
      setPersonFile(file);
      setPersonPreview(URL.createObjectURL(file));
      if (status === "failed") setStatus("idle");
      setError(null);
    } catch {
      setError("Could not load sample portrait.");
    }
  };

  const handleGarmentSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (garmentPreview?.startsWith("blob:")) URL.revokeObjectURL(garmentPreview);
    setSelectedProduct(null);
    setGarmentFile(file);
    setGarmentPreview(URL.createObjectURL(file));
    if (status === "failed") setStatus("idle");
    setError(null);
  };

  const handleMaskSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (maskPreview?.startsWith("blob:")) URL.revokeObjectURL(maskPreview);
    setMaskFile(file);
    setMaskPreview(URL.createObjectURL(file));
    if (status === "failed") setStatus("idle");
    setError(null);
  };

  const handleGenerate = async () => {
    if (!personFile) {
      setError("Please upload your portrait or load the sample model photo.");
      return;
    }
    if (!garmentFile && !selectedProduct) {
      setError("Please upload a garment image or choose one from the collection.");
      return;
    }
    if (!consentAccepted) {
      setError("Please confirm photo-processing consent before generating.");
      return;
    }
    if (systemStatus && !systemStatus.remote_gpu_configured && systemStatus.provider !== "mock") {
      setGpuDrawerOpen(true);
      setError("Connect your Kaggle/Colab CatVTON GPU worker or ComfyUI bridge URL first.");
      return;
    }

    try {
      setError(null);
      setResultUrl(null);
      setStatus("uploading");
      setStatusMessage("Establishing secure session & uploading images...");

      await api.ensureSession();
      await api.users.recordConsent("1.0.0");

      const personUpload = await api.uploads.uploadPerson(personFile);

      let garmentUploadId: string | undefined;
      if (garmentFile) {
        const garmentUpload = await api.uploads.uploadGarment(garmentFile);
        garmentUploadId = garmentUpload.id;
      }

      let maskUploadId: string | undefined;
      if (maskFile) {
        const maskUpload = await api.uploads.uploadMask(maskFile);
        maskUploadId = maskUpload.id;
      }

      setStatus("queued");
      setStatusMessage("Enqueued CatVTON Wrapper fitting job...");

      const job = await api.tryons.create({
        person_image_id: personUpload.id,
        garment_image_id: garmentUploadId,
        mask_image_id: maskUploadId,
        product_id: selectedProduct?.id,
        category,
        resolution,
        mask_grow: maskGrow,
        steps,
        cfg,
        mixed_precision: mixedPrecision,
        seed,
        ...(garmentNote.trim() ? { garment_note: garmentNote.trim() } : {}),
      });

      setStatus("processing");
      setStatusMessage(
        `Running ComfyUI_CatVTON_Wrapper on ${systemStatus?.remote_gpu_name || "External GPU"} (${systemStatus?.remote_gpu_mode === "comfyui" ? "ComfyUI Bridge" : "Direct PyTorch"})...`
      );

      const finalJob = await api.tryons.poll(job.id, (update) => {
        if (update.status === "processing") {
          setStatusMessage("Synthesizing garment fit with CatVTONPipeline & sd-vae-ft-mse...");
        }
      });

      if (finalJob.status === "completed" && finalJob.result?.result_url) {
        setResultUrl(finalJob.result.result_url);
        setResultModelName(finalJob.model_name || null);
        setGenerationTimeMs(finalJob.result.generation_time_ms || null);
        setStatus("completed");
        setStatusMessage("Fitting complete.");
      } else {
        throw new Error(finalJob.error_message || "Generation did not complete.");
      }
    } catch (err: unknown) {
      setStatus("failed");
      setError(err instanceof Error ? err.message : "An unexpected error occurred during generation.");
    }
  };

  const handleReset = () => {
    setStatus("idle");
    setResultUrl(null);
    setResultModelName(null);
    setGenerationTimeMs(null);
    setError(null);
  };

  const handleConnectRemoteGpu = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanedUrl = gpuUrl
      .trim()
      .replace(/^(?:tunnel\s*url|worker\s*url|comfyui\s*url|url)\s*:\s*/i, "")
      .trim()
      .replace(/\/+$/, "");
    const cleanedToken = gpuToken
      .trim()
      .replace(/^(?:x-worker-token|worker\s*token|token)\s*:\s*/i, "")
      .trim();
    setGpuUrl(cleanedUrl);
    setGpuToken(cleanedToken);

    if (!cleanedUrl) {
      setGpuMessageIsError(true);
      setGpuMessage("Enter the https://....trycloudflare.com Tunnel URL (or ComfyUI server URL).");
      return;
    }

    try {
      const parsed = new URL(cleanedUrl);
      const host = parsed.hostname.toLowerCase();
      if (
        host === "colab.research.google.com" ||
        host === "kaggle.com" ||
        host === "www.kaggle.com" ||
        host === "github.com" ||
        host === "huggingface.co"
      ) {
        setGpuMessageIsError(true);
        setGpuMessage(
          `You pasted a webpage URL (${host}), not the worker tunnel URL. Run the Kaggle/Colab cell and paste the https://....trycloudflare.com Tunnel URL.`
        );
        return;
      }
    } catch {
      setGpuMessageIsError(true);
      setGpuMessage("Enter a valid HTTP/HTTPS URL (e.g. https://words-here.trycloudflare.com).");
      return;
    }

    setGpuBusy(true);
    setGpuMessage(null);
    setGpuMessageIsError(false);
    try {
      await api.ensureSession();
      const updated = await api.system.connectRemoteGpu(cleanedUrl, cleanedToken);
      setSystemStatus(updated);
      setGpuMessageIsError(false);
      const modeLabel = updated.remote_gpu_mode === "comfyui" ? "ComfyUI Bridge" : "Direct PyTorch";
      setGpuMessage(
        `Connected to ${updated.remote_gpu_name || "External CUDA GPU"} · ComfyUI_CatVTON_Wrapper (${modeLabel}).`
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Could not connect to external CatVTON GPU.";
      setGpuMessageIsError(true);
      setGpuMessage(msg);
    } finally {
      setGpuBusy(false);
    }
  };

  const handleDisconnectRemoteGpu = async () => {
    setGpuBusy(true);
    setGpuMessage(null);
    setGpuMessageIsError(false);
    try {
      await api.ensureSession();
      const updated = await api.system.disconnectRemoteGpu();
      setSystemStatus(updated);
      setGpuMessageIsError(false);
      setGpuMessage("Disconnected external CatVTON GPU.");
    } catch (err: unknown) {
      setGpuMessageIsError(true);
      setGpuMessage(err instanceof Error ? err.message : "Failed to disconnect external GPU.");
    } finally {
      setGpuBusy(false);
    }
  };

  const readyToGenerate =
    Boolean(personFile) &&
    Boolean(garmentFile || selectedProduct) &&
    consentAccepted &&
    (status === "idle" || status === "failed");

  return (
    <div className="space-y-8">
      {/* Configuration & Engine Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border border-border bg-card px-5 py-3.5">
        <div className="flex flex-wrap items-center gap-6">
          <div className="flex items-center gap-2.5">
            <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
              Resolution
            </span>
            <div className="inline-flex border border-border">
              {(["720p", "480p"] as const).map((res) => (
                <button
                  key={res}
                  type="button"
                  onClick={() => setResolution(res)}
                  className={`px-3 py-1 font-mono text-[11px] uppercase transition-colors ${
                    resolution === res
                      ? "bg-primary text-primary-foreground"
                      : "bg-transparent text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {res}
                </button>
              ))}
            </div>
          </div>

          <div className="h-4 w-px bg-border hidden sm:block" />

          <div className="flex items-center gap-2 font-mono text-[11px]">
            <span
              className={`h-2 w-2 rounded-full ${
                !systemStatus
                  ? "bg-muted-foreground/40"
                  : systemStatus.provider === "mock"
                  ? "bg-amber-500"
                  : systemStatus.remote_gpu_configured
                  ? "bg-emerald-600"
                  : "bg-destructive"
              }`}
            />
            <span className="text-muted-foreground">
              {!systemStatus
                ? "Checking CatVTON Engine..."
                : systemStatus.provider === "mock"
                ? "Local Mock Mode Active"
                : systemStatus.remote_gpu_configured
                ? `CatVTON Wrapper · ${systemStatus.remote_gpu_name || "CUDA"} (${
                    systemStatus.remote_gpu_mode === "comfyui" ? "ComfyUI Bridge" : "Direct PyTorch"
                  })`
                : "CatVTON GPU Disconnected — Connect Kaggle/Colab or ComfyUI"}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => setGpuDrawerOpen((v) => !v)}
            className={`inline-flex items-center gap-1.5 border px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] transition-colors ${
              systemStatus?.remote_gpu_configured
                ? "border-emerald-700/50 bg-emerald-500/10 text-foreground"
                : "border-border text-muted-foreground hover:border-foreground hover:text-foreground"
            }`}
          >
            <Cpu className="h-3 w-3" strokeWidth={1.5} />
            <span>
              {systemStatus?.remote_gpu_configured ? "CatVTON GPU Live" : "Connect CatVTON GPU"}
            </span>
          </button>

          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground hover:text-foreground"
          >
            <span>View Archive</span>
            <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.5} />
          </Link>
        </div>
      </div>

      {/* Collapsible Kaggle / Colab / ComfyUI CatVTON Connection Drawer */}
      {gpuDrawerOpen && (
        <div className="border border-border bg-surface/60 p-5 text-xs space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-3">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-accent">
                ComfyUI_CatVTON_Wrapper GPU Bridge (Kaggle / Colab / ComfyUI)
              </p>
              <ul className="mt-2 space-y-1.5 text-[11px] text-muted-foreground max-w-3xl">
                <li>
                  • <strong className="text-foreground">Option 1 — Kaggle / Colab Direct Worker</strong>: enable{" "}
                  <strong>GPU T4 x2 + Internet On</strong> in Kaggle (or T4 GPU in Colab), paste{" "}
                  <code className="border border-border bg-card px-1.5 py-0.5 font-mono text-[10px]">
                    infra/catvton/kaggle_catvton_wrapper_cell.py
                  </code>{" "}
                  into one cell (or upload{" "}
                  <code className="border border-border bg-card px-1.5 py-0.5 font-mono text-[10px]">
                    infra/catvton/VestiAI_CatVTON_Wrapper_GPU.ipynb
                  </code>
                  ), Run, and paste the printed Tunnel URL &amp; Worker Token.
                </li>
                <li>
                  • <strong className="text-foreground">Option 2 — ComfyUI HTTP Bridge</strong>: paste your tunneled ComfyUI URL running{" "}
                  <code className="border border-border bg-card px-1.5 py-0.5 font-mono text-[10px]">
                    chflame163/ComfyUI_CatVTON_Wrapper
                  </code>{" "}
                  (token optional). VestiAI auto-detects ComfyUI via{" "}
                  <code className="font-mono">/system_stats</code> and dispatches your API workflow.
                </li>
              </ul>
            </div>
            <button
              type="button"
              onClick={() => setGpuDrawerOpen(false)}
              className="text-muted-foreground hover:text-foreground"
              aria-label="Close CatVTON GPU panel"
            >
              <X className="h-4 w-4" strokeWidth={1.5} />
            </button>
          </div>

          <form onSubmit={handleConnectRemoteGpu} className="grid gap-3 sm:grid-cols-12 items-end">
            <div className="sm:col-span-6">
              <label className="block font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
                Tunnel URL / ComfyUI URL
              </label>
              <input
                type="text"
                value={gpuUrl}
                onChange={(e) => setGpuUrl(e.target.value)}
                placeholder="https://example-words.trycloudflare.com"
                className="mt-1 w-full border border-border bg-card px-3 py-2 font-mono text-xs focus:border-foreground focus:outline-none"
              />
            </div>

            <div className="sm:col-span-3">
              <label className="block font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
                Worker Token (Blank for ComfyUI)
              </label>
              <input
                type="password"
                value={gpuToken}
                onChange={(e) => setGpuToken(e.target.value)}
                placeholder="Token from Kaggle/Colab"
                className="mt-1 w-full border border-border bg-card px-3 py-2 font-mono text-xs focus:border-foreground focus:outline-none"
              />
            </div>

            <div className="sm:col-span-3 flex gap-2">
              <button
                type="submit"
                disabled={gpuBusy}
                className="flex-1 border border-primary bg-primary px-4 py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent disabled:opacity-50"
              >
                {gpuBusy ? "Checking..." : "Connect GPU"}
              </button>
              {systemStatus?.remote_gpu_configured && (
                <button
                  type="button"
                  disabled={gpuBusy}
                  onClick={handleDisconnectRemoteGpu}
                  className="border border-border bg-card px-3 py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground hover:border-destructive hover:text-destructive"
                >
                  Disconnect
                </button>
              )}
            </div>
          </form>

          {systemStatus?.remote_gpu_configured && (
            <p className="font-mono text-[11px] text-emerald-700 dark:text-emerald-400">
              Active Worker: {systemStatus.remote_gpu_host} · {systemStatus.remote_gpu_name}
              {systemStatus.remote_gpu_vram_gb ? ` (${systemStatus.remote_gpu_vram_gb} GB VRAM)` : ""}
            </p>
          )}
          {gpuMessage && (
            <p className={`text-[11px] leading-relaxed ${gpuMessageIsError ? "text-destructive" : "text-muted-foreground"}`}>
              {gpuMessage}
            </p>
          )}
        </div>
      )}

      {error && (
        <div className="flex items-start justify-between gap-4 border border-destructive/50 bg-destructive/5 px-5 py-4 text-xs text-destructive">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.5} />
            <span>{error}</span>
          </div>
          {status === "failed" && (
            <button
              type="button"
              onClick={handleReset}
              className="shrink-0 font-mono text-[11px] uppercase tracking-[0.14em] underline underline-offset-4"
            >
              Reset
            </button>
          )}
        </div>
      )}

      {/* Three-Column Workbench */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Column 1: Portrait */}
        <div className="lg:col-span-4 flex flex-col border border-border bg-card p-6">
          <div className="mb-4 flex items-center justify-between border-b border-border pb-3">
            <div className="flex items-baseline gap-2.5">
              <span className="font-mono text-xs text-accent">01</span>
              <h2 className="font-serif text-xl font-medium">Portrait</h2>
            </div>
            <div className="flex items-center gap-3">
              {!personPreview && (
                <button
                  type="button"
                  onClick={handleUseSamplePortrait}
                  className="font-mono text-[10px] uppercase tracking-[0.14em] text-accent hover:underline"
                >
                  Use Sample
                </button>
              )}
              {personPreview && (
                <button
                  type="button"
                  onClick={() => {
                    if (personPreview?.startsWith("blob:")) URL.revokeObjectURL(personPreview);
                    if (personInputRef.current) personInputRef.current.value = "";
                    setPersonFile(null);
                    setPersonPreview(null);
                    if (status === "failed") setStatus("idle");
                  }}
                  className="text-muted-foreground hover:text-destructive"
                  aria-label="Remove portrait"
                >
                  <X className="h-4 w-4" strokeWidth={1.5} />
                </button>
              )}
            </div>
          </div>

          <input
            ref={personInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={handlePersonSelect}
          />

          {personPreview ? (
            <div className="relative aspect-[3/4] overflow-hidden border border-border bg-surface">
              <img
                src={personPreview}
                alt="Uploaded portrait"
                className="h-full w-full object-cover"
              />
              <button
                type="button"
                onClick={() => personInputRef.current?.click()}
                className="absolute bottom-3 right-3 border border-white/30 bg-black/75 px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.14em] text-white backdrop-blur-sm hover:bg-black"
              >
                Replace
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => personInputRef.current?.click()}
              className="flex aspect-[3/4] w-full flex-col items-center justify-center border border-dashed border-border bg-surface/50 p-8 text-center transition-colors hover:border-foreground/50 hover:bg-surface"
            >
              <Upload className="h-6 w-6 text-muted-foreground" strokeWidth={1.25} />
              <p className="mt-4 text-xs font-medium uppercase tracking-[0.14em]">
                Upload Portrait
              </p>
              <p className="mt-2 max-w-[200px] text-[11px] leading-relaxed text-muted-foreground">
                Clear, front-facing photograph in natural light. JPEG, PNG, or WebP up to 10MB.
              </p>
            </button>
          )}
        </div>

        {/* Column 2: Garment & Masking */}
        <div className="lg:col-span-4 flex flex-col border border-border bg-card p-6">
          <div className="mb-4 flex items-center justify-between border-b border-border pb-3">
            <div className="flex items-baseline gap-2.5">
              <span className="font-mono text-xs text-accent">02</span>
              <h2 className="font-serif text-xl font-medium">Garment</h2>
            </div>
            {garmentPreview && (
              <button
                type="button"
                onClick={() => {
                  if (garmentPreview?.startsWith("blob:")) URL.revokeObjectURL(garmentPreview);
                  if (garmentInputRef.current) garmentInputRef.current.value = "";
                  setGarmentFile(null);
                  setSelectedProduct(null);
                  setGarmentPreview(null);
                  if (status === "failed") setStatus("idle");
                }}
                className="text-muted-foreground hover:text-destructive"
                aria-label="Remove garment"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            )}
          </div>

          <input
            ref={garmentInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={handleGarmentSelect}
          />
          <input
            ref={maskInputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="hidden"
            onChange={handleMaskSelect}
          />

          {garmentPreview ? (
            <div className="relative aspect-[3/4] overflow-hidden border border-border bg-surface">
              <img
                src={garmentPreview}
                alt="Garment reference"
                className="h-full w-full object-cover"
              />
              {selectedProduct && (
                <div className="absolute inset-x-0 bottom-0 border-t border-border bg-background/90 px-3 py-2 backdrop-blur-sm">
                  <p className="font-serif text-sm font-medium truncate">
                    {selectedProduct.name}
                  </p>
                </div>
              )}
              <button
                type="button"
                onClick={() => garmentInputRef.current?.click()}
                className="absolute top-3 right-3 border border-white/30 bg-black/75 px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] text-white backdrop-blur-sm hover:bg-black"
              >
                Upload Custom
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => garmentInputRef.current?.click()}
              className="flex aspect-[3/4] w-full flex-col items-center justify-center border border-dashed border-border bg-surface/50 p-8 text-center transition-colors hover:border-foreground/50 hover:bg-surface"
            >
              <Upload className="h-6 w-6 text-muted-foreground" strokeWidth={1.25} />
              <p className="mt-4 text-xs font-medium uppercase tracking-[0.14em]">
                Upload Garment Reference
              </p>
              <p className="mt-2 max-w-[200px] text-[11px] leading-relaxed text-muted-foreground">
                Or pick a curated piece from the quick-select strip below.
              </p>
            </button>
          )}

          {/* Quick-select from seeded catalogue */}
          {catalogue.length > 0 && (
            <div className="mt-4">
              <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                Collection Quick-Select
              </p>
              <div className="mt-2 flex gap-2 overflow-x-auto pb-1">
                {catalogue.map((prod) => {
                  const isSel = selectedProduct?.id === prod.id;
                  return (
                    <button
                      key={prod.id}
                      type="button"
                      onClick={() => selectCatalogueProduct(prod)}
                      className={`shrink-0 border p-1 transition-colors ${
                        isSel ? "border-accent ring-1 ring-accent" : "border-border hover:border-foreground/40"
                      }`}
                      title={prod.name}
                    >
                      <img
                        src={prod.images[0]?.url || "/images/garment-blazer.png"}
                        alt={prod.name}
                        className="h-14 w-11 object-cover bg-surface"
                      />
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Category Selector */}
          <div className="mt-4">
            <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
              Garment Category
            </p>
            <div className="mt-2 grid grid-cols-3 gap-1.5">
              {CATEGORIES.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setCategory(c.id)}
                  className={`border px-2 py-2 font-mono text-[11px] uppercase tracking-wider transition-colors ${
                    category === c.id
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-transparent text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {c.label}
                </button>
              ))}
            </div>
          </div>

          {/* Optional Garment Note */}
          <div className="mt-4">
            <label
              htmlFor="garment-note"
              className="block font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground"
            >
              Styling Note (Optional)
            </label>
            <input
              id="garment-note"
              type="text"
              maxLength={240}
              value={garmentNote}
              onChange={(e) => setGarmentNote(e.target.value)}
              placeholder="e.g. tailored charcoal wool blazer"
              className="mt-1.5 w-full border border-border bg-background px-3 py-2 text-xs focus:border-foreground focus:outline-none"
            />
          </div>

          {/* Collapsible Optional Mask & CatVTONWrapper Tuning */}
          <div className="mt-4 border-t border-border pt-3">
            <button
              type="button"
              onClick={() => setTuningOpen((v) => !v)}
              className="flex w-full items-center justify-between font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground hover:text-foreground"
            >
              <span className="inline-flex items-center gap-1.5">
                <SlidersHorizontal className="h-3 w-3 text-accent" />
                <span>Mask &amp; CatVTONWrapper Tuning</span>
              </span>
              {tuningOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>

            {tuningOpen && (
              <div className="mt-3 space-y-3 border border-border bg-surface/40 p-3 text-xs">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-muted-foreground">
                      Mask Source
                    </span>
                    {maskFile && (
                      <button
                        type="button"
                        onClick={() => {
                          if (maskPreview?.startsWith("blob:")) URL.revokeObjectURL(maskPreview);
                          if (maskInputRef.current) maskInputRef.current.value = "";
                          setMaskFile(null);
                          setMaskPreview(null);
                        }}
                        className="font-mono text-[10px] uppercase text-destructive hover:underline"
                      >
                        Reset to Auto
                      </button>
                    )}
                  </div>
                  <div className="mt-1.5 flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => maskInputRef.current?.click()}
                      className="flex-1 border border-dashed border-border bg-card px-2.5 py-2 font-mono text-[10px] uppercase tracking-[0.12em] text-muted-foreground hover:border-foreground hover:text-foreground"
                    >
                      {maskFile ? `Custom: ${maskFile.name}` : "Auto Category Mask (Click to Upload Custom PNG)"}
                    </button>
                    {maskPreview && (
                      <img src={maskPreview} alt="Custom mask" className="h-9 w-9 border border-border object-cover" />
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="block font-mono text-[10px] uppercase text-muted-foreground">
                      Mask Grow ({maskGrow}px)
                    </label>
                    <input
                      type="number"
                      min={-50}
                      max={100}
                      value={maskGrow}
                      onChange={(e) => setMaskGrow(Number(e.target.value))}
                      className="mt-1 w-full border border-border bg-card px-2 py-1 font-mono text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-mono text-[10px] uppercase text-muted-foreground">
                      Steps ({steps})
                    </label>
                    <input
                      type="number"
                      min={10}
                      max={80}
                      value={steps}
                      onChange={(e) => setSteps(Number(e.target.value))}
                      className="mt-1 w-full border border-border bg-card px-2 py-1 font-mono text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-mono text-[10px] uppercase text-muted-foreground">
                      CFG Scale
                    </label>
                    <input
                      type="number"
                      step={0.5}
                      min={1.0}
                      max={10.0}
                      value={cfg}
                      onChange={(e) => setCfg(Number(e.target.value))}
                      className="mt-1 w-full border border-border bg-card px-2 py-1 font-mono text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-mono text-[10px] uppercase text-muted-foreground">
                      Precision
                    </label>
                    <select
                      value={mixedPrecision}
                      onChange={(e) => setMixedPrecision(e.target.value as Precision)}
                      className="mt-1 w-full border border-border bg-card px-2 py-1 font-mono text-xs"
                    >
                      <option value="fp16">fp16 (Recommended T4)</option>
                      <option value="bf16">bf16 (L4 / A100)</option>
                      <option value="fp32">fp32</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="block font-mono text-[10px] uppercase text-muted-foreground">
                    Seed (-1 for Random)
                  </label>
                  <input
                    type="number"
                    min={-1}
                    value={seed}
                    onChange={(e) => setSeed(Number(e.target.value))}
                    className="mt-1 w-full border border-border bg-card px-2 py-1 font-mono text-xs"
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Column 3: Synthesis Result */}
        <div className="lg:col-span-4 flex flex-col border border-border bg-card p-6">
          <div className="mb-4 flex items-center justify-between border-b border-border pb-3">
            <div className="flex items-baseline gap-2.5">
              <span className="font-mono text-xs text-accent">03</span>
              <h2 className="font-serif text-xl font-medium">Synthesis</h2>
            </div>
            {status === "completed" && (
              <button
                type="button"
                onClick={handleReset}
                className="inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-[0.14em] text-accent hover:underline"
              >
                <RefreshCw className="h-3 w-3" strokeWidth={1.5} />
                <span>New Fitting</span>
              </button>
            )}
          </div>

          <div className="flex-1">
            {status === "completed" && resultUrl && personPreview ? (
              <div className="space-y-4">
                {viewMode === "slider" ? (
                  <CompareSlider
                    beforeSrc={personPreview}
                    afterSrc={resultUrl}
                    beforeLabel="ORIGINAL"
                    afterLabel="FITTING"
                  />
                ) : viewMode === "side" ? (
                  <div className="grid aspect-[3/4] grid-cols-2 gap-1 border border-border bg-surface">
                    <img src={personPreview} alt="Original" className="h-full w-full object-cover" />
                    <img src={resultUrl} alt="Fitting Result" className="h-full w-full object-cover" />
                  </div>
                ) : (
                  <div className="aspect-[3/4] overflow-hidden border border-border bg-surface">
                    <img src={resultUrl} alt="Fitting Result" className="h-full w-full object-cover" />
                  </div>
                )}

                {/* View Mode Tabs */}
                <div className="grid grid-cols-3 border border-border font-mono text-[10px] uppercase tracking-[0.14em]">
                  {(
                    [
                      ["slider", "Slider"],
                      ["side", "Split"],
                      ["result", "Result"],
                    ] as const
                  ).map(([mode, label]) => (
                    <button
                      key={mode}
                      type="button"
                      onClick={() => setViewMode(mode)}
                      className={`py-2 transition-colors ${
                        viewMode === mode
                          ? "bg-primary text-primary-foreground"
                          : "text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                {typeof generationTimeMs === "number" && generationTimeMs > 0 && (
                  <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground text-center">
                    Synthesized in {(generationTimeMs / 1000).toFixed(1)}s · {resolution}
                    {resultModelName ? ` · ${resultModelName}` : ""}
                  </p>
                )}

                <button
                  type="button"
                  onClick={() => downloadImageFile(resultUrl, "vestiai-fitting.jpg")}
                  className="flex w-full items-center justify-center gap-2 border border-primary bg-primary py-3.5 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent"
                >
                  <Download className="h-4 w-4" strokeWidth={1.5} />
                  <span>Download Portrait</span>
                </button>
              </div>
            ) : status === "uploading" || status === "queued" || status === "processing" ? (
              <div className="flex aspect-[3/4] flex-col items-center justify-center border border-border bg-surface/50 p-8 text-center">
                <div className="h-10 w-10 animate-spin rounded-full border-2 border-border border-t-accent" />
                <p className="mt-5 font-mono text-[11px] uppercase tracking-[0.2em] text-foreground">
                  {status}
                </p>
                <p className="mt-2 max-w-[220px] text-xs leading-relaxed text-muted-foreground">
                  {statusMessage}
                </p>
              </div>
            ) : (
              <div className="flex aspect-[3/4] flex-col items-center justify-center border border-border bg-surface/30 p-8 text-center">
                <p className="font-serif text-xl text-muted-foreground italic">
                  Awaiting selection
                </p>
                <p className="mt-2 max-w-[220px] text-[11px] leading-relaxed text-muted-foreground">
                  Connect your CatVTON GPU, supply portrait &amp; garment, confirm consent, and generate.
                </p>
              </div>
            )}
          </div>

          {status !== "completed" && (
            <div className="mt-5 space-y-4">
              {/* Explicit Consent Checkbox */}
              <label className="flex items-start gap-2.5 cursor-pointer text-[11px] leading-relaxed text-muted-foreground">
                <span className="relative mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center border border-foreground/40 bg-background">
                  <input
                    type="checkbox"
                    checked={consentAccepted}
                    onChange={(e) => setConsentAccepted(e.target.checked)}
                    className="peer sr-only"
                  />
                  {consentAccepted && <Check className="h-3 w-3 text-accent" strokeWidth={2.5} />}
                </span>
                <span>
                  I consent to processing my portrait with VestiAI&apos;s ComfyUI_CatVTON_Wrapper engine solely for this fitting preview.{" "}
                  <Link href="/privacy" className="underline underline-offset-2 hover:text-foreground">
                    Privacy Policy
                  </Link>
                </span>
              </label>

              <button
                type="button"
                onClick={handleGenerate}
                disabled={!readyToGenerate}
                className={`w-full py-3.5 text-xs font-medium uppercase tracking-[0.18em] transition-colors ${
                  readyToGenerate
                    ? "border border-primary bg-primary text-primary-foreground hover:bg-accent hover:border-accent cursor-pointer"
                    : "border border-border bg-muted text-muted-foreground cursor-not-allowed"
                }`}
              >
                {status === "idle"
                  ? "Generate Fitting Preview"
                  : status === "failed"
                  ? "Retry Fitting Preview"
                  : statusMessage}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
