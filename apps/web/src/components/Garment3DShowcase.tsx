"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { Rotate3D } from "lucide-react";

interface Garment3DShowcaseProps {
  imageUrl: string;
  title: string;
  subtitle?: string;
}

/**
 * Interactive 3D Three.js Lookbook Stage.
 * Maps a high-resolution studio garment onto a 3D bevelled gallery plinth with
 * Champagne Gold metallic framing, dynamic studio spotlights, and drag-to-orbit rotation.
 */
export function Garment3DShowcase({ imageUrl, title, subtitle }: Garment3DShowcaseProps) {
  const mountRef = useRef<HTMLDivElement>(null);
  const [autoSpin, setAutoSpin] = useState(true);
  const autoSpinRef = useRef(true);

  useEffect(() => {
    autoSpinRef.current = autoSpin;
  }, [autoSpin]);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    } catch {
      return;
    }

    const w = mount.clientWidth || 420;
    const h = mount.clientHeight || 520;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    mount.innerHTML = "";
    mount.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, w / h, 0.1, 50);
    camera.position.set(0, 0.15, 4.6);

    const group = new THREE.Group();
    scene.add(group);

    const textureLoader = new THREE.TextureLoader();
    const frontTex = textureLoader.load(imageUrl);
    frontTex.colorSpace = THREE.SRGBColorSpace;

    // Gallery Slab Geometry
    const cardGeo = new THREE.BoxGeometry(2.15, 2.85, 0.08);
    const frameMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color("#C6A875"),
      metalness: 0.78,
      roughness: 0.28,
    });
    const backMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color("#151515"),
      metalness: 0.45,
      roughness: 0.55,
    });
    const frontMat = new THREE.MeshStandardMaterial({
      map: frontTex,
      roughness: 0.42,
      metalness: 0.08,
    });

    // Box faces: +x, -x, +y, -y, +z (front), -z (back)
    const cardMesh = new THREE.Mesh(cardGeo, [
      frameMat,
      frameMat,
      frameMat,
      frameMat,
      frontMat,
      backMat,
    ]);
    group.add(cardMesh);

    // Floating Champagne Halo Rings around garment
    const ringGeo = new THREE.TorusGeometry(1.75, 0.012, 16, 120);
    const ringMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color("#B7A99A"),
      metalness: 0.75,
      roughness: 0.28,
      transparent: true,
      opacity: 0.5,
    });
    const ring1 = new THREE.Mesh(ringGeo, ringMat);
    ring1.rotation.x = Math.PI / 2.4;
    ring1.rotation.y = 0.25;
    group.add(ring1);

    const ring2 = new THREE.Mesh(ringGeo, ringMat);
    ring2.scale.setScalar(1.12);
    ring2.rotation.x = -Math.PI / 2.8;
    ring2.rotation.y = -0.3;
    group.add(ring2);

    // Studio Lighting
    scene.add(new THREE.AmbientLight("#ffffff", 1.35));
    const spotA = new THREE.DirectionalLight("#FFE7BD", 2.0);
    spotA.position.set(3, 4, 4);
    scene.add(spotA);
    const spotB = new THREE.DirectionalLight("#88A2FF", 0.7);
    spotB.position.set(-4, -2, 2);
    scene.add(spotB);

    let dragging = false;
    let prevX = 0;
    let prevY = 0;
    let targetRotY = 0.18;
    let targetRotX = 0.04;

    const onDown = (e: PointerEvent) => {
      dragging = true;
      prevX = e.clientX;
      prevY = e.clientY;
    };
    const onMove = (e: PointerEvent) => {
      if (!dragging) return;
      targetRotY += (e.clientX - prevX) * 0.01;
      targetRotX = Math.max(-0.45, Math.min(0.45, targetRotX + (e.clientY - prevY) * 0.006));
      prevX = e.clientX;
      prevY = e.clientY;
    };
    const onUp = () => {
      dragging = false;
    };

    const el = renderer.domElement;
    el.style.cursor = "grab";
    el.addEventListener("pointerdown", onDown);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);

    const onResize = () => {
      if (!mount || !renderer) return;
      const nw = mount.clientWidth || 420;
      const nh = mount.clientHeight || 520;
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener("resize", onResize);

    let rafId = 0;
    const clock = new THREE.Clock();

    const animate = () => {
      const t = clock.getElapsedTime();
      if (!dragging && autoSpinRef.current) {
        targetRotY = Math.sin(t * 0.35) * 0.32;
      }
      group.rotation.y += (targetRotY - group.rotation.y) * 0.055;
      group.rotation.x += (targetRotX - group.rotation.x) * 0.055;
      group.position.y = Math.sin(t * 0.75) * 0.035;
      ring1.rotation.z = t * 0.14;
      ring2.rotation.z = -t * 0.1;

      renderer?.render(scene, camera);
      rafId = requestAnimationFrame(animate);
    };
    animate();

    return () => {
      cancelAnimationFrame(rafId);
      el.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("resize", onResize);
      cardGeo.dispose();
      ringGeo.dispose();
      frontTex.dispose();
      frontMat.dispose();
      frameMat.dispose();
      backMat.dispose();
      ringMat.dispose();
      renderer?.dispose();
      if (el.parentNode === mount) mount.removeChild(el);
    };
  }, [imageUrl]);

  return (
    <div className="relative overflow-hidden rounded-xl border border-border bg-gradient-to-b from-surface/80 via-card to-surface/50">
      <div className="absolute left-4 top-4 z-10 flex items-center gap-2 rounded-lg border border-border/80 bg-background/80 px-3 py-1.5 backdrop-blur-md">
        <Rotate3D className="h-3.5 w-3.5 text-accent" strokeWidth={1.5} />
        <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-foreground">
          Interactive 3D Stage · Drag to Orbit
        </span>
      </div>

      <button
        type="button"
        onClick={() => setAutoSpin((s) => !s)}
        className="absolute right-4 top-4 z-10 rounded-lg border border-border/80 bg-background/80 px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground backdrop-blur-md transition-colors hover:border-accent hover:text-foreground"
      >
        {autoSpin ? "Pause Orbit" : "Auto Orbit"}
      </button>

      <div ref={mountRef} className="h-[420px] w-full sm:h-[480px]" />

      <div className="flex items-center justify-between border-t border-border bg-card/80 px-5 py-3 backdrop-blur-xs">
        <div>
          <p className="font-serif text-base font-medium text-foreground">{title}</p>
          {subtitle && (
            <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
              {subtitle}
            </p>
          )}
        </div>
        <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-accent">
          WebGL 60FPS
        </span>
      </div>
    </div>
  );
}
