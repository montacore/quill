import React, { useEffect, useRef } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

/**
 * Splits children text into words and reveals them in a vertical-mask "page-turn"
 * style as the section enters the viewport. Each word animates independently.
 *
 * Usage: <SplitWords as="h2" className="...">Hello world</SplitWords>
 */
const SplitWords = ({
  as: Tag = "h2",
  className = "",
  children,
  delay = 0,
  stagger = 0.06,
  duration = 0.9,
  ...rest
}) => {
  const ref = useRef(null);

  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const root = ref.current;
    if (!root || reduceMotion) return;

    const words = root.querySelectorAll("[data-word]");
    gsap.set(words, { y: "110%", opacity: 0 });

    const tween = gsap.to(words, {
      y: "0%",
      opacity: 1,
      duration,
      stagger,
      delay,
      ease: "expo.out",
      scrollTrigger: {
        trigger: root,
        start: "top 85%",
        toggleActions: "play none none reverse",
      },
    });

    return () => {
      tween.scrollTrigger && tween.scrollTrigger.kill();
      tween.kill();
    };
  }, [delay, stagger, duration]);

  // Build the split structure
  const text = typeof children === "string" ? children : String(children ?? "");
  const lines = text.split("\n");

  return (
    <Tag ref={ref} className={className} {...rest}>
      {lines.map((line, li) => (
        <span
          key={`line-${li}-${line.slice(0, 8)}`}
          style={{ display: "block", overflow: "hidden", paddingBottom: "0.05em" }}
        >
          {line.split(" ").map((word, wi) => (
            <span
              key={`word-${li}-${wi}-${word}`}
              data-word
              style={{
                display: "inline-block",
                willChange: "transform, opacity",
                whiteSpace: "pre",
              }}
            >
              {word}
              {wi < line.split(" ").length - 1 ? " " : ""}
            </span>
          ))}
        </span>
      ))}
    </Tag>
  );
};

export default SplitWords;
