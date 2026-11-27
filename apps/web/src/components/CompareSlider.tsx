"use client";

import { useRef, useState } from "react";
import { MoveHorizontal } from "lucide-react";

interface CompareSliderProps {
  beforeSrc: string;
  afterSrc: string;
  beforeLabel?: string;
  afterLabel?: string;
  aspectClass?: string;
}

export function CompareSlider({
  beforeSrc,
  afterSrc,
  beforeLabel = "ORIGINAL",
  afterLabel = "TRY-ON",
  aspectClass = "aspect-[3/4]",
}: CompareSliderProps) {
  const [position, setPosition] = useState(52);
  const containerRef = useRef<HTMLDivElement>(null);
  const draggingRef = useRef(false);

  const updateFromClientX = (clientX: number) => {
    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect) return;
    const pct = ((clientX - rect.left) / rect.width) * 100;
    setPosition(Math.min(98, Math.max(2, pct)));
  };

  return (
    <div
      ref={containerRef}
      onPointerDown={(e) => {
        draggingRef.current = true;
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        updateFromClientX(e.clientX);
      }}
      onPointerMove={(e) => {
        if (!draggingRef.current) return;
        updateFromClientX(e.clientX);
      }}
      onPointerUp={() => {
        draggingRef.current = false;
      }}
      onPointerCancel={() => {
        draggingRef.current = false;
      }}
      className={`relative ${aspectClass} w-full select-none overflow-hidden border border-border bg-surface cursor-ew-resize`}
      role="slider"
      aria-label="Before and after comparison"
      aria-valuenow={Math.round(position)}
      aria-valuemin={0}
      aria-valuemax={100}
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") setPosition((p) => Math.max(2, p - 4));
        if (e.key === "ArrowRight") setPosition((p) => Math.min(98, p + 4));
      }}
    >
      {/* After (Full base layer) */}
      <img
        src={afterSrc}
        alt={afterLabel}
        draggable={false}
        className="absolute inset-0 h-full w-full object-cover"
      />

      {/* Before (Clipped overlay) */}
      <div
        className="absolute inset-0 overflow-hidden"
        style={{ clipPath: `inset(0 ${100 - position}% 0 0)` }}
      >
        <img
          src={beforeSrc}
          alt={beforeLabel}
          draggable={false}
          className="h-full w-full object-cover"
        />
      </div>

      {/* Divider Line */}
      <div
        className="pointer-events-none absolute inset-y-0 w-px bg-white/90 shadow-[0_0_8px_rgba(0,0,0,0.35)]"
        style={{ left: `${position}%` }}
      >
        <div className="absolute left-1/2 top-1/2 flex h-9 w-9 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-white/70 bg-black/75 text-white backdrop-blur-sm shadow-md">
          <MoveHorizontal className="h-4 w-4" strokeWidth={1.5} />
        </div>
      </div>

      {/* Labels */}
      <span className="pointer-events-none absolute bottom-3 left-3 border border-white/25 bg-black/60 px-2 py-0.5 font-mono text-[10px] tracking-[0.18em] text-white backdrop-blur-sm">
        {beforeLabel}
      </span>
      <span className="pointer-events-none absolute bottom-3 right-3 border border-white/25 bg-black/60 px-2 py-0.5 font-mono text-[10px] tracking-[0.18em] text-white backdrop-blur-sm">
        {afterLabel}
      </span>
    </div>
  );
}
