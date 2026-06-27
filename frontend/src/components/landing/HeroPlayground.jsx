import React from "react";
import { motion } from "framer-motion";
import { CURRENCIES, PERSONAS, ACCENTS } from "./playgroundData";

/**
 * HeroPlayground — three crisp toggles that morph the hero card in real time:
 *   • Currency switcher (USD / EUR / GBP / JPY)
 *   • Persona tabs (Solo / Studio / Agency) — swaps earnings + recent activity
 *   • Accent color picker — persists to localStorage, paints accent across hero
 *
 * Designed to read as "control panel" — monospaced labels, tight spacing,
 * fine borders matching the rest of the landing.
 */
const HeroPlayground = ({
  currency,
  onCurrency,
  persona,
  onPersona,
  accent,
  onAccent,
}) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, delay: 0.35, ease: [0.22, 0.61, 0.36, 1] }}
      data-testid="hero-playground"
      className="mb-6 flex flex-wrap items-center gap-2 md:gap-3"
    >
      {/* Persona tabs */}
      <div
        role="tablist"
        aria-label="Creator type"
        className="inline-flex items-center gap-px p-px rounded-md border border-[#1f1f1f] bg-[#0d0d0d]/80 backdrop-blur-sm"
        data-testid="persona-tabs"
      >
        {PERSONAS.map((p) => {
          const active = p.id === persona.id;
          return (
            <button
              key={p.id}
              role="tab"
              aria-selected={active}
              onClick={() => onPersona(p)}
              data-testid={`persona-tab-${p.id}`}
              className={`relative px-3 py-1.5 text-[11px] uppercase tracking-[0.18em] font-mono transition-colors ${
                active ? "text-black" : "text-zinc-400 hover:text-white"
              }`}
            >
              {active && (
                <motion.span
                  layoutId="persona-active-pill"
                  className="absolute inset-0 rounded-[5px] bg-white"
                  transition={{ type: "spring", stiffness: 380, damping: 30 }}
                  aria-hidden
                />
              )}
              <span className="relative">{p.label}</span>
            </button>
          );
        })}
      </div>

      {/* Currency switcher */}
      <div
        className="inline-flex items-center gap-px p-px rounded-md border border-[#1f1f1f] bg-[#0d0d0d]/80 backdrop-blur-sm"
        data-testid="currency-switcher"
      >
        {CURRENCIES.map((c) => {
          const active = c.code === currency.code;
          return (
            <button
              key={c.code}
              onClick={() => onCurrency(c)}
              data-testid={`currency-${c.code}`}
              aria-pressed={active}
              className={`px-2.5 py-1.5 text-[11px] font-mono transition-colors rounded-[5px] ${
                active
                  ? "bg-white/10 text-white"
                  : "text-zinc-500 hover:text-white"
              }`}
            >
              <span className="mr-1 text-zinc-400">{c.symbol}</span>
              {c.code}
            </button>
          );
        })}
      </div>

      {/* Accent color picker */}
      <div
        className="inline-flex items-center gap-2 px-2.5 py-1.5 rounded-md border border-[#1f1f1f] bg-[#0d0d0d]/80 backdrop-blur-sm"
        data-testid="accent-picker"
      >
        <span className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 font-mono hidden sm:inline">
          Accent
        </span>
        <div className="flex items-center gap-1.5">
          {ACCENTS.map((a) => {
            const active = a.id === accent.id;
            return (
              <button
                key={a.id}
                onClick={() => onAccent(a)}
                data-testid={`accent-${a.id}`}
                aria-label={`Accent ${a.label}`}
                aria-pressed={active}
                className={`relative w-4 h-4 rounded-full transition-transform duration-200 ${
                  active ? "scale-110" : "hover:scale-110"
                }`}
                style={{ backgroundColor: `hsl(${a.hsl})` }}
              >
                {active && (
                  <span
                    className="absolute inset-0 rounded-full ring-2 ring-offset-2 ring-offset-[#0d0d0d]"
                    style={{ boxShadow: `0 0 0 2px hsl(${a.hsl})` }}
                    aria-hidden
                  />
                )}
              </button>
            );
          })}
        </div>
      </div>
    </motion.div>
  );
};

export default HeroPlayground;
