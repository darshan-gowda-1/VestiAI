"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Camera,
  CameraOff,
  Download,
  Film,
  RefreshCw,
  ShoppingBag,
  Sparkles,
  Upload,
} from "lucide-react";
import { api, downloadImageFile, ProductItem, SystemStatus, TryOnJobItem } from "@/lib/api";
import { CompareSlider } from "@/components/CompareSlider";
import { ImageToVideoPlayer } from "@/components/ImageToVideoPlayer";
import { useStore } from "@/components/StoreProvider";

type Category = "tshirt" | "shirt" | "jacket" | "dress" | "trousers" | "skirt";
type ResultView = "live_blend" | "slider" | "video";

const CATEGORIES: { id: Category; label: string }[] = [
  { id: "tshirt", label: "T-Shirt" },
  { id: "shirt", label: "Shirt" },
  { id: "jacket", label: "Jacket" },
  { id: "dress", label: "Dress" },
  { id: "trousers", label: "Trousers" },
  { id: "skirt", label: "Skirt" },
];

function explainCameraError(err: unknown): string {
  const name = err instanceof DOMException ? err.name : "";
  const msg = err instanceof Error ? err.message : String(err || "");

  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return "Camera permission was denied. Click the camera/lock icon in your browser address bar, allow Camera access, and retry.";
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return "No webcam was detected on this device. Connect a camera or use 'Upload Portrait Snapshot' below.";
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return "Camera is currently in use by another application (Zoom, Teams, OBS, or another tab). Close it and click Start Camera again.";
  }
  if (name === "OverconstrainedError") {
    return "Selected camera does not match requested resolution. Try switching cameras or restarting.";
  }
  if (name === "SecurityError") {
    return "Camera access requires a secure origin (HTTPS or http://localhost:3000 / http://127.0.0.1:3000).";
  }
  return msg || "Could not access webcam.";
}

export default function LiveMirror() {
  const { addToCart } = useStore();
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [catalogue, setCatalogue] = useState<ProductItem[]>([]);
  const [wardrobeGender, setWardrobeGender] = useState<"all" | "men" | "women">("all");

  const [cameraActive, setCameraActive] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [connectionState, setConnectionState] = useState<string>("standby");
  const [error, setError] = useState<string | null>(null);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>("");

  const [category, setCategory] = useState<Category>("jacket");
  const [selectedProduct, setSelectedProduct] = useState<ProductItem | null>(null);
  const [customGarmentFile, setCustomGarmentFile] = useState<File | null>(null);
  const [customGarmentPreview, setCustomGarmentPreview] = useState<string | null>(null);

  const [applyingState, setApplyingState] = useState(false);
  const [capturedFrameUrl, setCapturedFrameUrl] = useState<string | null>(null);
  const [completedJob, setCompletedJob] = useState<TryOnJobItem | null>(null);
  const [fittedResultUrl, setFittedResultUrl] = useState<string | null>(null);
  const [generationTimeMs, setGenerationTimeMs] = useState<number | null>(null);

  // Live Video Transition Controls
  const [resultView, setResultView] = useState<ResultView>("video");
  const [liveBlendOpacity, setLiveBlendOpacity] = useState<number>(85);
  const [autoFitLoop, setAutoFitLoop] = useState(false);
  const [showTorsoGuide, setShowTorsoGuide] = useState(true);

  const localVideoRef = useRef<HTMLVideoElement>(null);
  const localStreamRef = useRef<MediaStream | null>(null);
  const garmentInputRef = useRef<HTMLInputElement>(null);
  const snapshotInputRef = useRef<HTMLInputElement>(null);

  const stopMediaResources = useCallback(() => {
    if (localStreamRef.current) {
      localStreamRef.current.getTracks().forEach((t) => t.stop());
      localStreamRef.current = null;
    }
  }, []);

  const disconnectStream = useCallback(() => {
    stopMediaResources();
    if (localVideoRef.current) {
      localVideoRef.current.srcObject = null;
    }
    setCameraActive(false);
    setAutoFitLoop(false);
    setConnecting(false);
    setConnectionState("standby");
  }, [stopMediaResources]);

  const attachStreamToVideo = useCallback(async () => {
    const video = localVideoRef.current;
    const stream = localStreamRef.current;
    if (!video || !stream) return;
    if (video.srcObject !== stream) {
      video.srcObject = stream;
    }
    try {
      await video.play();
    } catch {
      // ignore autoplay race while muted playsInline settles
    }
  }, []);

  useEffect(() => {
    attachStreamToVideo();
  }, [cameraActive, resultView, fittedResultUrl, attachStreamToVideo]);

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

    if (typeof navigator !== "undefined" && navigator.mediaDevices?.enumerateDevices) {
      navigator.mediaDevices
        .enumerateDevices()
        .then((list) => setDevices(list.filter((d) => d.kind === "videoinput")))
        .catch(() => null);
    }

    return () => {
      stopMediaResources();
    };
  }, [stopMediaResources]);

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

  const startMirrorCamera = async (overrideDeviceId?: string) => {
    setError(null);

    if (typeof window !== "undefined" && !window.isSecureContext) {
      setError("Camera blocked: open VestiAI on http://localhost:3000 or http://127.0.0.1:3000 (or HTTPS).");
      return;
    }
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setError("This browser does not expose navigator.mediaDevices.getUserMedia(). Use Chrome, Edge, or upload a snapshot.");
      return;
    }

    stopMediaResources();
    setConnecting(true);
    setFittedResultUrl(null);
    setCompletedJob(null);

    const deviceIdToUse = overrideDeviceId ?? selectedDeviceId;

    try {
      let stream: MediaStream;
      try {
        const videoConstraints: MediaTrackConstraints = deviceIdToUse
          ? { deviceId: { exact: deviceIdToUse }, width: { ideal: 1280 }, height: { ideal: 720 } }
          : { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } };
        stream = await navigator.mediaDevices.getUserMedia({
          audio: false,
          video: videoConstraints,
        });
      } catch (constraintErr) {
        // Fallback for strict desktop/USB webcams that reject ideal/facingMode constraints
        if (
          constraintErr instanceof DOMException &&
          (constraintErr.name === "OverconstrainedError" || constraintErr.name === "NotFoundError")
        ) {
          stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: true });
        } else {
          throw constraintErr;
        }
      }

      localStreamRef.current = stream;
      const track = stream.getVideoTracks()[0];
      const activeId = track?.getSettings?.().deviceId;
      if (activeId) setSelectedDeviceId(activeId);

      // Refresh labeled camera devices now that permission is granted
      try {
        const list = await navigator.mediaDevices.enumerateDevices();
        setDevices(list.filter((d) => d.kind === "videoinput"));
      } catch {
        // ignore
      }

      setCameraActive(true);
      setConnectionState("camera live");
      await attachStreamToVideo();
    } catch (err: unknown) {
      disconnectStream();
      setError(explainCameraError(err));
    } finally {
      setConnecting(false);
    }
  };

  const runFittingOnFile = useCallback(
    async (frameFile: File, previewBlobUrl: string) => {
      if (!customGarmentFile && !selectedProduct) {
        setError("Select a garment or upload a reference piece first.");
        return;
      }

      setError(null);
      setApplyingState(true);
      setConnectionState("synthesizing via Leffa...");
      setCapturedFrameUrl((prev) => {
        if (prev?.startsWith("blob:")) URL.revokeObjectURL(prev);
        return previewBlobUrl;
      });

      try {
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
          setCompletedJob(completed);
          setFittedResultUrl(completed.result.result_url);
          setGenerationTimeMs(completed.result.generation_time_ms || null);
          setConnectionState("live transition active");
        } else {
          throw new Error(completed.error_message || "Leffa fitting failed.");
        }
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to capture and synthesize look.");
        setConnectionState(cameraActive ? "camera live" : "standby");
        setAutoFitLoop(false);
      } finally {
        setApplyingState(false);
      }
    },
    [cameraActive, category, customGarmentFile, selectedProduct]
  );

  const captureAndFit = useCallback(async () => {
    const video = localVideoRef.current;
    if (!video || !localStreamRef.current) {
      setError("Start the camera mirror first.");
      return;
    }
    if (video.readyState < 2 || !video.videoWidth || !video.videoHeight) {
      setError("Camera feed is still warming up — wait a second until you see your preview and click again.");
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      setError("Unable to initialize capture buffer.");
      return;
    }
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    const blob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(
        (b) => (b ? resolve(b) : reject(new Error("Frame encoding failed"))),
        "image/jpeg",
        0.92
      );
    });

    const frameFile = new File([blob], "mirror-capture.jpg", { type: "image/jpeg" });
    await runFittingOnFile(frameFile, URL.createObjectURL(blob));
  }, [runFittingOnFile]);

  const handleFallbackSnapshotUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    await runFittingOnFile(file, URL.createObjectURL(file));
  };

  useEffect(() => {
    if (!autoFitLoop || !cameraActive || applyingState) return;
    const timer = setTimeout(() => {
      captureAndFit();
    }, 10000);
    return () => clearTimeout(timer);
  }, [autoFitLoop, cameraActive, applyingState, captureAndFit]);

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
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-border bg-card px-5 py-3.5">
        <div className="flex flex-wrap items-center gap-4">
          <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-accent">
            Leffa Camera → Live Video Mirror
          </span>
          <span className="hidden h-3.5 w-px bg-border sm:inline-block" />
          <div className="inline-flex rounded-lg border border-border overflow-hidden">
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

        <div className="flex flex-wrap items-center gap-4">
          {devices.length > 1 && (
            <select
              value={selectedDeviceId}
              onChange={(e) => {
                const nextId = e.target.value;
                setSelectedDeviceId(nextId);
                if (cameraActive) {
                  startMirrorCamera(nextId);
                }
              }}
              aria-label="Select webcam device"
              className="rounded-lg border border-border bg-background px-2.5 py-1 font-mono text-[10px] text-foreground focus:border-primary focus:outline-none"
            >
              {devices.map((d, idx) => (
                <option key={d.deviceId || idx} value={d.deviceId}>
                  {d.label || `Camera ${idx + 1}`}
                </option>
              ))}
            </select>
          )}

          <label className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground cursor-pointer">
            <input
              type="checkbox"
              checked={showTorsoGuide}
              onChange={(e) => setShowTorsoGuide(e.target.checked)}
            />
            <span>Pose Guide</span>
          </label>
          <div className="flex items-center gap-2 font-mono text-[11px]">
            <span
              className={`h-2 w-2 rounded-full ${
                cameraActive
                  ? "bg-emerald-500 animate-pulse"
                  : connecting || applyingState
                  ? "bg-accent animate-pulse"
                  : "bg-muted-foreground/40"
              }`}
            />
            <span className="uppercase tracking-[0.14em] text-muted-foreground">
              {connectionState}
            </span>
          </div>
        </div>
      </div>

      {/* Mode Notice */}
      {systemStatus && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface/60 px-5 py-3.5 text-xs">
          <div className="flex items-start gap-3">
            <Film className="mt-0.5 h-4 w-4 shrink-0 text-accent" strokeWidth={1.5} />
            <p className="text-muted-foreground leading-relaxed">
              {systemStatus.remote_gpu_configured || systemStatus.provider === "mock" ? (
                <>
                  Connected to <strong className="text-foreground">franciszzj/Leffa</strong>{" "}
                  ({systemStatus.remote_gpu_name || systemStatus.model}). Capture a frame or enable{" "}
                  <strong className="text-foreground">Auto-Fit Loop</strong> to transition live camera footage into runway motion.
                </>
              ) : (
                <>
                  Leffa GPU worker is not connected yet. Connect Kaggle / Colab in{" "}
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
        <div className="flex items-start gap-2.5 rounded-xl border border-destructive/50 bg-destructive/10 px-5 py-3.5 text-xs text-destructive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.5} />
          <span>{error}</span>
        </div>
      )}

      {/* Main Mirror Layout */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8 rounded-xl border border-border bg-card p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
            <div className="flex items-baseline gap-2.5">
              <span className="font-mono text-xs text-accent">
                {fittedResultUrl ? "TRANSITION" : "LIVE STREAM"}
              </span>
              <h2 className="font-serif text-xl font-medium">
                {fittedResultUrl ? "Image → Live Video Synthesis" : "Live Camera Feed"}
              </h2>
            </div>

            {fittedResultUrl && (
              <div className="flex flex-wrap items-center gap-2">
                <div className="inline-flex rounded-lg border border-border overflow-hidden">
                  {(
                    [
                      ["video", "Live Motion"],
                      ["live_blend", "Camera Blend"],
                      ["slider", "Compare"],
                    ] as const
                  ).map(([m, lbl]) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setResultView(m)}
                      className={`px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider ${
                        resultView === m ? "bg-primary text-primary-foreground" : "text-muted-foreground"
                      }`}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setFittedResultUrl(null);
                    setCompletedJob(null);
                    setConnectionState(cameraActive ? "camera live" : "standby");
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] hover:border-primary"
                >
                  <RefreshCw className="h-3 w-3" strokeWidth={1.5} />
                  <span>Reset</span>
                </button>
                <button
                  type="button"
                  onClick={() => downloadImageFile(fittedResultUrl, "vestiai-mirror-fitting.jpg")}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-primary bg-primary px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] text-primary-foreground"
                >
                  <Download className="h-3 w-3" strokeWidth={1.5} />
                  <span>Image</span>
                </button>
              </div>
            )}
          </div>

          {fittedResultUrl && capturedFrameUrl ? (
            <div className="space-y-4">
              {resultView === "video" ? (
                <ImageToVideoPlayer
                  jobId={completedJob?.id}
                  personUrl={capturedFrameUrl}
                  resultUrl={fittedResultUrl}
                  maskUrl={completedJob?.result?.mask_url}
                  initialVideoUrl={completedJob?.result?.video_url}
                />
              ) : resultView === "slider" ? (
                <div className="mx-auto max-w-md">
                  <CompareSlider
                    beforeSrc={capturedFrameUrl}
                    afterSrc={fittedResultUrl}
                    beforeLabel="CAPTURED"
                    afterLabel="LEFFA"
                  />
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="relative mx-auto aspect-[3/4] max-w-md overflow-hidden rounded-xl border border-border bg-surface">
                    <video
                      ref={localVideoRef}
                      autoPlay
                      muted
                      playsInline
                      className={`h-full w-full -scale-x-100 object-cover transition-opacity ${
                        cameraActive ? "opacity-100" : "opacity-0 pointer-events-none"
                      }`}
                    />
                    {!cameraActive && (
                      <img src={capturedFrameUrl} alt="Captured" className="absolute inset-0 h-full w-full object-cover" />
                    )}
                    <img
                      src={fittedResultUrl}
                      alt="Blended Leffa Look"
                      style={{ opacity: liveBlendOpacity / 100 }}
                      className="absolute inset-0 h-full w-full object-cover transition-opacity duration-300"
                    />
                  </div>
                  <div className="mx-auto max-w-md flex items-center gap-3">
                    <span className="font-mono text-[10px] uppercase text-muted-foreground">Live Blend</span>
                    <input
                      type="range"
                      min={0}
                      max={100}
                      value={liveBlendOpacity}
                      onChange={(e) => setLiveBlendOpacity(Number(e.target.value))}
                      className="flex-1 accent-accent"
                    />
                    <span className="font-mono text-[10px] text-foreground">{liveBlendOpacity}%</span>
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
                {typeof generationTimeMs === "number" && generationTimeMs > 0 ? (
                  <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
                    Synthesized in {(generationTimeMs / 1000).toFixed(1)}s via franciszzj/Leffa
                  </p>
                ) : (
                  <span />
                )}
                {selectedProduct && (
                  <button
                    type="button"
                    onClick={() =>
                      addToCart({
                        productId: selectedProduct.id,
                        size: selectedProduct.sizes?.[1] || "M",
                        colorName: selectedProduct.colors?.[0]?.name || "Atelier Default",
                        tryonJobId: completedJob?.id,
                      })
                    }
                    className="inline-flex items-center gap-1.5 rounded-lg border border-primary bg-primary px-4 py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-primary-foreground"
                  >
                    <ShoppingBag className="h-3.5 w-3.5" />
                    <span>Add Fitted Piece to Bag</span>
                  </button>
                )}
              </div>
            </div>
          ) : (
            <div className="relative aspect-[4/3] w-full overflow-hidden rounded-xl border border-border bg-surface">
              {/* Keep video element continuously mounted without display:none so stream attaches reliably */}
              <video
                ref={localVideoRef}
                autoPlay
                muted
                playsInline
                className={`h-full w-full -scale-x-100 object-cover transition-opacity duration-300 ${
                  cameraActive ? "opacity-100" : "opacity-0 pointer-events-none"
                }`}
              />

              {/* Torso & Shoulder Silhouette Alignment Guide */}
              {cameraActive && showTorsoGuide && (
                <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                  <svg viewBox="0 0 300 380" className="h-[85%] w-auto opacity-55">
                    <ellipse
                      cx="150"
                      cy="62"
                      rx="32"
                      ry="40"
                      fill="none"
                      stroke="#C6A875"
                      strokeDasharray="6 4"
                      strokeWidth="1.5"
                    />
                    <path
                      d="M78,150 Q150,115 222,150 L236,340 L64,340 Z"
                      fill="none"
                      stroke="#C6A875"
                      strokeDasharray="6 4"
                      strokeWidth="1.5"
                    />
                  </svg>
                </div>
              )}

              {applyingState && (
                <div className="absolute inset-0 flex flex-col items-center justify-center bg-background/80 backdrop-blur-xs">
                  <div className="h-10 w-10 animate-spin rounded-full border-2 border-border border-t-accent" />
                  <p className="mt-4 font-mono text-[11px] uppercase tracking-[0.18em] text-foreground">
                    Synthesizing with Leffa...
                  </p>
                </div>
              )}

              {!cameraActive && (
                <div className="absolute inset-0 flex flex-col items-center justify-center bg-surface/90 p-8 text-center">
                  <Camera className="h-8 w-8 text-accent" strokeWidth={1.25} />
                  <p className="mt-4 font-serif text-2xl font-normal">
                    {connecting ? "Initializing Camera..." : "Live Image-to-Video Mirror"}
                  </p>
                  <p className="mt-2 max-w-md text-xs leading-relaxed text-muted-foreground">
                    Allow camera access when prompted, align inside the Champagne silhouette guide, or upload a snapshot if no webcam is attached.
                  </p>
                </div>
              )}
            </div>
          )}

          {/* Action Bar */}
          <input
            ref={snapshotInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={handleFallbackSnapshotUpload}
          />

          <div className="mt-5 flex flex-wrap items-center gap-3">
            {!cameraActive ? (
              <>
                <button
                  type="button"
                  disabled={connecting}
                  onClick={() => startMirrorCamera()}
                  className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-primary bg-primary px-6 py-3 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent hover:text-accent-foreground disabled:opacity-50"
                >
                  <Camera className="h-4 w-4" strokeWidth={1.5} />
                  <span>{connecting ? "Starting..." : "Start Camera Mirror"}</span>
                </button>
                <button
                  type="button"
                  disabled={applyingState}
                  onClick={() => snapshotInputRef.current?.click()}
                  className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-border bg-card px-5 py-3 text-xs font-medium uppercase tracking-[0.16em] text-foreground transition-colors hover:border-primary disabled:opacity-50"
                >
                  <Upload className="h-4 w-4" strokeWidth={1.5} />
                  <span>Upload Snapshot Instead</span>
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  disabled={applyingState}
                  onClick={captureAndFit}
                  className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-primary bg-primary px-6 py-3 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent hover:text-accent-foreground disabled:opacity-50"
                >
                  <Sparkles className="h-4 w-4" strokeWidth={1.5} />
                  <span>{applyingState ? "Synthesizing..." : "Capture & Animate Look"}</span>
                </button>
                <button
                  type="button"
                  onClick={() => setAutoFitLoop((v) => !v)}
                  className={`inline-flex shrink-0 items-center gap-2 rounded-lg border px-4 py-3 font-mono text-[11px] uppercase tracking-[0.14em] ${
                    autoFitLoop
                      ? "border-accent bg-accent/15 text-foreground"
                      : "border-border bg-card text-foreground"
                  }`}
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${autoFitLoop ? "animate-spin" : ""}`} />
                  <span>{autoFitLoop ? "Auto-Fit On (10s)" : "Auto-Fit Loop"}</span>
                </button>
                <button
                  type="button"
                  onClick={disconnectStream}
                  className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-border bg-card px-5 py-3 text-xs font-medium uppercase tracking-[0.16em] text-foreground hover:border-destructive hover:text-destructive"
                >
                  <CameraOff className="h-4 w-4" strokeWidth={1.5} />
                  <span>Stop Camera</span>
                </button>
              </>
            )}
          </div>
        </div>

        {/* Garment Switcher Sidebar */}
        <div className="lg:col-span-4 rounded-xl border border-border bg-card p-5 flex flex-col justify-between space-y-5">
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
              className="mb-4 flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-border bg-surface/50 py-3 font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground hover:border-primary hover:text-foreground"
            >
              <Upload className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Upload Custom Reference</span>
            </button>

            {customGarmentPreview && (
              <div className="mb-4 rounded-lg border border-accent p-2 bg-surface/40">
                <img
                  src={customGarmentPreview}
                  alt="Custom garment"
                  className="h-36 w-full rounded object-cover"
                />
                <p className="mt-1.5 font-mono text-[10px] uppercase tracking-[0.14em] text-foreground">
                  Custom Reference Active
                </p>
              </div>
            )}

            <div className="mb-2.5 flex items-center justify-between gap-2">
              <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                Select Piece to Try On
              </p>
              <div className="inline-flex rounded-lg border border-border overflow-hidden">
                {(["all", "men", "women"] as const).map((g) => (
                  <button
                    key={g}
                    type="button"
                    onClick={() => setWardrobeGender(g)}
                    className={`px-2 py-0.5 font-mono text-[9px] uppercase tracking-wider ${
                      wardrobeGender === g
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {g}
                  </button>
                ))}
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 max-h-[380px] overflow-y-auto pr-1">
              {catalogue
                .filter((p) => wardrobeGender === "all" || p.gender === wardrobeGender)
                .map((prod) => {
                  const active = selectedProduct?.id === prod.id;
                  return (
                    <button
                      key={prod.id}
                      type="button"
                      onClick={() => handleSelectCatalogueGarment(prod)}
                      className={`group text-left rounded-lg border p-1.5 transition-colors ${
                        active ? "border-accent ring-1 ring-accent" : "border-border hover:border-primary/40"
                      }`}
                    >
                      <div className="aspect-[3/4] overflow-hidden rounded bg-surface">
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
            Camera snapshot synthesis powered by franciszzj/Leffa + interactive runway motion transitions.
          </p>
        </div>
      </div>
    </div>
  );
}
