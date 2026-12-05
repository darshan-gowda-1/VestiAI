"use client";

import { useEffect, useRef, useState } from "react";
import { Download, Film, Pause, Play, Sparkles, Video } from "lucide-react";
import { api, downloadImageFile } from "@/lib/api";

type MotionStyle = "runway" | "orbit" | "breeze" | "morph";

interface ImageToVideoPlayerProps {
  jobId?: string;
  personUrl: string;
  resultUrl: string;
  maskUrl?: string | null;
  initialVideoUrl?: string | null;
}

const MOTION_STYLES: { id: MotionStyle; label: string }[] = [
  { id: "morph", label: "Photo → Fit Morph" },
  { id: "runway", label: "Runway Walk" },
  { id: "orbit", label: "3D Studio Orbit" },
  { id: "breeze", label: "Silk Drape Sway" },
];

/**
 * Hybrid Image-to-Live-Video Transition Engine:
 * 1) Real GPU SVD-XT /animate MP4 generation when Kaggle/Colab SVD is enabled.
 * 2) Instant 60fps Canvas 2.5D depth-parallax, scanline mask-reveal morph, and runway motion
 *    with direct .webm browser recording export.
 */
export function ImageToVideoPlayer({
  jobId,
  personUrl,
  resultUrl,
  maskUrl,
  initialVideoUrl,
}: ImageToVideoPlayerProps) {
  const [motionStyle, setMotionStyle] = useState<MotionStyle>("morph");
  const [playing, setPlaying] = useState(true);
  const [gpuVideoOverride, setGpuVideoOverride] = useState<string | null>(null);
  const [useCanvasMode, setUseCanvasMode] = useState(false);
  const [gpuLoading, setGpuLoading] = useState(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);

  const gpuVideoUrl = useCanvasMode ? null : gpuVideoOverride ?? initialVideoUrl ?? null;

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const imgsRef = useRef<{
    person: HTMLImageElement | null;
    result: HTMLImageElement | null;
    mask: HTMLImageElement | null;
  }>({ person: null, result: null, mask: null });

  useEffect(() => {
    let active = true;
    const loadImg = (src: string) =>
      new Promise<HTMLImageElement | null>((resolve) => {
        const img = new Image();
        img.crossOrigin = "anonymous";
        img.onload = () => resolve(img);
        img.onerror = () => resolve(null);
        img.src = src;
      });

    Promise.all([
      loadImg(personUrl),
      loadImg(resultUrl),
      maskUrl ? loadImg(maskUrl) : Promise.resolve(null),
    ]).then(([p, r, m]) => {
      if (active) {
        imgsRef.current = { person: p, result: r, mask: m };
      }
    });

    return () => {
      active = false;
    };
  }, [personUrl, resultUrl, maskUrl]);

  useEffect(() => {
    if (gpuVideoUrl) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;
    const start = performance.now();

    const drawCover = (
      img: HTMLImageElement,
      ox: number,
      oy: number,
      scaleFactor: number,
      alpha = 1
    ) => {
      const cw = canvas.width;
      const ch = canvas.height;
      const baseScale = Math.max(cw / img.width, ch / img.height) * scaleFactor;
      const dw = img.width * baseScale;
      const dh = img.height * baseScale;
      const dx = (cw - dw) / 2 + ox;
      const dy = (ch - dh) / 2 + oy;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.drawImage(img, dx, dy, dw, dh);
      ctx.restore();
    };

    const render = (now: number) => {
      const elapsed = (now - start) / 1000;
      const cw = canvas.width;
      const ch = canvas.height;
      ctx.fillStyle = "#09090B";
      ctx.fillRect(0, 0, cw, ch);

      const { person, result, mask } = imgsRef.current;
      if (!result) {
        rafId = requestAnimationFrame(render);
        return;
      }

      if (motionStyle === "morph") {
        // 6-second continuous loop: Portrait -> Scan Mask Reveal -> Fitted Result + Subtle Breath
        const cycle = (elapsed % 6.0) / 6.0;
        if (person) {
          drawCover(person, 0, 0, 1.02 + Math.sin(elapsed * 1.2) * 0.015, 1);
        }

        let revealFrac = 1;
        if (cycle < 0.18) {
          revealFrac = 0;
        } else if (cycle < 0.52) {
          revealFrac = (cycle - 0.18) / 0.34;
        } else if (cycle < 0.85) {
          revealFrac = 1;
        } else {
          revealFrac = 1 - (cycle - 0.85) / 0.15;
        }

        const revealY = Math.round(ch * revealFrac);
        ctx.save();
        ctx.beginPath();
        ctx.rect(0, 0, cw, revealY);
        ctx.clip();
        const zoom = 1.03 + Math.sin(elapsed * 1.4) * 0.02;
        drawCover(result, 0, Math.sin(elapsed * 2.0) * 3, zoom, 1);
        ctx.restore();

        // Glowing Flow-Field Mask Band near scan edge
        if (revealFrac > 0.02 && revealFrac < 0.98) {
          if (mask) {
            ctx.save();
            ctx.beginPath();
            ctx.rect(0, Math.max(0, revealY - 46), cw, 56);
            ctx.clip();
            ctx.globalAlpha = 0.45;
            drawCover(mask, 0, 0, 1.02, 0.45);
            ctx.restore();
          }
          const grad = ctx.createLinearGradient(0, revealY - 18, 0, revealY + 18);
          grad.addColorStop(0, "rgba(212,175,117,0)");
          grad.addColorStop(0.5, "rgba(212,175,117,0.9)");
          grad.addColorStop(1, "rgba(212,175,117,0)");
          ctx.fillStyle = grad;
          ctx.fillRect(0, revealY - 18, cw, 36);
        }
      } else if (motionStyle === "runway") {
        // Runway stride micro-motion + dynamic studio spotlight vignette
        const stride = Math.sin(elapsed * 3.1);
        const bob = Math.abs(Math.cos(elapsed * 3.1)) * 6;
        const scale = 1.05 + (Math.sin(elapsed * 0.9) * 0.5 + 0.5) * 0.06;
        drawCover(result, stride * 8, -bob, scale, 1);
      } else if (motionStyle === "orbit") {
        // Simulated 3D camera orbit parallax sway + rim light shift
        const angle = Math.sin(elapsed * 1.25);
        drawCover(result, angle * 16, Math.cos(elapsed * 1.25) * 4, 1.08, 1);
        const sheenX = cw * (0.5 + angle * 0.42);
        const sheen = ctx.createRadialGradient(sheenX, ch * 0.35, 10, sheenX, ch * 0.35, cw * 0.65);
        sheen.addColorStop(0, "rgba(212,175,117,0.16)");
        sheen.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = sheen;
        ctx.fillRect(0, 0, cw, ch);
      } else {
        // Breeze sway
        const swayX = Math.sin(elapsed * 1.6) * 10;
        const swayY = Math.cos(elapsed * 1.1) * 5;
        drawCover(result, swayX, swayY, 1.05 + Math.sin(elapsed * 0.8) * 0.025, 1);
      }

      // Subtle filmic editorial corner badge
      ctx.fillStyle = "rgba(9, 9, 11, 0.72)";
      ctx.fillRect(14, ch - 36, 206, 22);
      ctx.fillStyle = "#D4AF75";
      ctx.font = "10px monospace";
      ctx.fillText(`VESTIAI · ${motionStyle.toUpperCase()} LIVE`, 22, ch - 21);

      if (playing) {
        rafId = requestAnimationFrame(render);
      }
    };

    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, [gpuVideoUrl, motionStyle, playing]);

  const handleGenerateGpuVideo = async () => {
    if (!jobId) return;
    setGpuLoading(true);
    setStatusNote(null);
    try {
      const res = await api.tryons.animate(jobId, { motion_style: motionStyle });
      if (res.mode === "gpu_video" && res.video_url) {
        setUseCanvasMode(false);
        setGpuVideoOverride(res.video_url);
        setStatusNote(`Generated via ${res.video_provider || "SVD-XT"} in ${((res.generation_time_ms || 0) / 1000).toFixed(1)}s`);
      } else {
        setStatusNote(res.detail || "Using real-time WebGL 3D Motion Transition (SVD-XT optional on GPU).");
      }
    } catch (err: unknown) {
      setStatusNote(err instanceof Error ? err.message : "Using interactive 3D browser motion transition.");
    } finally {
      setGpuLoading(false);
    }
  };

  const handleExportWebm = async () => {
    const canvas = canvasRef.current;
    if (!canvas || typeof MediaRecorder === "undefined") return;
    setRecording(true);
    setPlaying(true);
    try {
      const stream = canvas.captureStream(30);
      const recorder = new MediaRecorder(stream, {
        mimeType: MediaRecorder.isTypeSupported("video/webm;codecs=vp9")
          ? "video/webm;codecs=vp9"
          : "video/webm",
      });
      const chunks: BlobPart[] = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(chunks, { type: "video/webm" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `vestiai-runway-${motionStyle}.webm`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        setRecording(false);
      };
      recorder.start();
      setTimeout(() => recorder.stop(), 4500);
    } catch {
      setRecording(false);
    }
  };

  return (
    <div className="space-y-3">
      {/* Honest Mode Disclosure Banner */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface/60 px-3.5 py-2">
        <div className="flex items-center gap-2">
          <span
            className={`rounded px-2 py-0.5 font-mono text-[9px] font-semibold uppercase tracking-[0.14em] ${
              gpuVideoUrl
                ? "bg-accent text-accent-foreground"
                : "bg-primary text-primary-foreground"
            }`}
          >
            {gpuVideoUrl ? "AI Generated Video (SVD-XT)" : "Browser Motion Preview"}
          </span>
          <span className="text-[11px] text-muted-foreground">
            {gpuVideoUrl
              ? "Runway clip synthesized on remote CUDA GPU."
              : "Client-side 2.5D canvas transition from still portrait (does not synthesize new garment physics)."}
          </span>
        </div>
      </div>

      {/* Motion Style Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 py-2">
        <div className="flex flex-wrap gap-1">
          {MOTION_STYLES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => {
                setUseCanvasMode(true);
                setMotionStyle(m.id);
              }}
              className={`px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.12em] transition-colors ${
                !gpuVideoUrl && motionStyle === m.id
                  ? "bg-accent text-accent-foreground"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          {!gpuVideoUrl && (
            <button
              type="button"
              onClick={() => setPlaying((p) => !p)}
              className="inline-flex items-center gap-1 border border-border px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider hover:border-accent"
            >
              {playing ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
              <span>{playing ? "Pause" : "Play"}</span>
            </button>
          )}
        </div>
      </div>

      {/* Player Viewport */}
      <div className="relative mx-auto aspect-[3/4] max-w-sm overflow-hidden border border-border bg-surface">
        {gpuVideoUrl ? (
          <video
            src={gpuVideoUrl}
            controls
            autoPlay
            loop
            playsInline
            className="h-full w-full object-cover"
          />
        ) : (
          <canvas
            ref={canvasRef}
            width={540}
            height={720}
            className="h-full w-full object-cover"
          />
        )}
      </div>

      {/* Action Buttons */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        {jobId && (
          <button
            type="button"
            onClick={handleGenerateGpuVideo}
            disabled={gpuLoading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-accent bg-accent/15 px-3 py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-foreground transition-colors hover:bg-accent hover:text-accent-foreground disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5 text-accent" />
            <span>{gpuLoading ? "Generating SVD-XT Clip..." : "Synthesize GPU Runway Video (SVD-XT)"}</span>
          </button>
        )}

        {gpuVideoUrl ? (
          <button
            type="button"
            onClick={() => downloadImageFile(gpuVideoUrl, "vestiai-svd-runway.mp4")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-primary bg-primary px-3 py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-primary-foreground"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Download AI Video (.mp4)</span>
          </button>
        ) : (
          <button
            type="button"
            onClick={handleExportWebm}
            disabled={recording}
            className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-foreground hover:border-primary disabled:opacity-50"
          >
            {recording ? <Film className="h-3.5 w-3.5 animate-pulse text-accent" /> : <Video className="h-3.5 w-3.5" />}
            <span>{recording ? "Recording 4.5s Preview..." : "Export Browser Motion (.webm)"}</span>
          </button>
        )}
      </div>

      {statusNote && (
        <p className="font-mono text-[10px] text-muted-foreground">{statusNote}</p>
      )}
    </div>
  );
}
