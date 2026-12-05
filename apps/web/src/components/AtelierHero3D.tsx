"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";

/**
 * Interactive Three.js 3D Silk Wave & Champagne Particle Backdrop.
 * Creates an animated architectural draped-fabric mesh with cursor parallax.
 */
export function AtelierHero3D({ className = "" }: { className?: string }) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: "high-performance" });
    } catch {
      return;
    }

    const width = container.clientWidth || 1200;
    const height = container.clientHeight || 720;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    renderer.setClearColor(0x000000, 0);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
    camera.position.set(0, 1.1, 6.2);

    // Draped 3D Atelier Cloth Ribbon Mesh
    const planeGeo = new THREE.PlaneGeometry(11, 5.8, 68, 34);
    const posAttr = planeGeo.attributes.position;
    const baseY = new Float32Array(posAttr.count);
    const baseZ = new Float32Array(posAttr.count);
    for (let i = 0; i < posAttr.count; i++) {
      baseY[i] = posAttr.getY(i);
      baseZ[i] = posAttr.getZ(i);
    }

    const wireMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color("#C6A875"),
      emissive: new THREE.Color("#B7A99A"),
      emissiveIntensity: 0.22,
      wireframe: true,
      transparent: true,
      opacity: 0.24,
      roughness: 0.4,
      metalness: 0.65,
    });
    const clothMesh = new THREE.Mesh(planeGeo, wireMat);
    clothMesh.rotation.x = -Math.PI / 3.2;
    clothMesh.position.set(1.2, -0.4, -0.8);
    scene.add(clothMesh);

    // Restrained Secondary Taupe Silk Veil
    const veilMat = new THREE.MeshBasicMaterial({
      color: new THREE.Color("#B7A99A"),
      transparent: true,
      opacity: 0.09,
      side: THREE.DoubleSide,
    });
    const veilMesh = new THREE.Mesh(planeGeo, veilMat);
    veilMesh.rotation.copy(clothMesh.rotation);
    veilMesh.position.copy(clothMesh.position);
    scene.add(veilMesh);

    // Atmospheric Champagne Dust Particles
    const particleCount = 140;
    const particleGeo = new THREE.BufferGeometry();
    const particlePos = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
      particlePos[i * 3] = (Math.random() - 0.5) * 14;
      particlePos[i * 3 + 1] = (Math.random() - 0.5) * 7;
      particlePos[i * 3 + 2] = (Math.random() - 0.5) * 5;
    }
    particleGeo.setAttribute("position", new THREE.BufferAttribute(particlePos, 3));
    const particleMat = new THREE.PointsMaterial({
      color: new THREE.Color("#C6A875"),
      size: 0.032,
      transparent: true,
      opacity: 0.48,
    });
    const particles = new THREE.Points(particleGeo, particleMat);
    scene.add(particles);

    const keyLight = new THREE.DirectionalLight("#F7E5C4", 2.1);
    keyLight.position.set(4, 6, 4);
    scene.add(keyLight);
    scene.add(new THREE.AmbientLight("#8A7250", 0.9));

    const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
    const onPointerMove = (e: PointerEvent) => {
      const rect = container.getBoundingClientRect();
      pointer.tx = ((e.clientX - rect.left) / Math.max(rect.width, 1) - 0.5) * 2;
      pointer.ty = ((e.clientY - rect.top) / Math.max(rect.height, 1) - 0.5) * 2;
    };
    window.addEventListener("pointermove", onPointerMove, { passive: true });

    const onResize = () => {
      if (!container || !renderer) return;
      const w = container.clientWidth || 1200;
      const h = container.clientHeight || 720;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener("resize", onResize);

    let rafId = 0;
    const clock = new THREE.Clock();

    const renderFrame = () => {
      const t = prefersReduced ? 0.5 : clock.getElapsedTime() * 0.42;
      pointer.x += (pointer.tx - pointer.x) * 0.035;
      pointer.y += (pointer.ty - pointer.y) * 0.035;

      for (let i = 0; i < posAttr.count; i++) {
        const vx = posAttr.getX(i);
        const vy = baseY[i];
        const wave1 = Math.sin(vx * 0.55 + t) * 0.34;
        const wave2 = Math.cos(vy * 0.72 + t * 0.7) * 0.18;
        const pointerRipple = Math.sin((vx - pointer.x * 2.5) * 0.7) * 0.09;
        posAttr.setZ(i, baseZ[i] + wave1 + wave2 + pointerRipple);
      }
      posAttr.needsUpdate = true;
      planeGeo.computeVertexNormals();

      clothMesh.rotation.z = pointer.x * 0.08 + Math.sin(t * 0.25) * 0.04;
      veilMesh.rotation.z = clothMesh.rotation.z;
      particles.rotation.y = t * 0.04 + pointer.x * 0.06;
      particles.rotation.x = pointer.y * 0.04;

      camera.position.x = pointer.x * 0.35;
      camera.position.y = 1.1 - pointer.y * 0.22;
      camera.lookAt(0.4, 0, 0);

      renderer?.render(scene, camera);
      if (!prefersReduced) {
        rafId = requestAnimationFrame(renderFrame);
      }
    };

    renderFrame();

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("resize", onResize);
      planeGeo.dispose();
      wireMat.dispose();
      veilMat.dispose();
      particleGeo.dispose();
      particleMat.dispose();
      renderer?.dispose();
      if (renderer?.domElement && renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, []);

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`}
    />
  );
}
