import React, { useEffect, useRef, useState, useMemo } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ArrowRight, Zap, Globe, GitBranch, ShieldCheck, Sparkles, Wallet } from "lucide-react";
import { SiYoutube, SiTwitch, SiPatreon, SiTiktok, SiSpotify } from "react-icons/si";
import { useAuth } from "@/context/AuthContext";
import CustomCursor from "@/components/landing/CustomCursor";
import ScrollProgress from "@/components/landing/ScrollProgress";
import SplitWords from "@/components/landing/SplitWords";
import CountUp from "@/components/landing/CountUp";
import HorizontalShowcase from "@/components/landing/HorizontalShowcase";
import ThreeBackdrop from "@/components/landing/ThreeBackdrop";
import MagneticButton from "@/components/landing/MagneticButton";
import LiveActivityTicker from "@/components/landing/LiveActivityTicker";
import HeroPlayground from "@/components/landing/HeroPlayground";
import { CURRENCIES, PERSONAS, ACCENTS, formatMoney } from "@/components/landing/playgroundData";

gsap.registerPlugin(ScrollTrigger);

// Motion variants ------------------------------------------------------------
const ease = [0.22, 0.61, 0.36, 1];

const stagger = {
  hidden: {},
  show: { transition: { staggerChildren: 0.08, delayChildren: 0.05 } },
};

const rise = {
  hidden: { opacity: 0, y: 16 },
  show: { opacity: 1, y: 0, transition: { duration: 0.7, ease } },
};

const riseSmall = {
  hidden: { opacity: 0, y: 10 },
  show: { opacity: 1, y: 0, transition: { duration: 0.55, ease } },
};

const fadeIn = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { duration: 0.8, ease } },
};

const Landing = () => {
  const { login, user } = useAuth();
  const reduce = useReducedMotion();

  // Hero playground state — persona morphs data, currency reformats values,
  // accent paints CSS variable used across the hero
  const [persona, setPersona] = useState(PERSONAS[0]);
  const [currency, setCurrency] = useState(CURRENCIES[0]);
  const [accent, setAccent] = useState(() => {
    if (typeof window === "undefined") return ACCENTS[0];
    const saved = window.localStorage.getItem("quill-accent");
    return ACCENTS.find((a) => a.id === saved) || ACCENTS[0];
  });

  useEffect(() => {
    try {
      window.localStorage.setItem("quill-accent", accent.id);
    } catch (_) {
      /* ignore quota / private-mode errors */
    }
  }, [accent]);

  // Recompute persona-driven hero card values in the chosen currency
  const heroStats = useMemo(
    () => [
      { label: "Invoices",   v: formatMoney(persona.invoices.total,  currency), c: "text-white" },
      { label: "Platforms",  v: formatMoney(persona.platforms.total, currency), c: "text-white" },
      { label: "Splits paid",v: formatMoney(persona.splits.total,    currency), c: "text-zinc-400" },
    ],
    [persona, currency]
  );

  // Refs for GSAP scroll-driven effects
  const heroGlowARef = useRef(null);
  const heroGlowBRef = useRef(null);
  const heroCardRef = useRef(null);
  const heroSectionRef = useRef(null);
  const featuresSectionRef = useRef(null);
  const featuresGridRef = useRef(null);
  const ledgerPathRef = useRef(null);
  const ctaSectionRef = useRef(null);

  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const isTouch = window.matchMedia("(pointer: coarse)").matches;
    if (!reduceMotion && !isTouch) {
      document.body.classList.add("landing-cursor");
    }
    return () => document.body.classList.remove("landing-cursor");
  }, []);

  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduceMotion) return;

    const ctx = gsap.context(() => {
      // ── Hero parallax: ambient glows move slower than scroll, card lifts faster
      if (heroGlowARef.current) {
        gsap.to(heroGlowARef.current, {
          yPercent: 40,
          ease: "none",
          scrollTrigger: {
            trigger: heroSectionRef.current,
            start: "top top",
            end: "bottom top",
            scrub: 1.2,
          },
        });
      }
      if (heroGlowBRef.current) {
        gsap.to(heroGlowBRef.current, {
          yPercent: -30,
          xPercent: -10,
          ease: "none",
          scrollTrigger: {
            trigger: heroSectionRef.current,
            start: "top top",
            end: "bottom top",
            scrub: 1.2,
          },
        });
      }
      if (heroCardRef.current) {
        gsap.to(heroCardRef.current, {
          yPercent: -12,
          rotateX: 4,
          ease: "none",
          scrollTrigger: {
            trigger: heroSectionRef.current,
            start: "top top",
            end: "bottom top",
            scrub: 1.2,
          },
        });
      }

      // ── Scroll-drawn ledger SVG path: stroke draws as user scrolls page
      if (ledgerPathRef.current) {
        const path = ledgerPathRef.current;
        const length = path.getTotalLength();
        gsap.set(path, { strokeDasharray: length, strokeDashoffset: length });
        gsap.to(path, {
          strokeDashoffset: 0,
          ease: "none",
          scrollTrigger: {
            trigger: document.documentElement,
            start: "top top",
            end: "bottom bottom",
            scrub: 1.0,
          },
        });
      }

      // ── Pinned features section: pin while user scrolls, reveal cards in 3D stagger
      if (featuresSectionRef.current && featuresGridRef.current) {
        const cards = featuresGridRef.current.querySelectorAll("[data-feature-card]");
        const icons = featuresGridRef.current.querySelectorAll("[data-feature-card] svg");
        gsap.set(cards, { opacity: 0, y: 60, rotateX: -10, transformPerspective: 800 });
        gsap
          .timeline({
            scrollTrigger: {
              trigger: featuresSectionRef.current,
              start: "top top",
              end: "+=140%",
              scrub: 1.2,
              pin: true,
              anticipatePin: 1,
            },
          })
          .to(cards, {
            opacity: 1,
            y: 0,
            rotateX: 0,
            stagger: 0.12,
            ease: "power2.out",
          });

        // Icon "wake up" wiggle — non-scrub, staggered 60ms with overshoot
        gsap.fromTo(
          icons,
          { rotate: -18, scale: 0.55, opacity: 0 },
          {
            rotate: 0,
            scale: 1,
            opacity: 1,
            duration: 0.7,
            stagger: 0.06,
            ease: "back.out(2.2)",
            scrollTrigger: {
              trigger: featuresSectionRef.current,
              start: "top 80%",
              once: true,
            },
          }
        );
      }

      // ── CTA section subtle scale + blur reveal
      if (ctaSectionRef.current) {
        gsap.fromTo(
          ctaSectionRef.current,
          { scale: 0.96, filter: "blur(6px)" },
          {
            scale: 1,
            filter: "blur(0px)",
            ease: "power3.out",
            scrollTrigger: {
              trigger: ctaSectionRef.current,
              start: "top 85%",
              end: "top 50%",
              scrub: 1.2,
            },
          }
        );
      }
    });

    // Refresh after fonts/images load to avoid wrong measurements
    const refreshTimer = setTimeout(() => ScrollTrigger.refresh(), 400);

    return () => {
      clearTimeout(refreshTimer);
      ctx.revert();
    };
  }, []);

  const onCTA = () => {
    if (user) {
      window.location.href = "/dashboard";
    } else {
      login();
    }
  };

  // disable motion entirely for prefers-reduced-motion
  const v = reduce ? { hidden: { opacity: 1 }, show: { opacity: 1 } } : undefined;

  return (
    <div
      className="min-h-screen bg-[#0A0A0A] text-white relative"
      style={{ "--quill-accent": accent.hsl }}
    >
      {/* 3D scroll-reactive backdrop */}
      <ThreeBackdrop />

      {/* All content sits above the fixed 3D scene */}
      <div className="relative z-10">
      {/* Awwwards-style overlays */}
      <CustomCursor />
      <ScrollProgress />

      {/* Scroll-drawn ledger SVG: vertical hairline that draws as page scrolls */}
      <svg
        aria-hidden
        className="hidden md:block pointer-events-none fixed top-0 left-6 h-screen w-8 z-20"
        viewBox="0 0 32 100"
        preserveAspectRatio="none"
      >
        <path
          ref={ledgerPathRef}
          d="M 16 0 L 16 22 L 6 32 L 16 42 L 26 52 L 16 62 L 16 100"
          stroke="rgba(255,255,255,0.22)"
          strokeWidth="0.4"
          fill="none"
          vectorEffect="non-scaling-stroke"
          data-testid="scroll-ledger-path"
        />
      </svg>

      {/* Header */}
      <motion.header
        initial={{ y: -24, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.6, ease }}
        className="border-b border-[#262626] sticky top-0 z-30 bg-[#0A0A0A]/80 backdrop-blur-md"
      >
        <div className="max-w-7xl mx-auto h-16 px-6 flex items-center justify-between">
          <motion.div
            whileHover={{ letterSpacing: "-0.01em" }}
            transition={{ duration: 0.3 }}
            className="font-display text-lg tracking-tight"
            data-testid="landing-brand"
          >
            Quill<span className="text-zinc-500">.</span>
          </motion.div>
          <nav className="hidden md:flex items-center gap-8 text-sm text-zinc-400">
            {[
              { href: "#features", label: "Features" },
              { href: "#how", label: "How it works" },
              { href: "#integrations", label: "Integrations" },
              { href: "/pricing", label: "Pricing" },
            ].map((l) => (
              <a key={l.href} href={l.href} className="relative group hover:text-white transition-colors">
                {l.label}
                <span className="absolute -bottom-1 left-0 h-px w-0 bg-white transition-all duration-300 ease-out group-hover:w-full" />
              </a>
            ))}
          </nav>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={onCTA}
            data-testid="header-login-btn"
            className="bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200 transition-colors"
          >
            {user ? "Open app" : "Sign in"}
          </motion.button>
        </div>
      </motion.header>

      {/* Hero */}
      <section ref={heroSectionRef} className="grain border-b border-[#262626] relative overflow-hidden">
        <div className="grid-line absolute inset-0 opacity-50 pointer-events-none" />
        {/* soft ambient glow */}
        <motion.div
          ref={heroGlowARef}
          aria-hidden
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 1.4, ease }}
          className="absolute -top-40 -left-40 w-[520px] h-[520px] rounded-full bg-white/[0.03] blur-3xl pointer-events-none"
        />
        <motion.div
          ref={heroGlowBRef}
          aria-hidden
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 1.6, delay: 0.2, ease }}
          className="absolute bottom-0 right-0 w-[420px] h-[420px] rounded-full bg-emerald-500/[0.04] blur-3xl pointer-events-none"
        />

        <div className="max-w-7xl mx-auto px-6 py-24 md:py-32 relative">
          <div className="grid md:grid-cols-12 gap-12 items-end">
            <motion.div
              variants={v || stagger}
              initial="hidden"
              animate="show"
              className="md:col-span-7"
            >
              <motion.div
                variants={v || riseSmall}
                className="text-[10px] uppercase tracking-[0.28em] text-zinc-500 mb-6"
              >
                Financial OS · For Creators
              </motion.div>
              <motion.h1
                variants={v || rise}
                className="font-display text-5xl md:text-7xl tracking-tighter leading-[0.95]"
              >
                Invoice clients.<br />
                <span className="text-zinc-500">Get paid globally.</span><br />
                Split with anyone.
              </motion.h1>
              <motion.p
                variants={v || rise}
                className="text-zinc-400 mt-8 max-w-lg text-base leading-relaxed"
              >
                Quill is the crypto-native invoicing hub for modern creators. Bill clients in
                any currency, accept BTC or ETH directly to your own wallet, auto-split revenue
                with collaborators, and keep a clean on-chain ledger of every payment — in one place.
              </motion.p>
              <motion.div variants={v || rise} className="mt-10 flex items-center gap-3 flex-wrap">
                <MagneticButton strength={0.3}>
                  <span className="relative inline-block">
                    <span className="quill-cta-glow" aria-hidden />
                    <motion.button
                      whileHover={{ scale: 1.03 }}
                      whileTap={{ scale: 0.97 }}
                      transition={{ type: "spring", stiffness: 380, damping: 26 }}
                      onClick={onCTA}
                      data-testid="hero-cta-btn"
                      className="relative group bg-white text-black px-6 py-3 rounded-md text-sm font-medium hover:bg-zinc-200 transition-colors inline-flex items-center gap-2"
                    >
                      {user ? "Open dashboard" : "Continue with Google"}
                      <ArrowRight
                        size={14}
                        strokeWidth={2.5}
                        className="transition-transform duration-300 ease-out group-hover:translate-x-1"
                      />
                    </motion.button>
                  </span>
                </MagneticButton>
                <motion.a
                  whileHover={{ y: -1 }}
                  href="#features"
                  className="px-6 py-3 rounded-md text-sm border border-[#262626] hover:border-zinc-500 transition-colors"
                >
                  See how it works
                </motion.a>
              </motion.div>
              <motion.div
                variants={v || riseSmall}
                className="mt-10 flex items-center gap-6 text-zinc-500 text-xs uppercase tracking-[0.2em]"
              >
                <span className="flex items-center gap-2">
                  <span
                    className="w-2 h-2 rounded-full pulse-dot"
                    style={{ backgroundColor: "hsl(var(--quill-accent))" }}
                  />
                  Live now
                </span>
                <span>No platform fee · non-custodial</span>
                <span>BTC · ETH</span>
              </motion.div>
            </motion.div>

            {/* Right preview card */}
            <motion.div
              ref={heroCardRef}
              initial={{ opacity: 0, y: 24, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ duration: 0.9, delay: 0.25, ease }}
              whileHover={{ y: -4 }}
              className="md:col-span-5"
            >
              {/* Interactive playground — persona / currency / accent */}
              <HeroPlayground
                persona={persona}
                onPersona={setPersona}
                currency={currency}
                onCurrency={setCurrency}
                accent={accent}
                onAccent={setAccent}
              />

              {/* Live activity ticker — rotates real-looking recent payments */}
              <motion.div
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.7, delay: 0.5, ease }}
                className="mb-3"
              >
                <LiveActivityTicker items={persona.ticker} />
              </motion.div>
              <div className="relative border border-[#262626] bg-[#121212] p-6 shadow-[0_30px_80px_-30px_rgba(0,0,0,0.6)] transition-colors hover:border-[#333] overflow-hidden">
                {/* Subtle shimmer sweep — pulls eye to the earnings */}
                <div className="quill-shimmer" aria-hidden />
                <div className="flex items-center justify-between mb-6 relative">
                  <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">Earnings · 30d</div>
                  <div
                    className="text-[10px] uppercase tracking-[0.22em]"
                    style={{ color: "hsl(var(--quill-accent))" }}
                    data-testid="hero-earnings-delta"
                  >
                    {persona.delta}
                  </div>
                </div>
                <motion.div
                  key={`${persona.id}-${currency.code}`}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.5, ease }}
                  className="font-mono text-4xl tracking-tight"
                  data-testid="hero-earnings-stat"
                >
                  <CountUp
                    value={persona.earnings * currency.rate}
                    prefix={currency.symbol}
                    decimals={currency.code === "JPY" ? 0 : 2}
                  />
                </motion.div>
                <motion.div
                  key={`stats-${persona.id}-${currency.code}`}
                  variants={v || stagger}
                  initial="hidden"
                  animate="show"
                  className="grid grid-cols-3 gap-px bg-[#262626] mt-6 border border-[#262626]"
                >
                  {heroStats.map((s) => (
                    <motion.div key={s.label} variants={v || riseSmall} className="bg-[#121212] p-4">
                      <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500">{s.label}</div>
                      <div className={`font-mono text-sm mt-2 ${s.c}`}>{s.v}</div>
                    </motion.div>
                  ))}
                </motion.div>
                <motion.div
                  key={`recent-${persona.id}-${currency.code}`}
                  variants={v || stagger}
                  initial="hidden"
                  animate="show"
                  className="mt-6 space-y-3"
                >
                  {persona.recent.map((r) => (
                    <motion.div
                      key={r.title}
                      variants={v || riseSmall}
                      className="flex items-center justify-between text-sm"
                    >
                      <div>
                        <div className="text-white">{r.title}</div>
                        <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500 mt-0.5">{r.sub}</div>
                      </div>
                      <div className="font-mono text-zinc-300">
                        {r.sign}
                        {formatMoney(r.amt, currency)}
                      </div>
                    </motion.div>
                  ))}
                </motion.div>
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* Integrations marquee */}
      <motion.section
        id="integrations"
        initial={{ opacity: 0 }}
        whileInView={{ opacity: 1 }}
        viewport={{ once: true, amount: 0.3 }}
        transition={{ duration: 0.7, ease }}
        className="border-b border-[#262626] py-10 overflow-hidden"
      >
        <div className="max-w-7xl mx-auto px-6 mb-6">
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
            Plug into every revenue source
          </div>
        </div>
        <div className="overflow-hidden">
          <div className="marquee-track flex gap-16 whitespace-nowrap px-6">
            {[...Array(2)].flatMap((_, i) => [
              <SiYoutube key={`yt${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors duration-300" />,
              <SiTwitch key={`tw${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors duration-300" />,
              <SiPatreon key={`pt${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors duration-300" />,
              <SiTiktok key={`tt${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors duration-300" />,
              <SiSpotify key={`sp${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors duration-300" />,
            ])}
          </div>
        </div>
      </motion.section>

      {/* Features grid */}
      <section ref={featuresSectionRef} id="features" className="border-b border-[#262626]">
        <div className="max-w-7xl mx-auto px-6 py-24">
          <motion.div
            variants={v || stagger}
            initial="hidden"
            whileInView="show"
            viewport={{ once: true, amount: 0.25 }}
            className="grid md:grid-cols-12 gap-8 mb-16"
          >
            <motion.div variants={v || rise} className="md:col-span-5">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-4">What you get</div>
              <SplitWords
                as="h2"
                className="font-display text-4xl md:text-5xl tracking-tighter"
                data-testid="features-heading"
              >
                A complete payment stack — without the patchwork.
              </SplitWords>
            </motion.div>
            <motion.p variants={v || rise} className="md:col-span-6 md:col-start-7 text-zinc-400 text-base leading-relaxed">
              Stop juggling card processors, Wise, a crypto wallet, and a spreadsheet. Quill
              unifies invoicing, payouts, splits, and analytics into a single, clean ledger built
              for the way creators actually earn.
            </motion.p>
          </motion.div>

          <div
            ref={featuresGridRef}
            data-testid="features-grid"
            className="grid md:grid-cols-3 border-l border-t border-[#262626]"
          >
            {[
              { icon: Zap, t: "Smart invoicing", d: "Branded invoices in any currency. Clients pay directly to your wallet — no KYC, no card fees. Plus AI follow-ups." },
              { icon: Globe, t: "Crypto-native payouts", d: "BTC and ETH straight to your own wallet. No middleman, no spread, no platform fee." },
              { icon: GitBranch, t: "Revenue splits", d: "Auto-distribute earnings to collaborators by percentage. Every cent tracked." },
              { icon: Wallet, t: "Unified ledger", d: "Every invoice and on-chain payment in one clean statement, ready for tax season." },
              { icon: ShieldCheck, t: "Tax-ready", d: "Live tax summaries by year and chain. Export to CSV in one click." },
              { icon: Sparkles, t: "AI co-pilot", d: "Forecast revenue and draft client follow-ups with Claude built-in." },
            ].map(({ icon: Icon, t, d }) => (
              <div
                key={t}
                data-feature-card
                className="group p-8 border-r border-b border-[#262626] hover:bg-[#121212] transition-colors"
              >
                <Icon
                  size={20}
                  strokeWidth={1.5}
                  className="text-white transition-transform duration-300 ease-out group-hover:scale-110 group-hover:rotate-[-4deg]"
                />
                <div className="mt-6 font-display text-xl tracking-tight">{t}</div>
                <p className="text-zinc-400 text-sm mt-3 leading-relaxed">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pinned horizontal-scroll product showcase (Stripe / Linear style) */}
      <HorizontalShowcase />

      {/* How it works */}
      <section id="how" className="border-b border-[#262626]">
        <div className="max-w-7xl mx-auto px-6 py-24">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.4 }}
            transition={{ duration: 0.6, ease }}
          >
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-4">How it works</div>
            <SplitWords
              as="h2"
              className="font-display text-4xl md:text-5xl tracking-tighter mb-12"
              data-testid="how-heading"
            >
              Four steps. One ledger.
            </SplitWords>
          </motion.div>
          <motion.div
            variants={v || stagger}
            initial="hidden"
            whileInView="show"
            viewport={{ once: true, amount: 0.2 }}
            className="grid md:grid-cols-4 gap-px bg-[#262626] border border-[#262626]"
          >
            {[
              { n: "01", t: "Sign in", d: "Sign in with Google. No bank info, no card on file." },
              { n: "02", t: "Invoice", d: "Build, send, and let clients pay direct to your wallet." },
              { n: "03", t: "Split", d: "Set percentages once. Collaborators get paid automatically." },
              { n: "04", t: "Settle on-chain", d: "BTC and ETH land in your wallet — non-custodial, no withdrawal step." },
            ].map((s) => (
              <motion.div
                key={s.n}
                variants={v || rise}
                whileHover={{ backgroundColor: "#0f0f0f" }}
                className="bg-[#0A0A0A] p-8 transition-colors"
              >
                <div className="font-mono text-xs text-zinc-500">{s.n}</div>
                <div className="font-display text-xl mt-4 tracking-tight">{s.t}</div>
                <p className="text-zinc-400 text-sm mt-3">{s.d}</p>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* CTA */}
      <motion.section
        ref={ctaSectionRef}
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.4 }}
        transition={{ duration: 0.7, ease }}
        className="border-b border-[#262626]"
        variants={v || fadeIn}
      >
        <div className="max-w-7xl mx-auto px-6 py-24 text-center">
          <SplitWords
            as="h2"
            className="font-display text-4xl md:text-6xl tracking-tighter"
            data-testid="cta-heading"
          >
            Your money. All of it. In one place.
          </SplitWords>
          <MagneticButton strength={0.35}>
            <span className="relative inline-block mt-10">
              <span className="quill-cta-glow" aria-hidden />
              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                transition={{ type: "spring", stiffness: 380, damping: 26 }}
                onClick={onCTA}
                data-testid="footer-cta-btn"
                className="relative group bg-white text-black px-8 py-3.5 rounded-md text-sm font-medium hover:bg-zinc-200 inline-flex items-center gap-2"
              >
                {user ? "Open dashboard" : "Start with Google"}
                <ArrowRight
                  size={14}
                  strokeWidth={2.5}
                  className="transition-transform duration-300 ease-out group-hover:translate-x-1"
                />
              </motion.button>
            </span>
          </MagneticButton>
          <div className="mt-6 text-xs text-zinc-500 uppercase tracking-[0.2em]">No credit card. Self-custody. Live on mainnet.</div>
        </div>
      </motion.section>

      <footer className="py-10">
        <div className="max-w-7xl mx-auto px-6 flex items-center justify-between text-xs text-zinc-500">
          <div>© 2026 Quill</div>
          <div className="flex items-center gap-5">
            <a href="/terms" data-testid="footer-terms-link" className="hover:text-white transition-colors">Terms</a>
            <a href="/privacy" data-testid="footer-privacy-link" className="hover:text-white transition-colors">Privacy</a>
            <a href="/refunds" data-testid="footer-refunds-link" className="hover:text-white transition-colors">Refunds</a>
            <div className="font-mono">v0.1.0</div>
          </div>
        </div>
      </footer>
      </div>
    </div>
  );
};

export default Landing;
