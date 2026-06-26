import React, { useEffect, useRef, useState } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

/**
 * Animated number counter that runs once when the element enters the viewport.
 *
 * <CountUp value={48320.41} prefix="$" decimals={2} />
 */
const CountUp = ({
  value = 0,
  prefix = "",
  suffix = "",
  decimals = 0,
  duration = 1.8,
  className = "",
  ...rest
}) => {
  const ref = useRef(null);
  const [display, setDisplay] = useState(() => format(0, prefix, suffix, decimals));

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduceMotion) {
      setDisplay(format(value, prefix, suffix, decimals));
      return;
    }
    const obj = { n: 0 };
    const tween = gsap.to(obj, {
      n: value,
      duration,
      ease: "power3.out",
      onUpdate: () => setDisplay(format(obj.n, prefix, suffix, decimals)),
      scrollTrigger: {
        trigger: el,
        start: "top 85%",
        once: true,
      },
    });
    return () => {
      tween.scrollTrigger && tween.scrollTrigger.kill();
      tween.kill();
    };
  }, [value, prefix, suffix, decimals, duration]);

  return (
    <span ref={ref} className={className} {...rest}>
      {display}
    </span>
  );
};

function format(n, prefix, suffix, decimals) {
  const fixed = Number(n).toFixed(decimals);
  const [int, dec] = fixed.split(".");
  const withCommas = int.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${prefix}${withCommas}${dec ? "." + dec : ""}${suffix}`;
}

export default CountUp;
