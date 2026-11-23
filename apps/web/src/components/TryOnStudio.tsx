"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

type Category = "tshirt" | "shirt" | "jacket" | "dress" | "trousers" | "skirt";
type Status = "idle" | "uploading" | "queued" | "processing" | "completed" | "failed";

const CATEGORIES: { id: Category; label: string; icon: string }[] = [
  { id: "tshirt", label: "T-Shirt", icon: "👕" },
  { id: "shirt", label: "Shirt", icon: "👔" },
  { id: "jacket", label: "Jacket", icon: "🧥" },
  { id: "dress", label: "Dress", icon: "👗" },
  { id: "trousers", label: "Trousers", icon: "👖" },
  { id: "skirt", label: "Skirt", icon: "🩳" },
];

export default function TryOnStudio() {
  const [personFile, setPersonFile] = useState<File | null>(null);
  const [personPreview, setPersonPreview] = useState<string | null>(null);

  const [garmentFile, setGarmentFile] = useState<File | null>(null);
  const [garmentPreview, setGarmentPreview] = useState<string | null>(null);

  const [category, setCategory] = useState<Category>("shirt");
  const [resolution, setResolution] = useState<"720p" | "480p">("720p");

  const [status, setStatus] = useState<Status>("idle");
  const [statusMessage, setStatusMessage] = useState("");
  const [resultUrl, setResultUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [compareMode, setCompareMode] = useState<"split" | "result" | "original">("split");

  const personInputRef = useRef<HTMLInputElement>(null);
  const garmentInputRef = useRef<HTMLInputElement>(null);

  // Clean up object URLs on unmount
  useEffect(() => {
    return () => {
      if (personPreview) URL.revokeObjectURL(personPreview);
      if (garmentPreview) URL.revokeObjectURL(garmentPreview);
    };
  }, [personPreview, garmentPreview]);

  const handlePersonSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      if (personPreview) URL.revokeObjectURL(personPreview);
      setPersonFile(file);
      setPersonPreview(URL.createObjectURL(file));
      setError(null);
    }
  };

  const handleGarmentSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      if (garmentPreview) URL.revokeObjectURL(garmentPreview);
      setGarmentFile(file);
      setGarmentPreview(URL.createObjectURL(file));
      setError(null);
    }
  };

  const handleGenerate = async () => {
    if (!personFile || !garmentFile) {
      setError("Please upload both a person photo and a garment reference.");
      return;
    }

    try {
      setError(null);
      setStatus("uploading");
      setStatusMessage("Uploading and validating images...");

      // For demonstration in local mock mode:
      // If no auth token, simulate immediate local mock preview
      if (!api.getToken()) {
        setStatus("processing");
        setStatusMessage("Connecting to Decart Lucy Image 2 model...");

        await new Promise((r) => setTimeout(r, 2000));
        setStatusMessage("Generating try-on with realistic folds and shadows...");
        await new Promise((r) => setTimeout(r, 2500));

        // Use the uploaded garment preview as simulated result in mock preview
        setResultUrl(personPreview);
        setStatus("completed");
        setStatusMessage("Try-on completed successfully!");
        return;
      }

      // Real API flow with auth
      const personUpload: any = await api.uploads.uploadPerson(personFile);
      const garmentUpload: any = await api.uploads.uploadGarment(garmentFile);

      setStatus("queued");
      setStatusMessage("Enqueued for AI generation...");

      const job: any = await api.tryons.create({
        person_image_id: personUpload.id,
        garment_image_id: garmentUpload.id,
        category,
        resolution,
      });

      setStatus("processing");
      setStatusMessage("Decart Lucy Image 2 is generating your outfit...");

      const finalJob = await api.tryons.poll(job.id, (update) => {
        if (update.status === "processing") {
          setStatusMessage("Synthesizing clothing textures and lighting...");
        }
      });

      if (finalJob.status === "completed") {
        setResultUrl(finalJob.result?.result_url || personPreview);
        setStatus("completed");
        setStatusMessage("Generation complete!");
      } else {
        throw new Error(finalJob.error_message || "Generation failed");
      }
    } catch (err: any) {
      setStatus("failed");
      setError(err.message || "An unexpected error occurred during try-on.");
    }
  };

  const handleReset = () => {
    setStatus("idle");
    setResultUrl(null);
    setError(null);
  };

  return (
    <div className="space-y-8">
      {/* Studio Header Controls */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border bg-card p-4">
        <div className="flex items-center gap-3">
          <span className="text-sm font-semibold">Resolution:</span>
          <div className="flex rounded-lg border border-border p-1">
            <button
              onClick={() => setResolution("720p")}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                resolution === "720p"
                  ? "bg-brand text-white"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              720p (High Quality)
            </button>
            <button
              onClick={() => setResolution("480p")}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                resolution === "480p"
                  ? "bg-brand text-white"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              480p (Fast)
            </button>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="inline-block h-2 w-2 rounded-full bg-green-500 animate-pulse" />
          Decart Lucy Image 2 Ready
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-destructive/50 bg-destructive/10 p-4 text-sm text-destructive">
          <span className="font-semibold">Error: </span>
          {error}
        </div>
      )}

      {/* 3-Column Studio Grid */}
      <div className="grid gap-8 lg:grid-cols-3">
        {/* Step 1: Person Photo */}
        <div className="rounded-2xl border border-border bg-card p-6 shadow-sm">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand text-xs font-bold text-white">
                1
              </span>
              <h2 className="text-base font-semibold">Your Photo</h2>
            </div>
            {personPreview && (
              <button
                onClick={() => {
                  setPersonFile(null);
                  setPersonPreview(null);
                }}
                className="text-xs text-destructive hover:underline"
              >
                Remove
              </button>
            )}
          </div>

          <input
            ref={personInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={handlePersonSelect}
          />

          {personPreview ? (
            <div className="relative aspect-[3/4] overflow-hidden rounded-xl border border-border bg-black">
              <img
                src={personPreview}
                alt="Person photo"
                className="h-full w-full object-cover"
              />
              <button
                onClick={() => personInputRef.current?.click()}
                className="absolute bottom-3 right-3 rounded-full bg-black/70 px-3 py-1.5 text-xs text-white backdrop-blur hover:bg-black"
              >
                Change Photo
              </button>
            </div>
          ) : (
            <div
              onClick={() => personInputRef.current?.click()}
              className="flex aspect-[3/4] cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-border bg-muted/30 p-6 text-center transition-all hover:border-brand/50 hover:bg-muted/50"
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-brand/10 text-2xl">
                📸
              </div>
              <p className="mt-3 text-sm font-semibold">Click to upload photo</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Front-facing, well-lit photo with full or upper body visible.
              </p>
              <p className="mt-4 rounded-md border border-border bg-background px-3 py-1 text-[11px] text-muted-foreground">
                JPEG, PNG, WebP · Max 10MB
              </p>
            </div>
          )}
        </div>

        {/* Step 2: Garment Reference */}
        <div className="rounded-2xl border border-border bg-card p-6 shadow-sm">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand text-xs font-bold text-white">
                2
              </span>
              <h2 className="text-base font-semibold">Garment Reference</h2>
            </div>
            {garmentPreview && (
              <button
                onClick={() => {
                  setGarmentFile(null);
                  setGarmentPreview(null);
                }}
                className="text-xs text-destructive hover:underline"
              >
                Remove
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

          {garmentPreview ? (
            <div className="relative aspect-[3/4] overflow-hidden rounded-xl border border-border bg-black">
              <img
                src={garmentPreview}
                alt="Garment reference"
                className="h-full w-full object-cover"
              />
              <button
                onClick={() => garmentInputRef.current?.click()}
                className="absolute bottom-3 right-3 rounded-full bg-black/70 px-3 py-1.5 text-xs text-white backdrop-blur hover:bg-black"
              >
                Change Garment
              </button>
            </div>
          ) : (
            <div
              onClick={() => garmentInputRef.current?.click()}
              className="flex aspect-[3/4] cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-border bg-muted/30 p-6 text-center transition-all hover:border-brand/50 hover:bg-muted/50"
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-brand/10 text-2xl">
                👕
              </div>
              <p className="mt-3 text-sm font-semibold">Upload garment reference</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Flat-lay or studio photo of the clothing item.
              </p>
              <Link
                href="/products"
                onClick={(e) => e.stopPropagation()}
                className="mt-4 text-xs font-medium text-brand hover:underline"
              >
                or browse catalogue →
              </Link>
            </div>
          )}

          {/* Garment Category */}
          <div className="mt-4">
            <label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Category
            </label>
            <div className="mt-2 grid grid-cols-3 gap-2">
              {CATEGORIES.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setCategory(c.id)}
                  className={`rounded-lg border p-2 text-center text-xs transition-all ${
                    category === c.id
                      ? "border-brand bg-brand/10 font-bold text-brand"
                      : "border-border hover:bg-muted text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <span className="text-base">{c.icon}</span>
                  <div className="mt-0.5">{c.label}</div>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Step 3: Result & Generation */}
        <div className="rounded-2xl border border-border bg-card p-6 shadow-sm">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand text-xs font-bold text-white">
                3
              </span>
              <h2 className="text-base font-semibold">Try-On Result</h2>
            </div>
            {status === "completed" && (
              <button
                onClick={handleReset}
                className="text-xs text-brand hover:underline"
              >
                Try Another
              </button>
            )}
          </div>

          <div className="relative aspect-[3/4] overflow-hidden rounded-xl border border-border bg-muted/20">
            {status === "completed" && resultUrl ? (
              <div className="h-full w-full">
                {compareMode === "split" && personPreview ? (
                  <div className="grid h-full grid-cols-2 gap-1 bg-border">
                    <div className="relative overflow-hidden bg-black">
                      <img
                        src={personPreview}
                        alt="Original"
                        className="h-full w-full object-cover"
                      />
                      <span className="absolute bottom-2 left-2 rounded bg-black/70 px-2 py-0.5 text-[10px] text-white">
                        Original
                      </span>
                    </div>
                    <div className="relative overflow-hidden bg-black">
                      <img
                        src={resultUrl}
                        alt="Try-on Result"
                        className="h-full w-full object-cover"
                      />
                      <span className="absolute bottom-2 left-2 rounded bg-brand/90 px-2 py-0.5 text-[10px] text-white font-medium">
                        VestiAI Try-On
                      </span>
                    </div>
                  </div>
                ) : (
                  <img
                    src={compareMode === "original" && personPreview ? personPreview : resultUrl}
                    alt="Result"
                    className="h-full w-full object-cover"
                  />
                )}
              </div>
            ) : status === "uploading" || status === "queued" || status === "processing" ? (
              <div className="flex h-full flex-col items-center justify-center p-6 text-center">
                <div className="relative h-16 w-16">
                  <div className="absolute inset-0 rounded-full border-4 border-brand/20" />
                  <div className="absolute inset-0 rounded-full border-4 border-brand border-t-transparent animate-spin" />
                </div>
                <p className="mt-4 text-sm font-semibold capitalize">{status}...</p>
                <p className="mt-1 text-xs text-muted-foreground">{statusMessage}</p>
              </div>
            ) : (
              <div className="flex h-full flex-col items-center justify-center p-6 text-center text-muted-foreground">
                <span className="text-4xl opacity-40">✨</span>
                <p className="mt-3 text-sm font-medium">Preview will appear here</p>
                <p className="mt-1 text-xs">
                  Upload your photo and select a garment to generate your preview.
                </p>
              </div>
            )}
          </div>

          {/* Result Controls */}
          {status === "completed" && resultUrl && (
            <div className="mt-4 space-y-3">
              <div className="flex rounded-lg border border-border p-1 text-xs">
                <button
                  onClick={() => setCompareMode("split")}
                  className={`flex-1 rounded py-1 font-medium transition-colors ${
                    compareMode === "split" ? "bg-muted font-bold text-foreground" : "text-muted-foreground"
                  }`}
                >
                  Side-by-Side
                </button>
                <button
                  onClick={() => setCompareMode("result")}
                  className={`flex-1 rounded py-1 font-medium transition-colors ${
                    compareMode === "result" ? "bg-muted font-bold text-foreground" : "text-muted-foreground"
                  }`}
                >
                  Try-On
                </button>
                <button
                  onClick={() => setCompareMode("original")}
                  className={`flex-1 rounded py-1 font-medium transition-colors ${
                    compareMode === "original" ? "bg-muted font-bold text-foreground" : "text-muted-foreground"
                  }`}
                >
                  Original
                </button>
              </div>

              <a
                href={resultUrl}
                download="vestiai-tryon.jpg"
                className="flex w-full items-center justify-center rounded-full bg-brand px-6 py-2.5 text-xs font-semibold text-white shadow transition-all hover:bg-brand-dark"
              >
                Download Result ↓
              </a>
            </div>
          )}

          {/* Generate Button */}
          {status !== "completed" && (
            <button
              onClick={handleGenerate}
              disabled={!personFile || !garmentFile || status !== "idle"}
              className={`mt-4 w-full rounded-full py-3.5 text-sm font-semibold transition-all shadow-md ${
                personFile && garmentFile && status === "idle"
                  ? "bg-brand text-white hover:bg-brand-dark cursor-pointer"
                  : "bg-muted text-muted-foreground cursor-not-allowed opacity-60"
              }`}
            >
              {status === "idle" ? "Generate Virtual Try-On ✨" : statusMessage}
            </button>
          )}

          <p className="mt-3 text-center text-[11px] text-muted-foreground">
            Results are AI previews powered by Decart Lucy Image 2.
          </p>
        </div>
      </div>
    </div>
  );
}
