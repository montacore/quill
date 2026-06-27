import React, { useRef, useEffect } from "react";
import { gsap } from "gsap";

/**
 * MagneticButton — wraps any inline element and pulls it (subtly) toward the
 * cursor when within proximity. Premium "tactile" feel à la Awwwards/Stripe.
 * Disabled on touch + reduced-motion devices.
 */
const MagneticButton = ({
  children,
  strength = 0.25,
  className = "",
  as: Tag = "div",
  ...rest
}) => {
  const wrapRef = useRef(null);
  const innerRef = useRef(null);

  useEffect(() => {
    const isTouch = window.matchMedia("(pointer: coarse)").matches;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (isTouch || reduceMotion) return;

    const wrap = wrapRef.current;
    const inner = innerRef.current;
    if (!wrap || !inner) return;

    const xTo = gsap.quickTo(inner, "x", { duration: 0.45, ease: "power3.out" });
    const yTo = gsap.quickTo(inner, "y", { duration: 0.45, ease: "power3.out" });

    const onMove = (e) => {
      const rect = wrap.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const dx = (e.clientX - cx) * strength;
      const dy = (e.clientY - cy) * strength;
      xTo(dx);
      yTo(dy);
    };
    const onLeave = () => {
      xTo(0);
      yTo(0);
    };

    wrap.addEventListener("mousemove", onMove);
    wrap.addEventListener("mouseleave", onLeave);
    return () => {
      wrap.removeEventListener("mousemove", onMove);
      wrap.removeEventListener("mouseleave", onLeave);
    };
  }, [strength]);

  return (
    <Tag
      ref={wrapRef}
      className={className}
      style={{ display: "inline-block" }}
      {...rest}
    >
      <span
        ref={innerRef}
        style={{ display: "inline-block", willChange: "transform" }}
      >
        {children}
      </span>
    </Tag>
  );
};

export default MagneticButton;
