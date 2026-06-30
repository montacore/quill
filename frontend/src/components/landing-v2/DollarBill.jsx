import React, { useEffect, useRef } from "react";

/**
 * DollarBill — a tumbling 3D dollar bill rendered as two back-to-back faces.
 *
 * Why only 2 faces (front + back) and not a full 6-face volumetric cube:
 *   - Real currency paper is ~0.1mm thick → no human eye registers thickness
 *     when a bill is mid-tumble. The 6-face cube we used earlier created
 *     visible "stick" slabs at certain spin angles because the edge slabs'
 *     z-extent didn't perfectly match the front/back z-offsets.
 *   - A 2-face setup is geometrically bulletproof and reads as a flicking
 *     piece of paper which is exactly what we want for a dollar bill.
 *
 * The faces sit at translateZ(±1px) — just enough to avoid z-fighting and
 * give a subtle paper-edge highlight via a thin inset shadow.
 *
 * Mobile-aware: pure CSS animations, no scroll listener.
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
        position: "relative",
        ["--bill-w"]: "clamp(140px, 16vw, 220px)",
        ["--bill-h"]: "clamp(62px, 7.5vw, 104px)",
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
            transform: "translateZ(1px)",
            background:
              "linear-gradient(135deg, #A8CE9B 0%, var(--l2-bill) 45%, #5F8B57 100%)",
            boxShadow:
              "inset 0 0 0 2px rgba(255,255,255,0.28)," +
              "inset 0 -8px 18px rgba(0,0,0,0.18)," +
              "0 1px 0 rgba(0,0,0,0.25)," + // bottom paper-edge
              "0 -1px 0 rgba(255,255,255,0.18)", // top paper-edge highlight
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
            transform: "rotateY(180deg) translateZ(1px)",
            background:
              "linear-gradient(135deg, #5F8B57 0%, var(--l2-bill) 50%, #A8CE9B 100%)",
            boxShadow:
              "inset 0 0 0 2px rgba(255,255,255,0.22)," +
              "inset 0 8px 18px rgba(0,0,0,0.18)",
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
