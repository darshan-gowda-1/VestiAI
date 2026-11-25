"use client";

import { useEffect, useRef, useState } from "react";
import { createDecartClient, models, type RealTimeClient } from "@decartai/sdk";
import {
  AlertCircle,
  Camera,
  CameraOff,
  Download,
  Mic,
  MicOff,
  Send,
  Upload,
  Zap,
} from "lucide-react";
import { api, ProductItem, SystemStatus } from "@/lib/api";

type RealtimeModelId = "lucy-2.6" | "lucy-vton-3.6";

const DEFAULT_PROMPT =
  "Change the person's outfit to the selected garment while preserving their face, body posture, and room background.";

export default function LiveMirror() {
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [catalogue, setCatalogue] = useState<ProductItem[]>([]);

  const [modelId, setModelId] = useState<RealtimeModelId>("lucy-2.6");
  const [fastMode, setFastMode] = useState(false);
  const [includeAudio, setIncludeAudio] = useState(false);
  const [enhancePrompt, setEnhancePrompt] = useState(true);

  const [connected, setConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [connectionState, setConnectionState] = useState<string>("disconnected");
  const [error, setError] = useState<string | null>(null);

  const [prompt, setPrompt] = useState(DEFAULT_PROMPT);
  const [selectedProduct, setSelectedProduct] = useState<ProductItem | null>(null);
  const [customGarmentFile, setCustomGarmentFile] = useState<File | null>(null);
  const [customGarmentPreview, setCustomGarmentPreview] = useState<string | null>(null);
  const [applyingState, setApplyingState] = useState(false);
  const [showSelfPreview, setShowSelfPreview] = useState(true);

  const localVideoRef = useRef<HTMLVideoElement>(null);
  const remoteVideoRef = useRef<HTMLVideoElement>(null);
  const localStreamRef = useRef<MediaStream | null>(null);
  const realtimeClientRef = useRef<RealTimeClient | null>(null);
  const garmentInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.system.status().then(setSystemStatus).catch(() => null);
    api.products.list().then(setCatalogue).catch(() => null);

    return () => {
      disconnectStream();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    return () => {
      if (customGarmentPreview) URL.revokeObjectURL(customGarmentPreview);
    };
  }, [customGarmentPreview]);

  const disconnectStream = () => {
    if (realtimeClientRef.current) {
      try {
        realtimeClientRef.current.disconnect();
      } catch {
        // ignore disconnect errors
      }
      realtimeClientRef.current = null;
    }
    if (localStreamRef.current) {
      localStreamRef.current.getTracks().forEach((t) => t.stop());
      localStreamRef.current = null;
    }
    if (localVideoRef.current) localVideoRef.current.srcObject = null;
    if (remoteVideoRef.current) remoteVideoRef.current.srcObject = null;
    setConnected(false);
    setConnecting(false);
    setConnectionState("disconnected");
  };

  const resolveActiveGarmentInput = async (): Promise<Blob | File | undefined> => {
    if (customGarmentFile) return customGarmentFile;
    if (selectedProduct?.images[0]?.url) {
      const res = await fetch(selectedProduct.images[0].url);
      return await res.blob();
    }
    return undefined;
  };

  const connectStream = async () => {
    setError(null);
    setConnecting(true);

    try {
      const model = models.realtime(modelId);

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: includeAudio,
        video: {
          frameRate: model.fps,
          width: model.width,
          height: model.height,
        },
      });

      localStreamRef.current = stream;
      if (localVideoRef.current) {
        localVideoRef.current.srcObject = stream;
      }

      const client = createDecartClient({
        apiKeyProvider: async () => {
          const res = await fetch("/api/realtime-token", { method: "POST" });
          const data = await res.json();
          if (!res.ok || !data.apiKey) {
            throw new Error(data.error || "Unable to fetch realtime client token");
          }
          return data.apiKey;
        },
      });

      const initialImage = await resolveActiveGarmentInput();

      const realtimeClient = await client.realtime.connect(stream, {
        model,
        mirror: "auto",
        ...(fastMode ? { speed: "fast" as const } : {}),
        initialState: {
          prompt: { text: prompt, enhance: enhancePrompt },
          ...(initialImage ? { image: initialImage } : {}),
        },
        onRemoteStream: (editedStream) => {
          if (remoteVideoRef.current) {
            remoteVideoRef.current.srcObject = editedStream;
          }
        },
        onConnectionChange: (state) => {
          setConnectionState(state);
          if (state === "connected") {
            setConnected(true);
            setConnecting(false);
          } else if (state === "disconnected") {
            setConnected(false);
          }
        },
      });

      realtimeClientRef.current = realtimeClient;
      setConnected(true);
    } catch (err: any) {
      disconnectStream();
      setError(err?.message || "Could not start live fitting session.");
    } finally {
      setConnecting(false);
    }
  };

  const applyUpdate = async (nextPrompt: string, garmentImage?: Blob | File) => {
    const rt = realtimeClientRef.current;
    if (!rt) return;
    setApplyingState(true);
    setError(null);
    try {
      const img = garmentImage ?? (await resolveActiveGarmentInput());
      if (img) {
        await rt.set({
          prompt: nextPrompt,
          enhance: enhancePrompt,
          image: img,
        });
      } else {
        await rt.setPrompt(nextPrompt, { enhance: enhancePrompt });
      }
    } catch (err: any) {
      setError(err?.message || "Failed to update live garment state");
    } finally {
      setApplyingState(false);
    }
  };

  const handleSelectCatalogueGarment = async (prod: ProductItem) => {
    setSelectedProduct(prod);
    setCustomGarmentFile(null);
    if (customGarmentPreview) {
      URL.revokeObjectURL(customGarmentPreview);
      setCustomGarmentPreview(null);
    }
    const nextPrompt = `Dress the person in ${prod.name}${
      prod.description ? ` (${prod.description})` : ""
    }. Preserve the person's face, hairstyle, posture, and room background.`;
    setPrompt(nextPrompt);

    if (connected && prod.images[0]?.url) {
      const res = await fetch(prod.images[0].url);
      const blob = await res.blob();
      await applyUpdate(nextPrompt, blob);
    }
  };

  const handleCustomGarmentUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (customGarmentPreview) URL.revokeObjectURL(customGarmentPreview);
    setSelectedProduct(null);
    setCustomGarmentFile(file);
    setCustomGarmentPreview(URL.createObjectURL(file));

    const nextPrompt =
      "Replace the person's current outfit with the garment shown in the reference image while preserving their face, posture, and background.";
    setPrompt(nextPrompt);

    if (connected) {
      await applyUpdate(nextPrompt, file);
    }
  };

  const handleSnapshot = () => {
    const video = remoteVideoRef.current;
    if (!video || !video.videoWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.95);
    const a = document.createElement("a");
    a.href = dataUrl;
    a.download = `vestiai-live-${Date.now()}.jpg`;
    a.click();
  };

  return (
    <div className="space-y-6">
      {/* Control Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border border-border bg-card px-5 py-3.5">
        <div className="flex flex-wrap items-center gap-5">
          <div className="flex items-center gap-2">
            <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
              Model
            </span>
            <div className="inline-flex border border-border">
              {(["lucy-2.6", "lucy-vton-3.6"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  disabled={connected || connecting}
                  onClick={() => setModelId(m)}
                  className={`px-3 py-1 font-mono text-[11px] transition-colors disabled:opacity-60 ${
                    modelId === m
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            disabled={connected || connecting}
            onClick={() => setFastMode((v) => !v)}
            className={`inline-flex items-center gap-1.5 border px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] transition-colors disabled:opacity-60 ${
              fastMode
                ? "border-accent bg-accent text-accent-foreground"
                : "border-border text-muted-foreground hover:text-foreground"
            }`}
          >
            <Zap className="h-3 w-3" strokeWidth={1.5} />
            <span>Fast Mode</span>
          </button>

          <button
            type="button"
            disabled={connected || connecting}
            onClick={() => setIncludeAudio((v) => !v)}
            className={`inline-flex items-center gap-1.5 border px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] transition-colors disabled:opacity-60 ${
              includeAudio
                ? "border-primary bg-primary text-primary-foreground"
                : "border-border text-muted-foreground hover:text-foreground"
            }`}
          >
            {includeAudio ? (
              <Mic className="h-3 w-3" strokeWidth={1.5} />
            ) : (
              <MicOff className="h-3 w-3" strokeWidth={1.5} />
            )}
            <span>Audio {includeAudio ? "On" : "Off"}</span>
          </button>
        </div>

        <div className="flex items-center gap-2 font-mono text-[11px]">
          <span
            className={`h-2 w-2 rounded-full ${
              connected
                ? "bg-emerald-600 animate-pulse"
                : connecting
                ? "bg-amber-500 animate-pulse"
                : "bg-muted-foreground/40"
            }`}
          />
          <span className="uppercase tracking-[0.14em] text-muted-foreground">
            {connectionState}
          </span>
        </div>
      </div>

      {/* Missing DECART_API_KEY Notice */}
      {systemStatus && !systemStatus.decart_configured && (
        <div className="flex items-start gap-3 border border-accent/40 bg-surface px-5 py-4 text-xs">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-accent" strokeWidth={1.5} />
          <div className="space-y-1">
            <p className="font-medium text-foreground">
              Decart API Key Required for Live Mirror
            </p>
            <p className="text-muted-foreground leading-relaxed">
              Add <code className="border border-border bg-card px-1.5 py-0.5 font-mono text-[11px]">DECART_API_KEY=your_key</code> to your root{" "}
              <code className="font-mono">.env</code> file so <code className="font-mono">/api/realtime-token</code> can mint short-lived WebRTC tokens for{" "}
              <code className="font-mono">{modelId}</code>.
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

      {/* Main Split Mirror Layout */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Video Mirror Canvas */}
        <div className="lg:col-span-8 border border-border bg-card p-5">
          <div className="mb-4 flex items-center justify-between border-b border-border pb-3">
            <div className="flex items-baseline gap-2.5">
              <span className="font-mono text-xs text-accent">LIVE</span>
              <h2 className="font-serif text-xl font-medium">Mirror Feed</h2>
            </div>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setShowSelfPreview((v) => !v)}
                className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground hover:text-foreground"
              >
                {showSelfPreview ? "Hide Camera PiP" : "Show Camera PiP"}
              </button>
              {connected && (
                <button
                  type="button"
                  onClick={handleSnapshot}
                  className="inline-flex items-center gap-1.5 border border-border px-3 py-1 font-mono text-[10px] uppercase tracking-[0.14em] hover:border-foreground"
                >
                  <Download className="h-3 w-3" strokeWidth={1.5} />
                  <span>Snapshot</span>
                </button>
              )}
            </div>
          </div>

          <div className="relative aspect-video w-full overflow-hidden border border-border bg-surface">
            <video
              id="video-output"
              ref={remoteVideoRef}
              autoPlay
              playsInline
              className="h-full w-full object-cover"
            />

            {!connected && (
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-surface/90 p-8 text-center">
                <Camera className="h-8 w-8 text-muted-foreground" strokeWidth={1.25} />
                <p className="mt-4 font-serif text-2xl font-normal">
                  {connecting ? "Connecting to Decart WebRTC..." : "Real-Time Garment Mirror"}
                </p>
                <p className="mt-2 max-w-md text-xs leading-relaxed text-muted-foreground">
                  Stream your webcam directly through <code className="font-mono">{modelId}</code> using a short-lived token. Select any garment on the right to swap silhouettes live.
                </p>
              </div>
            )}

            {/* Local Self-View PiP */}
            <video
              ref={localVideoRef}
              autoPlay
              muted
              playsInline
              className={`absolute bottom-3 right-3 h-28 w-40 border border-white/30 bg-black object-cover shadow-md transition-opacity ${
                showSelfPreview && (connected || connecting) ? "opacity-100" : "opacity-0 pointer-events-none"
              }`}
            />
          </div>

          {/* Connect / Disconnect + Live Prompt Input */}
          <div className="mt-5 flex flex-col gap-3 sm:flex-row">
            {!connected ? (
              <button
                type="button"
                disabled={connecting}
                onClick={connectStream}
                className="inline-flex shrink-0 items-center justify-center gap-2 border border-primary bg-primary px-6 py-3 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent disabled:opacity-50"
              >
                <Camera className="h-4 w-4" strokeWidth={1.5} />
                <span>{connecting ? "Connecting..." : "Start Live Mirror"}</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={disconnectStream}
                className="inline-flex shrink-0 items-center justify-center gap-2 border border-destructive bg-destructive px-6 py-3 text-xs font-medium uppercase tracking-[0.16em] text-white"
              >
                <CameraOff className="h-4 w-4" strokeWidth={1.5} />
                <span>Disconnect</span>
              </button>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (connected) applyUpdate(prompt);
              }}
              className="flex flex-1 gap-2"
            >
              <input
                type="text"
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Describe outfit change or styling..."
                className="flex-1 border border-border bg-background px-4 py-2.5 text-xs focus:border-foreground focus:outline-none"
              />
              <button
                type="submit"
                disabled={!connected || applyingState}
                className="inline-flex items-center gap-1.5 border border-border px-4 py-2.5 font-mono text-[10px] uppercase tracking-[0.14em] transition-colors hover:border-foreground disabled:opacity-40"
              >
                <Send className="h-3.5 w-3.5" strokeWidth={1.5} />
                <span>{applyingState ? "Updating" : "Apply"}</span>
              </button>
            </form>
          </div>
        </div>

        {/* Garment Switcher Sidebar */}
        <div className="lg:col-span-4 border border-border bg-card p-5 flex flex-col justify-between space-y-5">
          <div>
            <div className="mb-4 flex items-center justify-between border-b border-border pb-3">
              <h2 className="font-serif text-xl font-medium">Live Wardrobe</h2>
              <label className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.12em] text-muted-foreground cursor-pointer">
                <input
                  type="checkbox"
                  checked={enhancePrompt}
                  onChange={(e) => setEnhancePrompt(e.target.checked)}
                />
                <span>Enhance</span>
              </label>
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
              Click to Swap Garment Live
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
            Powered by <code className="font-mono">@decartai/sdk</code> WebRTC streaming. Short-lived tokens expire after 300s and never expose your master key.
          </p>
        </div>
      </div>
    </div>
  );
}
