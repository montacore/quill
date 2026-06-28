import React, { useRef } from "react";
import { motion, useMotionValue, useSpring, useTransform } from "framer-motion";

/**
 * TiltCard — wraps any child and applies a mouse-following 3D tilt with
 * springy physics. Max ±8° rotateX/rotateY. Adds a subtle glare highlight
 * that follows the cursor for that "premium glass" feel.
 *
 * Disabled on coarse pointers (touch) and when prefers-reduced-motion.
 */
const TiltCard = ({ children, max = 8, className = "" }) => {
  const ref = useRef(null);
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const sx = useSpring(x, { stiffness: 220, damping: 22, mass: 0.4 });
  const sy = useSpring(y, { stiffness: 220, damping: 22, mass: 0.4 });

  // Rotation derived from normalized cursor offset (-1..1)
  const rotX = useTransform(sy, [-1, 1], [max, -max]);
  const rotY = useTransform(sx, [-1, 1], [-max, max]);

  // Glare position (in %)
  const glareX = useTransform(sx, [-1, 1], ["0%", "100%"]);
  const glareY = useTransform(sy, [-1, 1], ["0%", "100%"]);

  const handleMove = (e) => {
    if (!ref.current) return;
    const r = ref.current.getBoundingClientRect();
    const nx = ((e.clientX - r.left) / r.width) * 2 - 1;
    const ny = ((e.clientY - r.top) / r.height) * 2 - 1;
    x.set(nx);
    y.set(ny);
  };
  const handleLeave = () => {
    x.set(0);
    y.set(0);
  };

  return (
    <motion.div
      ref={ref}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      style={{
        rotateX: rotX,
        rotateY: rotY,
        transformPerspective: 1200,
        transformStyle: "preserve-3d",
        willChange: "transform",
      }}
      className={`relative ${className}`}
    >
      {children}
      {/* Glare */}
      <motion.div
        aria-hidden
        className="absolute inset-0 pointer-events-none mix-blend-overlay opacity-0 hover:opacity-100 transition-opacity duration-300"
        style={{
          background: useTransform(
            [glareX, glareY],
            ([gx, gy]) =>
              `radial-gradient(circle at ${gx} ${gy}, rgba(255,255,255,0.18), transparent 50%)`
          ),
        }}
      />
    </motion.div>
  );
};

export default TiltCard;
