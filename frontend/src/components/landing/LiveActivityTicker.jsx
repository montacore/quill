import React, { useEffect, useState, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";

/**
 * LiveActivityTicker — a slim "live feed" pill that cycles through recent
 * payment events to build trust at first glance. Seeded with realistic
 * activity (varied chains, amounts, creator handles, recency). Cycles every
 * 3.6s with a smooth crossfade.
 *
 * Pure presentational — no backend wiring yet. Easy to swap to a real
 * websocket / poller later.
 */
const DEFAULT_ACTIVITY = [
  { amt: "0.042 ETH",  to: "@nikolai.eth",     ago: "2s",  chain: "ETH"  },
  { amt: "$1,240 USDC", to: "@lena.studio",    ago: "8s",  chain: "USDC" },
  { amt: "0.018 BTC",  to: "@kairo",           ago: "12s", chain: "BTC"  },
  { amt: "$420 USDC",  to: "@theo.makes",      ago: "21s", chain: "USDC" },
  { amt: "0.31 ETH",   to: "@valentina.eth",   ago: "34s", chain: "ETH"  },
  { amt: "$3,200 USDC", to: "@studio.ovni",    ago: "58s", chain: "USDC" },
  { amt: "0.005 BTC",  to: "@max.builds",      ago: "1m",  chain: "BTC"  },
  { amt: "$880 USDC",  to: "@aurora.films",    ago: "1m",  chain: "USDC" },
  { amt: "0.12 ETH",   to: "@reza.audio",      ago: "2m",  chain: "ETH"  },
];

const LiveActivityTicker = ({ items }) => {
  const activity = items && items.length ? items : DEFAULT_ACTIVITY;
  const [i, setI] = useState(0);
  const iRef = useRef(0);

  // Reset index when items change (persona switch) so we don't index OOB
  useEffect(() => {
    iRef.current = 0;
    setI(0);
  }, [activity]);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) return;
    const id = setInterval(() => {
      iRef.current = (iRef.current + 1) % activity.length;
      setI(iRef.current);
    }, 3600);
    return () => clearInterval(id);
  }, [activity]);

  const item = activity[i];

  return (
    <div
      data-testid="live-activity-ticker"
      className="inline-flex items-center gap-3 px-3 py-1.5 rounded-full border border-[#1f1f1f] bg-[#0d0d0d]/80 backdrop-blur-sm text-xs"
    >
      {/* Pulsing live dot */}
      <span className="relative inline-flex w-2 h-2" aria-hidden>
        <span
          className="absolute inset-0 rounded-full animate-ping opacity-60"
          style={{ backgroundColor: "hsl(var(--quill-accent, 152 76% 64%))" }}
        />
        <span
          className="absolute inset-0 rounded-full"
          style={{ backgroundColor: "hsl(var(--quill-accent, 152 76% 64%))" }}
        />
      </span>
      <span
        className="text-[10px] uppercase tracking-[0.22em] font-mono"
        style={{ color: "hsl(var(--quill-accent, 152 76% 64%))" }}
      >
        Live
      </span>
      <span className="text-zinc-600">·</span>
      <span className="text-zinc-300 overflow-hidden">
        <span className="hidden sm:inline text-zinc-500 mr-1">Paid</span>
        <AnimatePresence mode="wait">
          <motion.span
            key={i}
            data-testid="live-activity-current"
            initial={{ y: 10, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: -10, opacity: 0 }}
            transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
            className="inline-flex items-center gap-2"
          >
            <span className="font-mono text-white">{item.amt}</span>
            <span className="text-zinc-500">→</span>
            <span className="text-zinc-300">{item.to}</span>
            <span className="text-zinc-600 hidden sm:inline">· {item.ago} ago</span>
          </motion.span>
        </AnimatePresence>
      </span>
    </div>
  );
};

export default LiveActivityTicker;
