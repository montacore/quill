import React, { useEffect, useRef } from "react";

/**
 * DollarBill — a flat-shaded 3D dollar bill that loops a track.
 * Scroll-driven rotation around the Y axis when in the hero section.
 *
 * Mobile-aware: uses a single CSS animation (l2-bill-loop) instead of
 * scroll-listening on small screens (battery + scroll-perf reasons).
 */
const DollarBill = () => {
  const billRef = useRef(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const isMobile = window.matchMedia("(max-width: 768px)").matches;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (isMobile || reduce) return; // CSS animation handles it

    let raf = null;
    const onScroll = () => {
      if (raf) return;
      raf = requestAnimationFrame(() => {
        if (billRef.current) {
          // Map scroll position (0..2000) to additional Y-axis rotation
          const y = window.scrollY;
          const extra = (y * 0.35) % 360;
          billRef.current.style.setProperty("--bill-scroll-rot", `${extra}deg`);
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

  return (
    <div
      ref={billRef}
      data-testid="dollar-bill"
      className="l2-bill-loop"
      style={{
        width: "clamp(120px, 14vw, 200px)",
        height: "clamp(54px, 6.5vw, 92px)",
        transformStyle: "preserve-3d",
        transform: "rotateZ(var(--bill-scroll-rot, 0deg))",
        position: "relative",
      }}
    >
      {/* Front face */}
      <div
        className="absolute inset-0 rounded-md p-2 md:p-3"
        style={{
          background:
            "linear-gradient(135deg, #98C28D 0%, var(--l2-bill) 50%, #6B9762 100%)",
          backfaceVisibility: "hidden",
          boxShadow:
            "0 14px 30px -10px rgba(31, 27, 23, 0.3), inset 0 0 0 2px rgba(255,255,255,0.2)",
          color: "var(--l2-paper)",
        }}
      >
        <div className="flex items-center justify-between">
          <div className="l2-display text-lg md:text-xl">$1</div>
          <div className="l2-mono text-[8px] md:text-[10px] opacity-70">
            QLL · 2026
          </div>
        </div>
        <div className="flex items-center justify-center mt-1 md:mt-2">
          <div
            className="rounded-full flex items-center justify-center l2-display text-xs md:text-base"
            style={{
              width: "clamp(22px, 2.6vw, 32px)",
              height: "clamp(22px, 2.6vw, 32px)",
              background: "rgba(255, 246, 229, 0.92)",
              color: "var(--l2-bill)",
              border: "2px solid rgba(255, 246, 229, 0.95)",
            }}
          >
            Q
          </div>
        </div>
        <div className="flex items-center justify-between mt-1">
          <div className="l2-mono text-[8px] md:text-[10px] opacity-70">
            ONE
          </div>
          <div className="l2-display text-lg md:text-xl">$1</div>
        </div>
      </div>

      {/* Back face */}
      <div
        className="absolute inset-0 rounded-md flex items-center justify-center"
        style={{
          background:
            "linear-gradient(135deg, #6B9762 0%, var(--l2-bill) 50%, #98C28D 100%)",
          backfaceVisibility: "hidden",
          transform: "rotateY(180deg)",
          boxShadow:
            "0 14px 30px -10px rgba(31, 27, 23, 0.3), inset 0 0 0 2px rgba(255,255,255,0.2)",
          color: "var(--l2-paper)",
        }}
      >
        {/* QR-ish grid on the back */}
        <div
          className="grid gap-px"
          style={{
            gridTemplateColumns: "repeat(7, 1fr)",
            width: "60%",
            height: "60%",
          }}
        >
          {Array.from({ length: 49 }).map((_, i) => (
            <div
              key={`bill-qr-${i}`}
              style={{
                background:
                  Math.random() > 0.45
                    ? "rgba(255, 246, 229, 0.95)"
                    : "transparent",
                borderRadius: "1px",
              }}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

export default DollarBill;
