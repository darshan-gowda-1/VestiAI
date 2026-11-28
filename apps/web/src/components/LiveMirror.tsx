"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Camera,
  CameraOff,
  Download,
  RefreshCw,
  Upload,
} from "lucide-react";
import { api, downloadImageFile, ProductItem, SystemStatus } from "@/lib/api";
import { CompareSlider } from "@/components/CompareSlider";

type Category = "tshirt" | "shirt" | "jacket" | "dress" | "trousers" | "skirt";

const CATEGORIES: { id: Category; label: string }[] = [
  { id: "tshirt", label: "T-Shirt" },
  { id: "shirt", label: "Shirt" },
  { id: "jacket", label: "Jacket" },
  { id: "dress", label: "Dress" },
  { id: "trousers", label: "Trousers" },
  { id: "skirt", label: "Skirt" },
];

export default function LiveMirror() {
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [catalogue, setCatalogue] = useState<ProductItem[]>([]);

  const [cameraActive, setCameraActive] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [connectionState, setConnectionState] = useState<string>("standby");
  const [error, setError] = useState<string | null>(null);

  const [category, setCategory] = useState<Category>("jacket");
  const [selectedProduct, setSelectedProduct] = useState<ProductItem | null>(null);
  const [customGarmentFile, setCustomGarmentFile] = useState<File | null>(null);
  const [customGarmentPreview, setCustomGarmentPreview] = useState<string | null>(null);

  const [applyingState, setApplyingState] = useState(false);
  const [capturedFrameUrl, setCapturedFrameUrl] = useState<string | null>(null);
  const [fittedResultUrl, setFittedResultUrl] = useState<string | null>(null);
  const [generationTimeMs, setGenerationTimeMs] = useState<number | null>(null);

  const localVideoRef = useRef<HTMLVideoElement>(null);
  const localStreamRef = useRef<MediaStream | null>(null);
  const garmentInputRef = useRef<HTMLInputElement>(null);

  const stopMediaResources = () => {
    if (localStreamRef.current) {
      localStreamRef.current.getTracks().forEach((t) => t.stop());
      localStreamRef.current = null;
    }
  };

  const disconnectStream = () => {
    stopMediaResources();
    if (localVideoRef.current) localVideoRef.current.srcObject = null;
    setCameraActive(false);
    setConnecting(false);
    setConnectionState("standby");
  };

  useEffect(() => {
    api.system.status().then(setSystemStatus).catch(() => null);
    api.products
      .list()
      .then((items) => {
        setCatalogue(items);
        if (items.length > 0) {
          setSelectedProduct((prev) => {
            if (prev) return prev;
            const first = items[0];
            if (first.category_slug && CATEGORIES.some((c) => c.id === first.category_slug)) {
              setCategory(first.category_slug as Category);
            }
            return first;
          });
        }
      })
      .catch(() => null);

    return () => {
      stopMediaResources();
    };
  }, []);

  useEffect(() => {
    return () => {
      if (customGarmentPreview?.startsWith("blob:")) URL.revokeObjectURL(customGarmentPreview);
    };
  }, [customGarmentPreview]);

  useEffect(() => {
    return () => {
      if (capturedFrameUrl?.startsWith("blob:")) URL.revokeObjectURL(capturedFrameUrl);
    };
  }, [capturedFrameUrl]);

  const startMirrorCamera = async () => {
    setError(null);
    setConnecting(true);
    setFittedResultUrl(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          width: { ideal: 768 },
          height: { ideal: 1024 },
          facingMode: "user",
        },
      });
      localStreamRef.current = stream;
      if (localVideoRef.current) {
        localVideoRef.current.srcObject = stream;
      }
      setCameraActive(true);
      setConnectionState("camera live");
    } catch (err: unknown) {
      disconnectStream();
      setError(err instanceof Error ? err.message : "Could not access webcam.");
    } finally {
      setConnecting(false);
    }
  };

  const captureAndFit = async () => {
    const video = localVideoRef.current;
    if (!video || !video.videoWidth || !video.videoHeight) {
      setError("Camera feed is not ready yet. Allow camera permissions first.");
      return;
    }
    if (!customGarmentFile && !selectedProduct) {
      setError("Select a garment or upload a reference piece first.");
      return;
    }

    setError(null);
    setApplyingState(true);
    setConnectionState("synthesizing via CatVTON...");

    try {
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("Unable to initialize capture buffer");
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

      const blob = await new Promise<Blob>((resolve, reject) => {
        canvas.toBlob(
          (b) => (b ? resolve(b) : reject(new Error("Frame encoding failed"))),
          "image/jpeg",
          0.92
        );
      });

      const frameFile = new File([blob], "mirror-capture.jpg", { type: "image/jpeg" });
      if (capturedFrameUrl?.startsWith("blob:")) URL.revokeObjectURL(capturedFrameUrl);
      setCapturedFrameUrl(URL.createObjectURL(blob));

      await api.ensureSession();
      await api.users.recordConsent("1.0.0");

      const personUpload = await api.uploads.uploadPerson(frameFile);
      let garmentUploadId: string | undefined;
      if (customGarmentFile) {
        const gUp = await api.uploads.uploadGarment(customGarmentFile);
        garmentUploadId = gUp.id;
      }

      const job = await api.tryons.create({
        person_image_id: personUpload.id,
        garment_image_id: garmentUploadId,
        product_id: selectedProduct?.id,
        category,
        resolution: "720p",
      });

      const completed = await api.tryons.poll(job.id);
      if (completed.status === "completed" && completed.result?.result_url) {
        setFittedResultUrl(completed.result.result_url);
        setGenerationTimeMs(completed.result.generation_time_ms || null);
        setConnectionState("fitting ready");
      } else {
        throw new Error(completed.error_message || "CatVTON fitting failed.");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to capture and synthesize look.");
      setConnectionState("camera live");
    } finally {
      setApplyingState(false);
    }
  };

  const handleSelectCatalogueGarment = (prod: ProductItem) => {
    setSelectedProduct(prod);
    if (customGarmentPreview?.startsWith("blob:")) URL.revokeObjectURL(customGarmentPreview);
    setCustomGarmentFile(null);
    setCustomGarmentPreview(null);
    if (prod.category_slug && CATEGORIES.some((c) => c.id === prod.category_slug)) {
      setCategory(prod.category_slug as Category);
    }
  };

  const handleCustomGarmentUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (customGarmentPreview?.startsWith("blob:")) URL.revokeObjectURL(customGarmentPreview);
    setSelectedProduct(null);
    setCustomGarmentFile(file);
    setCustomGarmentPreview(URL.createObjectURL(file));
  };

  return (
    <div className="space-y-6">
      {/* Control Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border border-border bg-card px-5 py-3.5">
        <div className="flex flex-wrap items-center gap-4">
          <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-foreground">
            CatVTON Wrapper Camera Capture
          </span>
          <span className="hidden h-3.5 w-px bg-border sm:inline-block" />
          <div className="inline-flex border border-border">
            {CATEGORIES.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setCategory(c.id)}
                className={`px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider transition-colors ${
                  category === c.id
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {c.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 font-mono text-[11px]">
          <span
            className={`h-2 w-2 rounded-full ${
              cameraActive
                ? "bg-emerald-600 animate-pulse"
                : connecting || applyingState
                ? "bg-amber-500 animate-pulse"
                : "bg-muted-foreground/40"
            }`}
          />
          <span className="uppercase tracking-[0.14em] text-muted-foreground">
            {connectionState}
          </span>
        </div>
      </div>

      {/* Mode Notice */}
      {systemStatus && (
        <div className="flex flex-wrap items-center justify-between gap-3 border border-border bg-surface/60 px-5 py-3.5 text-xs">
          <div className="flex items-start gap-3">
            <Camera className="mt-0.5 h-4 w-4 shrink-0 text-accent" strokeWidth={1.5} />
            <p className="text-muted-foreground leading-relaxed">
              {systemStatus.remote_gpu_configured || systemStatus.provider === "mock" ? (
                <>
                  Connected to <strong className="text-foreground">ComfyUI_CatVTON_Wrapper</strong>{" "}
                  ({systemStatus.remote_gpu_name || systemStatus.model}). Capture a clear portrait frame and press{" "}
                  <strong className="text-foreground">Capture &amp; Fit Look</strong>.
                </>
              ) : (
                <>
                  CatVTON GPU worker is not connected yet. Launch Kaggle / Colab or ComfyUI Bridge in{" "}
                  <Link href="/studio" className="underline text-foreground hover:text-accent">
                    Fitting Studio
                  </Link>{" "}
                  first.
                </>
              )}
            </p>
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2.5 border border-destructive/50 bg-destructive/5 px-5 py-3.5 text-xs text-destructive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.5} />
          <span>{error}</span>
        </div>
      )}

      {/* Main Mirror Layout */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8 border border-border bg-card p-5">
          <div className="mb-4 flex items-center justify-between border-b border-border pb-3">
            <div className="flex items-baseline gap-2.5">
              <span className="font-mono text-xs text-accent">
                {fittedResultUrl ? "RESULT" : "MIRROR"}
              </span>
              <h2 className="font-serif text-xl font-medium">
                {fittedResultUrl ? "CatVTON Fitting Comparison" : "Camera Feed"}
              </h2>
            </div>

            {fittedResultUrl && (
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => {
                    setFittedResultUrl(null);
                    setConnectionState(cameraActive ? "camera live" : "standby");
                  }}
                  className="inline-flex items-center gap-1.5 border border-border px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] hover:border-foreground"
                >
                  <RefreshCw className="h-3 w-3" strokeWidth={1.5} />
                  <span>Return to Camera</span>
                </button>
                <button
                  type="button"
                  onClick={() => downloadImageFile(fittedResultUrl, "vestiai-mirror-fitting.jpg")}
                  className="inline-flex items-center gap-1.5 border border-primary bg-primary px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] text-primary-foreground hover:bg-accent hover:border-accent"
                >
                  <Download className="h-3 w-3" strokeWidth={1.5} />
                  <span>Download</span>
                </button>
              </div>
            )}
          </div>

          {fittedResultUrl && capturedFrameUrl ? (
            <div className="mx-auto max-w-md space-y-3">
              <CompareSlider
                beforeSrc={capturedFrameUrl}
                afterSrc={fittedResultUrl}
                beforeLabel="CAPTURED"
                afterLabel="CATVTON"
              />
              {typeof generationTimeMs === "number" && generationTimeMs > 0 && (
                <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground text-center">
                  Synthesized in {(generationTimeMs / 1000).toFixed(1)}s via ComfyUI_CatVTON_Wrapper
                </p>
              )}
            </div>
          ) : (
            <div className="relative aspect-[4/3] w-full overflow-hidden border border-border bg-surface">
              <video
                ref={localVideoRef}
                autoPlay
                muted
                playsInline
                className={`h-full w-full -scale-x-100 object-cover ${
                  cameraActive ? "block" : "hidden"
                }`}
              />

              {applyingState && (
                <div className="absolute inset-0 flex flex-col items-center justify-center bg-background/80 backdrop-blur-xs">
                  <div className="h-10 w-10 animate-spin rounded-full border-2 border-border border-t-accent" />
                  <p className="mt-4 font-mono text-[11px] uppercase tracking-[0.18em]">
                    Synthesizing with CatVTON...
                  </p>
                </div>
              )}

              {!cameraActive && (
                <div className="absolute inset-0 flex flex-col items-center justify-center bg-surface/90 p-8 text-center">
                  <Camera className="h-8 w-8 text-muted-foreground" strokeWidth={1.25} />
                  <p className="mt-4 font-serif text-2xl font-normal">
                    {connecting ? "Initializing Camera..." : "Studio Fitting Mirror"}
                  </p>
                  <p className="mt-2 max-w-md text-xs leading-relaxed text-muted-foreground">
                    Enable your camera, pick a garment from the wardrobe strip, and capture a crisp still frame for ComfyUI_CatVTON_Wrapper try-on.
                  </p>
                </div>
              )}
            </div>
          )}

          {/* Action Bar */}
          <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center">
            {!cameraActive ? (
              <button
                type="button"
                disabled={connecting}
                onClick={startMirrorCamera}
                className="inline-flex shrink-0 items-center justify-center gap-2 border border-primary bg-primary px-6 py-3 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent disabled:opacity-50"
              >
                <Camera className="h-4 w-4" strokeWidth={1.5} />
                <span>{connecting ? "Starting..." : "Start Camera Mirror"}</span>
              </button>
            ) : (
              <>
                <button
                  type="button"
                  disabled={applyingState}
                  onClick={captureAndFit}
                  className="inline-flex shrink-0 items-center justify-center gap-2 border border-primary bg-primary px-6 py-3 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent disabled:opacity-50"
                >
                  <Camera className="h-4 w-4" strokeWidth={1.5} />
                  <span>{applyingState ? "Synthesizing..." : "Capture & Fit Look"}</span>
                </button>
                <button
                  type="button"
                  onClick={disconnectStream}
                  className="inline-flex shrink-0 items-center justify-center gap-2 border border-border bg-card px-5 py-3 text-xs font-medium uppercase tracking-[0.16em] text-foreground hover:border-destructive hover:text-destructive"
                >
                  <CameraOff className="h-4 w-4" strokeWidth={1.5} />
                  <span>Stop Camera</span>
                </button>
              </>
            )}
          </div>
        </div>

        {/* Garment Switcher Sidebar */}
        <div className="lg:col-span-4 border border-border bg-card p-5 flex flex-col justify-between space-y-5">
          <div>
            <div className="mb-4 flex items-center justify-between border-b border-border pb-3">
              <h2 className="font-serif text-xl font-medium">Mirror Wardrobe</h2>
            </div>

            <input
              ref={garmentInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={handleCustomGarmentUpload}
            />

            <button
              type="button"
              onClick={() => garmentInputRef.current?.click()}
              className="mb-4 flex w-full items-center justify-center gap-2 border border-dashed border-border bg-surface/50 py-3 font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground hover:border-foreground hover:text-foreground"
            >
              <Upload className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Upload Custom Reference</span>
            </button>

            {customGarmentPreview && (
              <div className="mb-4 border border-accent p-2 bg-surface/40">
                <img
                  src={customGarmentPreview}
                  alt="Custom garment"
                  className="h-36 w-full object-cover"
                />
                <p className="mt-1.5 font-mono text-[10px] uppercase tracking-[0.14em] text-accent">
                  Custom Reference Active
                </p>
              </div>
            )}

            <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground mb-2.5">
              Select Piece to Try On
            </p>
            <div className="grid grid-cols-2 gap-3 max-h-[360px] overflow-y-auto pr-1">
              {catalogue.map((prod) => {
                const active = selectedProduct?.id === prod.id;
                return (
                  <button
                    key={prod.id}
                    type="button"
                    onClick={() => handleSelectCatalogueGarment(prod)}
                    className={`group text-left border p-1.5 transition-colors ${
                      active ? "border-accent ring-1 ring-accent" : "border-border hover:border-foreground/40"
                    }`}
                  >
                    <div className="aspect-[3/4] overflow-hidden bg-surface">
                      <img
                        src={prod.images[0]?.url || "/images/garment-blazer.png"}
                        alt={prod.name}
                        className="h-full w-full object-cover"
                      />
                    </div>
                    <p className="mt-1.5 font-serif text-sm leading-tight line-clamp-1">
                      {prod.name}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>

          <p className="border-t border-border pt-3 text-[11px] leading-relaxed text-muted-foreground">
            Camera snapshot synthesis powered exclusively by chflame163/ComfyUI_CatVTON_Wrapper. Captures are stripped of EXIF tags before processing.
          </p>
        </div>
      </div>
    </div>
  );
}
