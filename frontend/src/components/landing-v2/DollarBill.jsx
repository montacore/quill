import React, { useEffect, useRef } from "react";

/**
 * DollarBill — a volumetric 3D dollar bill with real thickness (6 faces),
 * continuously tumbling on Y while orbiting on a 3D racetrack.
 *
 * Geometry:
 *   - Front face  (translateZ(+depth/2))
 *   - Back face   (rotateY(180) translateZ(+depth/2))
 *   - Top edge    (rotateX(90)  translateZ(+h/2))   <- the bill's spine
 *   - Bottom edge (rotateX(-90) translateZ(+h/2))
 *   - Left edge   (rotateY(-90) translateZ(+w/2))
 *   - Right edge  (rotateY(90)  translateZ(+w/2))
 *
 * Mobile-aware: uses pure CSS animations (no scroll listener).
 */
const DollarBill = () => {
  const orbitRef = useRef(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const isMobile = window.matchMedia("(max-width: 768px)").matches;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (isMobile || reduce) return;

    let raf = null;
    const onScroll = () => {
      if (raf) return;
      raf = requestAnimationFrame(() => {
        if (orbitRef.current) {
          const y = window.scrollY;
          const extra = (y * 0.25) % 360;
          orbitRef.current.style.setProperty("--bill-scroll-rot", `${extra}deg`);
        }
        raf = null;
      });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, []);

  // Bill dimensions (kept in JS so faces stay in sync with thickness).
  // Width/height use clamp via CSS vars on the orbit wrapper.
  const DEPTH = 14; // thickness in px (bill's "paper" thickness — exaggerated)

  const faceBase = {
    position: "absolute",
    inset: 0,
    borderRadius: "8px",
    backfaceVisibility: "hidden",
    WebkitBackfaceVisibility: "hidden",
    color: "var(--l2-paper)",
    overflow: "hidden",
  };

  return (
    <div
      ref={orbitRef}
      data-testid="dollar-bill"
      className="l2-bill-loop"
      style={{
        width: "var(--bill-w)",
        height: "var(--bill-h)",
        transformStyle: "preserve-3d",
        transform: "rotateZ(var(--bill-scroll-rot, 0deg))",
        position: "relative",
        // expose dims to children via custom props
        ["--bill-w"]: "clamp(140px, 16vw, 220px)",
        ["--bill-h"]: "clamp(62px, 7.5vw, 104px)",
        ["--bill-d"]: `${DEPTH}px`,
      }}
    >
      {/* Spinning inner — continuous Y-tumble independent of orbit */}
      <div
        className="l2-bill-spin"
        style={{
          position: "absolute",
          inset: 0,
          transformStyle: "preserve-3d",
        }}
      >
        {/* ── FRONT FACE ───────────────────────────────────── */}
        <div
          style={{
            ...faceBase,
            transform: `translateZ(calc(var(--bill-d) / 2))`,
            background:
              "linear-gradient(135deg, #A8CE9B 0%, var(--l2-bill) 45%, #5F8B57 100%)",
            boxShadow:
              "inset 0 0 0 2px rgba(255,255,255,0.28), inset 0 -8px 18px rgba(0,0,0,0.18)",
            padding: "10px 12px",
          }}
        >
          {/* Engraved border frame */}
          <div
            style={{
              position: "absolute",
              inset: "6px",
              borderRadius: "5px",
              border: "1.5px dashed rgba(255, 246, 229, 0.45)",
              pointerEvents: "none",
            }}
          />
          <div className="flex items-center justify-between relative">
            <div className="l2-display text-lg md:text-2xl drop-shadow-sm">$1</div>
            <div className="l2-mono text-[8px] md:text-[10px] opacity-75">
              QLL · 2026
            </div>
          </div>
          <div className="flex items-center justify-center mt-1 md:mt-2 relative">
            <div
              className="rounded-full flex items-center justify-center l2-display"
              style={{
                width: "clamp(26px, 3vw, 38px)",
                height: "clamp(26px, 3vw, 38px)",
                fontSize: "clamp(12px, 1.4vw, 18px)",
                background:
                  "radial-gradient(circle at 35% 30%, rgba(255,255,255,1) 0%, rgba(255, 246, 229, 0.92) 60%, rgba(255,235,200,0.85) 100%)",
                color: "var(--l2-bill)",
                border: "2px solid rgba(255, 246, 229, 0.95)",
                boxShadow:
                  "0 4px 10px rgba(0,0,0,0.25), inset 0 -2px 4px rgba(0,0,0,0.15)",
              }}
            >
              Q
            </div>
          </div>
          <div className="flex items-center justify-between mt-1 relative">
            <div className="l2-mono text-[8px] md:text-[10px] opacity-75">
              ONE
            </div>
            <div className="l2-display text-lg md:text-2xl drop-shadow-sm">$1</div>
          </div>
        </div>

        {/* ── BACK FACE ────────────────────────────────────── */}
        <div
          style={{
            ...faceBase,
            transform: `rotateY(180deg) translateZ(calc(var(--bill-d) / 2))`,
            background:
              "linear-gradient(135deg, #5F8B57 0%, var(--l2-bill) 50%, #A8CE9B 100%)",
            boxShadow:
              "inset 0 0 0 2px rgba(255,255,255,0.22), inset 0 8px 18px rgba(0,0,0,0.18)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              position: "absolute",
              inset: "6px",
              borderRadius: "5px",
              border: "1.5px dashed rgba(255, 246, 229, 0.4)",
              pointerEvents: "none",
            }}
          />
          {/* QR-style grid (deterministic so it doesn't reshuffle on render) */}
          <div
            className="grid gap-px"
            style={{
              gridTemplateColumns: "repeat(7, 1fr)",
              width: "58%",
              height: "62%",
            }}
          >
            {Array.from({ length: 49 }).map((_, i) => {
              // deterministic pattern based on index
              const on = ((i * 13 + 7) % 5) < 3;
              return (
                <div
                  key={`bill-qr-${i}`}
                  style={{
                    background: on ? "rgba(255, 246, 229, 0.95)" : "transparent",
                    borderRadius: "1px",
                  }}
                />
              );
            })}
          </div>
        </div>

        {/* ── TOP EDGE (spine) ─────────────────────────────── */}
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: 0,
            height: `var(--bill-d)`,
            transformOrigin: "top",
            transform: `rotateX(-90deg)`,
            background:
              "linear-gradient(180deg, #4F7547 0%, #6B9762 50%, #4F7547 100%)",
            boxShadow: "inset 0 1px 0 rgba(255,255,255,0.25)",
            borderTopLeftRadius: "8px",
            borderTopRightRadius: "8px",
          }}
        />

        {/* ── BOTTOM EDGE ──────────────────────────────────── */}
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 0,
            height: `var(--bill-d)`,
            transformOrigin: "bottom",
            transform: `rotateX(90deg)`,
            background:
              "linear-gradient(180deg, #4F7547 0%, #6B9762 50%, #4F7547 100%)",
            boxShadow: "inset 0 -1px 0 rgba(255,255,255,0.2)",
            borderBottomLeftRadius: "8px",
            borderBottomRightRadius: "8px",
          }}
        />

        {/* ── LEFT EDGE ────────────────────────────────────── */}
        <div
          style={{
            position: "absolute",
            top: 0,
            bottom: 0,
            left: 0,
            width: `var(--bill-d)`,
            transformOrigin: "left",
            transform: `rotateY(90deg)`,
            background:
              "linear-gradient(90deg, #4F7547 0%, #6B9762 50%, #4F7547 100%)",
            boxShadow: "inset 1px 0 0 rgba(255,255,255,0.18)",
          }}
        />

        {/* ── RIGHT EDGE ───────────────────────────────────── */}
        <div
          style={{
            position: "absolute",
            top: 0,
            bottom: 0,
            right: 0,
            width: `var(--bill-d)`,
            transformOrigin: "right",
            transform: `rotateY(-90deg)`,
            background:
              "linear-gradient(90deg, #4F7547 0%, #6B9762 50%, #4F7547 100%)",
            boxShadow: "inset -1px 0 0 rgba(255,255,255,0.18)",
          }}
        />
      </div>

      {/* Soft contact shadow under the bill (sits on the diorama floor) */}
      <div
        aria-hidden
        style={{
          position: "absolute",
          left: "8%",
          right: "8%",
          bottom: "-22px",
          height: "18px",
          borderRadius: "50%",
          background:
            "radial-gradient(ellipse, rgba(31, 27, 23, 0.28), transparent 70%)",
          filter: "blur(10px)",
          transform: "translateZ(-40px)",
          pointerEvents: "none",
        }}
      />
    </div>
  );
};

export default DollarBill;
