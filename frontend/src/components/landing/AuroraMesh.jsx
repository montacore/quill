import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";

/**
 * AuroraMesh — slow drifting color blobs behind the hero (Linear / Stripe
 * gradient-mesh vibe but reads as "northern lights over a ledger").
 *
 * 120fps performance contract:
 *   • Each blob is on its own GPU compositor layer (`.quill-aurora-blob` →
 *     `will-change: transform; transform: translateZ(0); contain: layout paint`).
 *   • ONLY `transform` (translate3d) is animated. Blur, opacity, blend-mode
 *     and gradient definition are set once and never re-rasterized.
 *   • Heavy `filter: blur(...)` is paid exactly once when the layer is created
 *     — subsequent frames are pure GPU compositor translates.
 *   • No layout-triggering properties (width/height/top/left) are animated.
 *
 * Accent picker integration: the first blob reads `--quill-accent` so the
 * landing's accent picker visibly repaints the whole hero atmosphere.
 */
const AuroraMesh = () => {
  const [reduce, setReduce] = useState(false);

  useEffect(() => {
    setReduce(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }, []);

  const driftA = reduce ? {} : { x: [0, 60, -40, 0], y: [0, -50, 30, 0] };
  const driftB = reduce ? {} : { x: [0, -80, 50, 0], y: [0, 40, -60, 0] };
  const driftC = reduce ? {} : { x: [0, 50, -70, 0], y: [0, 60, 20, 0] };

  return (
    <div
      aria-hidden
      data-testid="aurora-mesh"
      className="absolute inset-0 overflow-hidden pointer-events-none"
    >
      {/* Blob A — emerald / accent */}
      <motion.div
        className="quill-aurora-blob absolute top-[-15%] left-[-10%] w-[60vw] h-[60vw] rounded-full"
        style={{
          background:
            "radial-gradient(circle at center, hsl(var(--quill-accent, 152 76% 64%) / 0.55) 0%, hsl(var(--quill-accent, 152 76% 64%) / 0.18) 35%, transparent 70%)",
          filter: "blur(60px)",
          mixBlendMode: "screen",
        }}
        animate={driftA}
        transition={{ duration: 28, ease: "easeInOut", repeat: Infinity }}
      />
      {/* Blob B — violet */}
      <motion.div
        className="quill-aurora-blob absolute top-[10%] right-[-20%] w-[55vw] h-[55vw] rounded-full"
        style={{
          background:
            "radial-gradient(circle at center, hsl(262 83% 70% / 0.55) 0%, hsl(262 83% 70% / 0.18) 38%, transparent 70%)",
          filter: "blur(70px)",
          mixBlendMode: "screen",
        }}
        animate={driftB}
        transition={{ duration: 34, ease: "easeInOut", repeat: Infinity }}
      />
      {/* Blob C — cyan low corner */}
      <motion.div
        className="quill-aurora-blob absolute bottom-[-25%] left-[20%] w-[55vw] h-[55vw] rounded-full"
        style={{
          background:
            "radial-gradient(circle at center, hsl(190 90% 60% / 0.48) 0%, hsl(190 90% 60% / 0.15) 38%, transparent 70%)",
          filter: "blur(80px)",
          mixBlendMode: "screen",
        }}
        animate={driftC}
        transition={{ duration: 40, ease: "easeInOut", repeat: Infinity }}
      />

      {/* Static grain — breaks gradient banding so it doesn't look "AI". Zero
          animation cost. */}
      <div
        className="absolute inset-0 opacity-[0.10] mix-blend-overlay"
        style={{
          backgroundImage:
            "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 0.6 0'/></filter><rect width='100%' height='100%' filter='url(%23n)' opacity='0.7'/></svg>\")",
          backgroundRepeat: "repeat",
        }}
      />

      {/* Static vignette — keeps type readable. Zero animation cost. */}
      <div
        className="absolute inset-0"
        style={{
          background:
            "radial-gradient(ellipse at center, transparent 30%, rgba(10,10,10,0.65) 100%)",
        }}
      />
    </div>
  );
};

export default AuroraMesh;
