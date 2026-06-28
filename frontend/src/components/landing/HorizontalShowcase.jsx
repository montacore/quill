import React, { useEffect, useRef, useState } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { FileText, GitBranch, Wallet as WalletIcon, Receipt } from "lucide-react";

gsap.registerPlugin(ScrollTrigger);

/**
 * Stripe / Linear style pinned horizontal-scroll showcase.
 * Pins the section and pans a 4-panel canvas horizontally as the user scrolls
 * vertically. Each panel is a stylized product moment.
 */
const PANELS = [
  {
    n: "01",
    eyebrow: "Invoice Builder",
    title: "Send polished invoices in 30 seconds.",
    body:
      "Pre-filled client data, automatic line totals, a payment QR generated on the fly. Clients pay from any wallet — funds settle in yours.",
    icon: FileText,
    accent: "rgba(255,255,255,0.10)",
    mock: "invoice",
  },
  {
    n: "02",
    eyebrow: "Revenue Splits",
    title: "Split with collaborators automatically.",
    body:
      "Set percentages once. Every payment fans out across collaborator wallets on-chain. Zero ledger juggling.",
    icon: GitBranch,
    accent: "rgba(16,185,129,0.12)",
    mock: "splits",
  },
  {
    n: "03",
    eyebrow: "Wallet",
    title: "One ledger. Every chain.",
    body:
      "BTC, ETH, USDC — live balances, USD-converted, with a clean history of every payout and inbound payment.",
    icon: WalletIcon,
    accent: "rgba(255,255,255,0.08)",
    mock: "wallet",
  },
  {
    n: "04",
    eyebrow: "Tax Season Pack",
    title: "Ready for the IRS. And every other one.",
    body:
      "Per-year summaries by chain. Capital gains, ordinary income, expenses — exported in a single CSV your accountant will love.",
    icon: Receipt,
    accent: "rgba(245,158,11,0.10)",
    mock: "tax",
  },
];

const HorizontalShowcase = () => {
  const sectionRef = useRef(null);
  const trackRef = useRef(null);
  const progressRef = useRef(null);
  const [active, setActive] = useState(0);

  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const section = sectionRef.current;
    const track = trackRef.current;
    if (!section || !track) return;

    // Mobile or reduced-motion: render as a normal vertical stack
    const isMobile = window.matchMedia("(max-width: 768px)").matches;
    if (reduceMotion || isMobile) return;

    const ctx = gsap.context(() => {
      const totalPanels = PANELS.length;
      const distance = () => track.scrollWidth - window.innerWidth;

      const tween = gsap.to(track, {
        x: () => -distance(),
        ease: "none",
        scrollTrigger: {
          trigger: section,
          start: "top top",
          end: () => `+=${distance()}`,
          scrub: 1.2,
          pin: true,
          anticipatePin: 1,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            const idx = Math.min(
              totalPanels - 1,
              Math.floor(self.progress * totalPanels - 0.001 + 0.5)
            );
            setActive(Math.max(0, idx));
            if (progressRef.current) {
              progressRef.current.style.transform = `scaleX(${self.progress})`;
            }
          },
        },
      });

      return () => {
        tween.scrollTrigger && tween.scrollTrigger.kill();
        tween.kill();
      };
    }, section);

    return () => ctx.revert();
  }, []);

  return (
    <section
      ref={sectionRef}
      className="border-b border-[#262626] relative overflow-hidden"
      data-testid="horizontal-showcase"
    >
      {/* Pinned chrome (visible only on desktop while pinned) */}
      <div className="hidden md:flex absolute top-0 left-0 right-0 z-10 px-6 pt-8 pointer-events-none">
        <div className="max-w-7xl mx-auto w-full flex items-center justify-between">
          <div className="text-[10px] uppercase tracking-[0.28em] text-zinc-500">
            Product · Showcase
          </div>
          <div className="flex items-center gap-3 text-[10px] uppercase tracking-[0.22em] text-zinc-500">
            <span className="font-mono text-white" data-testid="showcase-counter">
              {String(active + 1).padStart(2, "0")}
            </span>
            <span className="text-zinc-700">/</span>
            <span className="font-mono">{String(PANELS.length).padStart(2, "0")}</span>
          </div>
        </div>
      </div>

      {/* Track */}
      <div className="md:h-screen flex md:items-center">
        <div
          ref={trackRef}
          className="flex flex-col md:flex-row md:flex-nowrap gap-12 md:gap-0 px-6 md:px-0 py-24 md:py-0"
          style={{ willChange: "transform" }}
        >
          {PANELS.map((p, i) => (
            <Panel key={p.n} panel={p} index={i} isActive={i === active} />
          ))}
        </div>
      </div>

      {/* Horizontal progress (desktop only) */}
      <div className="hidden md:block absolute bottom-8 left-0 right-0 px-6 pointer-events-none">
        <div className="max-w-7xl mx-auto">
          <div className="h-px bg-[#1f1f1f] relative overflow-hidden">
            <div
              ref={progressRef}
              data-testid="showcase-progress"
              className="absolute inset-0 origin-left bg-white"
              style={{ transform: "scaleX(0)" }}
            />
          </div>
        </div>
      </div>
    </section>
  );
};

// ---------------------------------------------------------------------------
// A single panel — full-viewport on desktop (w-screen), stacks naturally mobile
// ---------------------------------------------------------------------------
const Panel = ({ panel, index, isActive }) => {
  const Icon = panel.icon;
  return (
    <div
      data-testid={`showcase-panel-${index}`}
      className="md:w-screen md:h-screen flex md:items-center md:justify-center md:px-12 lg:px-24"
    >
      <div className="max-w-7xl mx-auto w-full grid md:grid-cols-12 gap-10 items-center">
        {/* Copy */}
        <div className="md:col-span-5">
          <div className="flex items-center gap-3 mb-6">
            <div
              className="w-10 h-10 rounded-md flex items-center justify-center border border-[#262626]"
              style={{ background: panel.accent }}
            >
              <Icon size={16} strokeWidth={1.5} className="text-white" />
            </div>
            <div className="text-[10px] uppercase tracking-[0.28em] text-zinc-500">
              {panel.n} · {panel.eyebrow}
            </div>
          </div>
          <h3 className="font-display text-3xl md:text-5xl tracking-tighter leading-[1.05]">
            {panel.title}
          </h3>
          <p className="mt-6 text-zinc-400 text-sm md:text-base leading-relaxed max-w-md">
            {panel.body}
          </p>
        </div>

        {/* Mock */}
        <div className="md:col-span-7">
          <Mock kind={panel.mock} active={isActive} accent={panel.accent} />
        </div>
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Stylized product mocks (no external assets, pure CSS)
// ---------------------------------------------------------------------------
const Mock = ({ kind, active, accent }) => {
  if (kind === "invoice") return <MockInvoice active={active} />;
  if (kind === "splits") return <MockSplits active={active} accent={accent} />;
  if (kind === "wallet") return <MockWallet active={active} />;
  if (kind === "tax") return <MockTax active={active} accent={accent} />;
  return null;
};

const Frame = ({ children, glow }) => (
  <div className="relative">
    {glow && (
      <div
        aria-hidden
        className="absolute -inset-8 blur-3xl pointer-events-none opacity-60"
        style={{ background: glow }}
      />
    )}
    <div className="relative border border-[#262626] bg-[#101010] p-6 md:p-8 shadow-[0_30px_80px_-30px_rgba(0,0,0,0.7)]">
      {children}
    </div>
  </div>
);

const MockInvoice = ({ active }) => (
  <Frame glow="radial-gradient(circle at 50% 50%, rgba(255,255,255,0.06), transparent 60%)">
    <div className="flex items-center justify-between mb-6">
      <div>
        <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
          Invoice
        </div>
        <div className="font-mono text-sm mt-1">QU-0428</div>
      </div>
      <div className="text-[10px] uppercase tracking-[0.22em] px-2 py-1 border border-emerald-500/30 text-emerald-400">
        Paid
      </div>
    </div>
    <div className="space-y-3 mb-6">
      {[
        { label: "Sponsorship video — 60s read", amt: "$3,200.00" },
        { label: "Production overage", amt: "$420.00" },
        { label: "Rev share — 5% (90d)", amt: "$880.00" },
      ].map((r, i) => (
        <div
          key={r.label}
          className="flex items-center justify-between text-sm transition-all duration-700"
          style={{
            opacity: active ? 1 : 0.4,
            transform: active ? "translateY(0)" : "translateY(8px)",
            transitionDelay: `${i * 90}ms`,
          }}
        >
          <span className="text-zinc-300">{r.label}</span>
          <span className="font-mono text-white">{r.amt}</span>
        </div>
      ))}
    </div>
    <div className="border-t border-[#1e1e1e] pt-4 flex items-end justify-between">
      <div>
        <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
          Total · USDC
        </div>
        <div className="font-mono text-3xl md:text-4xl tracking-tight mt-1">
          $4,500.00
        </div>
      </div>
      <div
        className="w-16 h-16 grid grid-cols-5 gap-px"
        aria-hidden
        title="payment QR (preview)"
      >
        {Array.from({ length: 25 }).map((_, i) => (
          <div
            key={`qr-cell-${i}`}
            className="bg-white"
            style={{ opacity: (i * 7 + 3) % 3 === 0 ? 0.85 : 0.12 }}
          />
        ))}
      </div>
    </div>
  </Frame>
);

const MockSplits = ({ active, accent }) => {
  const rows = [
    { name: "You", pct: 60, addr: "0xA1…f4" },
    { name: "Editor — Lena", pct: 25, addr: "0x9c…3b" },
    { name: "Producer — Kai", pct: 15, addr: "0x73…aa" },
  ];
  return (
    <Frame glow={`radial-gradient(circle at 30% 50%, ${accent}, transparent 60%)`}>
      <div className="flex items-center justify-between mb-6">
        <div>
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
            Auto-split
          </div>
          <div className="font-mono text-sm mt-1">$4,500.00 inbound</div>
        </div>
        <div className="text-[10px] uppercase tracking-[0.22em] text-emerald-400">
          Settling
        </div>
      </div>
      <div className="space-y-4">
        {rows.map((r, i) => (
          <div key={r.name}>
            <div className="flex items-center justify-between text-sm mb-2">
              <span className="text-zinc-300">
                {r.name}{" "}
                <span className="font-mono text-zinc-500 text-xs ml-2">
                  {r.addr}
                </span>
              </span>
              <span className="font-mono text-white">
                ${((4500 * r.pct) / 100).toFixed(2)}
              </span>
            </div>
            <div className="h-1.5 bg-[#1a1a1a] overflow-hidden">
              <div
                className="h-full bg-white transition-all duration-1000 ease-out"
                style={{
                  width: active ? `${r.pct}%` : "0%",
                  transitionDelay: `${i * 120}ms`,
                }}
              />
            </div>
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mt-1 font-mono">
              {r.pct}%
            </div>
          </div>
        ))}
      </div>
    </Frame>
  );
};

const MockWallet = ({ active }) => {
  const assets = [
    { sym: "BTC", name: "Bitcoin", amt: "0.428", usd: "$28,420.10", chg: "+2.4%" },
    { sym: "ETH", name: "Ethereum", amt: "6.12", usd: "$15,840.22", chg: "+1.1%" },
    { sym: "USDC", name: "USD Coin", amt: "4,060.00", usd: "$4,060.00", chg: "0.0%" },
  ];
  return (
    <Frame glow="radial-gradient(circle at 80% 50%, rgba(255,255,255,0.06), transparent 60%)">
      <div className="flex items-end justify-between mb-6">
        <div>
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
            Net worth · USD
          </div>
          <div className="font-mono text-3xl md:text-4xl tracking-tight mt-1">
            $48,320.32
          </div>
        </div>
        <div className="text-[10px] uppercase tracking-[0.22em] text-emerald-400">
          +24.6% · 30d
        </div>
      </div>
      <div className="border-t border-[#1e1e1e] pt-4 space-y-3">
        {assets.map((a, i) => (
          <div
            key={a.sym}
            className="flex items-center justify-between text-sm transition-all duration-700"
            style={{
              opacity: active ? 1 : 0.3,
              transform: active ? "translateX(0)" : "translateX(-8px)",
              transitionDelay: `${i * 100}ms`,
            }}
          >
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 border border-[#262626] grid place-items-center font-mono text-[10px] tracking-tighter">
                {a.sym}
              </div>
              <div>
                <div className="text-white">{a.name}</div>
                <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500 font-mono">
                  {a.amt} {a.sym}
                </div>
              </div>
            </div>
            <div className="text-right">
              <div className="font-mono text-white">{a.usd}</div>
              <div className="text-[10px] font-mono text-emerald-400">{a.chg}</div>
            </div>
          </div>
        ))}
      </div>
    </Frame>
  );
};

const MockTax = ({ active, accent }) => {
  const months = [40, 62, 55, 78, 95, 70, 88, 102, 90, 120, 85, 138];
  const max = Math.max(...months);
  return (
    <Frame glow={`radial-gradient(circle at 50% 30%, ${accent}, transparent 60%)`}>
      <div className="flex items-end justify-between mb-6">
        <div>
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
            FY 2025 — Gross
          </div>
          <div className="font-mono text-3xl md:text-4xl tracking-tight mt-1">
            $128,402
          </div>
        </div>
        <div className="text-[10px] uppercase tracking-[0.22em] text-amber-400">
          Ready to export
        </div>
      </div>
      <div className="grid grid-cols-12 gap-2 items-end h-32 mb-4">
        {months.map((m, i) => (
          <div
            key={`bar-${i}-${m}`}
            className="bg-white/80 transition-all ease-out"
            style={{
              height: active ? `${(m / max) * 100}%` : "0%",
              transitionDuration: "900ms",
              transitionDelay: `${i * 40}ms`,
            }}
          />
        ))}
      </div>
      <div className="grid grid-cols-3 gap-px bg-[#1e1e1e] border border-[#1e1e1e]">
        {[
          { l: "Cap. gains", v: "$22.4k" },
          { l: "Ordinary", v: "$98.1k" },
          { l: "Expenses", v: "−$7.9k" },
        ].map((s) => (
          <div key={s.l} className="bg-[#101010] p-3">
            <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500">
              {s.l}
            </div>
            <div className="font-mono text-sm mt-1 text-white">{s.v}</div>
          </div>
        ))}
      </div>
    </Frame>
  );
};

export default HorizontalShowcase;
