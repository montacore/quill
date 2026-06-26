import React, { useEffect, useRef } from "react";
import { gsap } from "gsap";

/**
 * Minimal Awwwards-style custom cursor: a small dot + a trailing ring.
 * Hidden entirely on touch devices and when prefers-reduced-motion.
 */
const CustomCursor = () => {
  const dotRef = useRef(null);
  const ringRef = useRef(null);

  useEffect(() => {
    const isTouch = window.matchMedia("(pointer: coarse)").matches;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (isTouch || reduceMotion) return;

    const dot = dotRef.current;
    const ring = ringRef.current;
    if (!dot || !ring) return;

    // Position state with quickTo for buttery-smooth interpolation
    const xToDot = gsap.quickTo(dot, "x", { duration: 0.12, ease: "power3.out" });
    const yToDot = gsap.quickTo(dot, "y", { duration: 0.12, ease: "power3.out" });
    const xToRing = gsap.quickTo(ring, "x", { duration: 0.45, ease: "power3.out" });
    const yToRing = gsap.quickTo(ring, "y", { duration: 0.45, ease: "power3.out" });

    const onMove = (e) => {
      xToDot(e.clientX);
      yToDot(e.clientY);
      xToRing(e.clientX);
      yToRing(e.clientY);
    };

    const grow = () => {
      gsap.to(ring, { scale: 1.8, borderColor: "rgba(255,255,255,0.85)", duration: 0.3, ease: "power2.out" });
      gsap.to(dot, { scale: 0, duration: 0.2, ease: "power2.out" });
    };
    const shrink = () => {
      gsap.to(ring, { scale: 1, borderColor: "rgba(255,255,255,0.35)", duration: 0.3, ease: "power2.out" });
      gsap.to(dot, { scale: 1, duration: 0.2, ease: "power2.out" });
    };

    // Event delegation on document — single pair of listeners, robust to DOM churn
    const HOVER_SELECTOR = "a, button, [data-cursor-hover]";
    const onOver = (e) => {
      if (e.target.closest && e.target.closest(HOVER_SELECTOR)) grow();
    };
    const onOut = (e) => {
      const to = e.relatedTarget;
      if (!to || !(to.closest && to.closest(HOVER_SELECTOR))) shrink();
    };

    window.addEventListener("mousemove", onMove);
    document.addEventListener("mouseover", onOver);
    document.addEventListener("mouseout", onOut);

    // show cursors only after mount (avoid flash at 0,0)
    gsap.set([dot, ring], { opacity: 1 });

    return () => {
      window.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseover", onOver);
      document.removeEventListener("mouseout", onOut);
    };
  }, []);

  return (
    <>
      <div
        ref={ringRef}
        data-testid="custom-cursor-ring"
        style={{
          position: "fixed",
          top: 0,
          left: 0,
          width: 32,
          height: 32,
          marginLeft: -16,
          marginTop: -16,
          border: "1px solid rgba(255,255,255,0.35)",
          borderRadius: "50%",
          pointerEvents: "none",
          zIndex: 9999,
          opacity: 0,
          mixBlendMode: "difference",
        }}
      />
      <div
        ref={dotRef}
        data-testid="custom-cursor-dot"
        style={{
          position: "fixed",
          top: 0,
          left: 0,
          width: 6,
          height: 6,
          marginLeft: -3,
          marginTop: -3,
          background: "#fff",
          borderRadius: "50%",
          pointerEvents: "none",
          zIndex: 9999,
          opacity: 0,
          mixBlendMode: "difference",
        }}
      />
    </>
  );
};

export default CustomCursor;
