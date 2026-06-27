import React, { useEffect, useRef, useState } from "react";

/**
 * ThreeBackdrop — fixed full-viewport "faux 3D" scene built with pure CSS
 * transforms + SVG. No WebGL, no extra deps. Reacts to scroll + mouse on
 * desktop and to deviceorientation on mobile.
 *
 * Composition:
 *   • Tilted CSS perspective grid floor (animated stream toward camera)
 *   • Wireframe icosahedron SVG that rotates in 3D
 *   • Drifting particle dots (CSS keyframes)
 *   • Soft radial vignette overlay for text legibility
 *
 * Falls back to a static gradient on `prefers-reduced-motion`.
 */
const ThreeBackdrop = () => {
  const [reduceMotion, setReduceMotion] = useState(false);
  const wrapRef = useRef(null);
  const gridRef = useRef(null);
  const orbRef = useRef(null);
  const particlesRef = useRef(null);

  // Smoothly interpolated values
  const target = useRef({ x: 0, y: 0, s: 0 });
  const current = useRef({ x: 0, y: 0, s: 0 });
  const rafRef = useRef(null);
  const startTimeRef = useRef(0);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setReduceMotion(reduce);
    if (reduce) return;

    const isTouch = window.matchMedia("(pointer: coarse)").matches;

    const onScroll = () => {
      const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      target.current.s = window.scrollY / max;
    };
    const onMove = (e) => {
      target.current.x = (e.clientX / window.innerWidth) * 2 - 1;
      target.current.y = -((e.clientY / window.innerHeight) * 2 - 1);
    };
    const onOrient = (e) => {
      if (e.gamma == null || e.beta == null) return;
      target.current.x = Math.max(-1, Math.min(1, e.gamma / 30));
      target.current.y = Math.max(-1, Math.min(1, (e.beta - 30) / 40));
    };

    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    if (!isTouch) {
      window.addEventListener("mousemove", onMove, { passive: true });
    } else {
      window.addEventListener("deviceorientation", onOrient, true);
    }

    const tick = (now) => {
      if (!startTimeRef.current) startTimeRef.current = now;
      const t = (now - startTimeRef.current) / 1000; // seconds since mount

      // Smoother lerp toward target (0.06 for buttery feel)
      current.current.x += (target.current.x - current.current.x) * 0.06;
      current.current.y += (target.current.y - current.current.y) * 0.06;
      current.current.s += (target.current.s - current.current.s) * 0.07;

      const { x, y, s } = current.current;

      // Grid: tilts more with scroll, shifts laterally with cursor
      if (gridRef.current) {
        const tilt = 65 + s * 8;
        const ty = -s * 220;
        gridRef.current.style.transform = `perspective(800px) rotateX(${tilt}deg) translateY(${ty}px) translateX(${x * 30}px)`;
      }

      // Orb: continuous life — always rotating, gently breathing, drifting sideways
      // as the user scrolls past, instead of just sinking & disappearing.
      if (orbRef.current) {
        const rawY = window.scrollY;
        // Eased fade across first 700px (cubic ease-in-out)
        const p = Math.min(1, rawY / 700);
        const fade = 1 - p * p * (3 - 2 * p); // smoothstep
        // Always-on motion: continuous rotation + sine breathing
        const baseRotY = t * 14; // slow constant Y rotation (deg/s)
        const baseRotX = -8 + Math.sin(t * 0.5) * 6; // gentle X wobble
        const breathScale = 1 + Math.sin(t * 0.7) * 0.04;
        const floatY = Math.sin(t * 0.6) * 18;
        const floatX = Math.cos(t * 0.45) * 14;

        // Scroll-reactive: drift sideways and tilt away (don't just shrink)
        const driftX = p * 320;          // px right
        const driftY = p * 80;           // px down
        const tiltAway = p * 35;         // extra tilt as it leaves

        // Mouse parallax
        const mouseX = x * 36;
        const mouseY = -y * 28;

        const finalX = floatX + mouseX + driftX;
        const finalY = floatY + mouseY + driftY;
        const finalRotY = baseRotY + x * 18;
        const finalRotX = baseRotX + y * 14 - tiltAway;
        const finalScale = breathScale * (1 - p * 0.25);

        orbRef.current.style.transform = `translate3d(${finalX}px, ${finalY}px, 0) rotateX(${finalRotX}deg) rotateY(${finalRotY}deg) scale(${finalScale})`;
        orbRef.current.style.opacity = String(fade);
      }

      // Particle layer parallax + drift over time
      if (particlesRef.current) {
        particlesRef.current.style.transform = `translate3d(${x * 24 + Math.sin(t * 0.3) * 6}px, ${y * 18 - s * 80 + Math.cos(t * 0.25) * 4}px, 0)`;
      }

      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);

    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("deviceorientation", onOrient, true);
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, []);

  if (reduceMotion) {
    return (
      <div
        aria-hidden
        data-testid="three-backdrop-fallback"
        style={{
          position: "fixed",
          inset: 0,
          zIndex: 0,
          pointerEvents: "none",
          background: "radial-gradient(ellipse at 50% 30%, rgba(255,255,255,0.05), #0A0A0A 60%, #000 100%)",
        }}
      />
    );
  }

  return (
    <div
      ref={wrapRef}
      aria-hidden
      data-testid="three-backdrop"
      className="tb-root"
    >
      {/* Base gradient */}
      <div className="tb-base" />

      {/* Perspective grid floor */}
      <div className="tb-grid-wrap">
        <div ref={gridRef} className="tb-grid" />
      </div>

      {/* Drifting particles */}
      <div ref={particlesRef} className="tb-particles">
        {Array.from({ length: 48 }).map((_, i) => (
          <span
            key={i}
            className="tb-dot"
            style={{
              left: `${(i * 37) % 100}%`,
              top: `${(i * 53) % 100}%`,
              animationDelay: `${(i % 12) * -0.6}s`,
              animationDuration: `${8 + (i % 5)}s`,
              opacity: 0.15 + ((i % 7) / 20),
              width: i % 5 === 0 ? 3 : 2,
              height: i % 5 === 0 ? 3 : 2,
            }}
          />
        ))}
      </div>

      {/* Wireframe icosahedron orb (SVG with 3D CSS rotation) */}
      <div className="tb-orb-stage">
        <div ref={orbRef} className="tb-orb" data-testid="three-backdrop-orb">
          <Icosahedron />
        </div>
      </div>

      {/* Vignette so foreground content stays legible */}
      <div className="tb-vignette" />

      {/* Scoped styles */}
      <style>{styles}</style>
    </div>
  );
};

// 2D wireframe icosahedron — orthographic projection from a real 3D model.
// Static SVG; the parent applies CSS 3D rotateY/X to fake the orbit.
const Icosahedron = () => (
  <svg viewBox="-110 -110 220 220" width="320" height="320" className="tb-orb-svg">
    <defs>
      <radialGradient id="orbCore" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stopColor="rgba(134,239,172,0.35)" />
        <stop offset="60%" stopColor="rgba(134,239,172,0.06)" />
        <stop offset="100%" stopColor="rgba(0,0,0,0)" />
      </radialGradient>
    </defs>
    {/* Inner soft glow */}
    <circle cx="0" cy="0" r="55" fill="url(#orbCore)" />
    {/* Outer dodecahedron / icosahedron wireframe (precomputed projected verts) */}
    <g
      fill="none"
      stroke="rgba(255,255,255,0.55)"
      strokeWidth="0.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {ICO_EDGES.map(([a, b], i) => {
        const A = ICO_VERTS[a];
        const B = ICO_VERTS[b];
        return <line key={i} x1={A[0]} y1={A[1]} x2={B[0]} y2={B[1]} />;
      })}
    </g>
    {/* Vertex dots */}
    <g fill="rgba(255,255,255,0.85)">
      {ICO_VERTS.map((v, i) => (
        <circle key={i} cx={v[0]} cy={v[1]} r="1.4" />
      ))}
    </g>
  </svg>
);

// Icosahedron vertices (orthographic projection, radius 90)
const PHI = (1 + Math.sqrt(5)) / 2;
const RAW_VERTS = [
  [-1, PHI, 0], [1, PHI, 0], [-1, -PHI, 0], [1, -PHI, 0],
  [0, -1, PHI], [0, 1, PHI], [0, -1, -PHI], [0, 1, -PHI],
  [PHI, 0, -1], [PHI, 0, 1], [-PHI, 0, -1], [-PHI, 0, 1],
];
const SCALE = 90 / Math.sqrt(1 + PHI * PHI);
const ICO_VERTS = RAW_VERTS.map(([x, y]) => [x * SCALE, -y * SCALE]); // flip Y for SVG
const ICO_EDGES = [
  [0,1],[0,5],[0,7],[0,10],[0,11],
  [1,5],[1,7],[1,8],[1,9],
  [2,3],[2,4],[2,6],[2,10],[2,11],
  [3,4],[3,6],[3,8],[3,9],
  [4,5],[4,9],[4,11],
  [5,9],[5,11],
  [6,7],[6,8],[6,10],
  [7,8],[7,10],
  [8,9],
  [10,11],
];

const styles = `
.tb-root {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
  perspective: 800px;
  transform-style: preserve-3d;
}
.tb-base {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse at 50% 30%, rgba(80, 220, 160, 0.06), transparent 50%),
    radial-gradient(ellipse at 80% 80%, rgba(120, 140, 255, 0.05), transparent 55%),
    radial-gradient(ellipse at 50% 50%, #0c0c0c 0%, #050505 70%, #000 100%);
}

/* ── Perspective grid ── */
.tb-grid-wrap {
  position: absolute;
  left: 50%;
  bottom: 0;
  width: 220vmax;
  height: 220vmax;
  transform: translateX(-50%);
  pointer-events: none;
}
.tb-grid {
  width: 100%;
  height: 100%;
  background-image:
    linear-gradient(rgba(255,255,255,0.18) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,0.18) 1px, transparent 1px);
  background-size: 64px 64px;
  transform-origin: 50% 100%;
  transform: perspective(800px) rotateX(65deg);
  animation: tb-grid-stream 6s linear infinite;
  mask-image: radial-gradient(ellipse at 50% 40%, #000 25%, transparent 75%);
  -webkit-mask-image: radial-gradient(ellipse at 50% 40%, #000 25%, transparent 75%);
}
@keyframes tb-grid-stream {
  from { background-position: 0 0, 0 0; }
  to   { background-position: 0 64px, 0 0; }
}

/* ── Particles ── */
.tb-particles { position: absolute; inset: -10%; }
.tb-dot {
  position: absolute;
  border-radius: 50%;
  background: #ffffff;
  filter: blur(0.5px);
  animation: tb-drift linear infinite;
  will-change: transform, opacity;
}
@keyframes tb-drift {
  0%   { transform: translate3d(0, 0, 0); opacity: 0; }
  20%  { opacity: 0.8; }
  100% { transform: translate3d(0, -120px, 0); opacity: 0; }
}

/* ── Orb stage ── */
.tb-orb-stage {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  perspective: 900px;
}
.tb-orb {
  width: 320px;
  height: 320px;
  transform-style: preserve-3d;
  filter: drop-shadow(0 0 30px rgba(134,239,172,0.15));
  will-change: transform, opacity;
}
.tb-orb-svg { display: block; width: 100%; height: 100%; }

/* ── Vignette ── */
.tb-vignette {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse at 50% 40%, transparent 35%, rgba(10,10,10,0.55) 72%, rgba(0,0,0,0.95) 100%);
}

/* Mobile tuning: lighter scene, smaller orb */
@media (max-width: 768px) {
  .tb-orb { width: 220px; height: 220px; }
  .tb-grid { background-size: 48px 48px; }
  .tb-dot { animation-duration: 11s !important; }
}
`;

export default ThreeBackdrop;
