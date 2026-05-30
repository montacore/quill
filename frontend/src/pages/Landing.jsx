import React from "react";
import { ArrowRight, Zap, Globe, GitBranch, ShieldCheck, Sparkles, Wallet } from "lucide-react";
import { SiYoutube, SiTwitch, SiStripe, SiTiktok, SiSpotify, SiPatreon } from "react-icons/si";
import { useAuth } from "@/context/AuthContext";

const Landing = () => {
  const { login, user } = useAuth();

  const onCTA = () => {
    if (user) {
      window.location.href = "/dashboard";
    } else {
      login();
    }
  };

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white">
      {/* Header */}
      <header className="border-b border-[#262626] sticky top-0 z-30 bg-[#0A0A0A]/95 backdrop-blur">
        <div className="max-w-7xl mx-auto h-16 px-6 flex items-center justify-between">
          <div className="font-display text-lg tracking-tight" data-testid="landing-brand">
            CreatorPay<span className="text-zinc-500">.</span>
          </div>
          <nav className="hidden md:flex items-center gap-8 text-sm text-zinc-400">
            <a href="#features" className="hover:text-white">Features</a>
            <a href="#how" className="hover:text-white">How it works</a>
            <a href="#integrations" className="hover:text-white">Integrations</a>
          </nav>
          <button
            onClick={onCTA}
            data-testid="header-login-btn"
            className="bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200 transition-colors"
          >
            {user ? "Open app" : "Sign in"}
          </button>
        </div>
      </header>

      {/* Hero */}
      <section className="grain border-b border-[#262626] relative overflow-hidden">
        <div className="grid-line absolute inset-0 opacity-50 pointer-events-none" />
        <div className="max-w-7xl mx-auto px-6 py-24 md:py-32 relative">
          <div className="grid md:grid-cols-12 gap-12 items-end">
            <div className="md:col-span-7 fade-up">
              <div className="text-[10px] uppercase tracking-[0.28em] text-zinc-500 mb-6">
                Financial OS · For Creators
              </div>
              <h1 className="font-display text-5xl md:text-7xl tracking-tighter leading-[0.95]">
                Invoice clients.<br />
                <span className="text-zinc-500">Get paid globally.</span><br />
                Split with anyone.
              </h1>
              <p className="text-zinc-400 mt-8 max-w-lg text-base leading-relaxed">
                CreatorPay is the financial hub built for modern creators. Send invoices in any
                currency, accept cards or stablecoins, auto-split revenue with collaborators, and
                sync every dollar from YouTube, Twitch, and Stripe — in one ledger.
              </p>
              <div className="mt-10 flex items-center gap-3 flex-wrap">
                <button
                  onClick={onCTA}
                  data-testid="hero-cta-btn"
                  className="bg-white text-black px-6 py-3 rounded-md text-sm font-medium hover:bg-zinc-200 transition-colors inline-flex items-center gap-2"
                >
                  {user ? "Open dashboard" : "Continue with Google"}
                  <ArrowRight size={14} strokeWidth={2.5} />
                </button>
                <a href="#features" className="px-6 py-3 rounded-md text-sm border border-[#262626] hover:border-zinc-500 transition-colors">
                  See how it works
                </a>
              </div>
              <div className="mt-10 flex items-center gap-6 text-zinc-500 text-xs uppercase tracking-[0.2em]">
                <span className="flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-emerald-400 pulse-dot" />
                  Live now
                </span>
                <span>1.5% platform fee</span>
                <span>USDC · USDT · ACH · Wire</span>
              </div>
            </div>

            {/* Right preview card */}
            <div className="md:col-span-5 fade-up" style={{ animationDelay: "120ms" }}>
              <div className="border border-[#262626] bg-[#121212] p-6">
                <div className="flex items-center justify-between mb-6">
                  <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">Earnings · 30d</div>
                  <div className="text-[10px] uppercase tracking-[0.22em] text-emerald-400">+24.6%</div>
                </div>
                <div className="font-mono text-4xl tracking-tight">$48,320.41</div>
                <div className="grid grid-cols-3 gap-px bg-[#262626] mt-6 border border-[#262626]">
                  {[
                    { label: "Invoices", v: "$12,400", c: "text-white" },
                    { label: "Platforms", v: "$31,920", c: "text-white" },
                    { label: "Splits paid", v: "$4,000", c: "text-zinc-400" },
                  ].map((s) => (
                    <div key={s.label} className="bg-[#121212] p-4">
                      <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500">{s.label}</div>
                      <div className={`font-mono text-sm mt-2 ${s.c}`}>{s.v}</div>
                    </div>
                  ))}
                </div>
                <div className="mt-6 space-y-3">
                  {[
                    { name: "YouTube AdSense", val: "+$9,432.10", state: "Settled" },
                    { name: "Stripe — Acme Co.", val: "+$2,500.00", state: "Paid" },
                    { name: "USDC payout", val: "−$5,000.00", state: "Processing" },
                  ].map((r) => (
                    <div key={r.name} className="flex items-center justify-between text-sm">
                      <div>
                        <div className="text-white">{r.name}</div>
                        <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500 mt-0.5">{r.state}</div>
                      </div>
                      <div className="font-mono text-zinc-300">{r.val}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Integrations marquee */}
      <section id="integrations" className="border-b border-[#262626] py-10 overflow-hidden">
        <div className="max-w-7xl mx-auto px-6 mb-6">
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
            Plug into every revenue source
          </div>
        </div>
        <div className="overflow-hidden">
          <div className="marquee-track flex gap-16 whitespace-nowrap px-6">
            {[...Array(2)].flatMap((_, i) => [
              <SiYoutube key={`yt${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors" />,
              <SiTwitch key={`tw${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors" />,
              <SiStripe key={`st${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors" />,
              <SiTiktok key={`tt${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors" />,
              <SiSpotify key={`sp${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors" />,
              <SiPatreon key={`pt${i}`} size={36} className="text-zinc-500 hover:text-white transition-colors" />,
            ])}
          </div>
        </div>
      </section>

      {/* Features grid */}
      <section id="features" className="border-b border-[#262626]">
        <div className="max-w-7xl mx-auto px-6 py-24">
          <div className="grid md:grid-cols-12 gap-8 mb-16">
            <div className="md:col-span-5">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-4">What you get</div>
              <h2 className="font-display text-4xl md:text-5xl tracking-tighter">
                A complete payment stack — without the patchwork.
              </h2>
            </div>
            <p className="md:col-span-6 md:col-start-7 text-zinc-400 text-base leading-relaxed">
              Stop juggling Stripe, Wise, a crypto wallet, and a spreadsheet. CreatorPay unifies
              invoicing, payouts, splits, and analytics into a single, clean ledger built for the
              way creators actually earn.
            </p>
          </div>

          <div className="grid md:grid-cols-3 border-l border-t border-[#262626]">
            {[
              { icon: Zap, t: "Smart invoicing", d: "Branded invoices in any currency, with Stripe-powered card or stablecoin checkout — plus AI follow-ups." },
              { icon: Globe, t: "Global payouts", d: "ACH, wire, USDC, or USDT. Transparent FX, no surprise spreads." },
              { icon: GitBranch, t: "Revenue splits", d: "Auto-distribute earnings to collaborators by percentage. Every cent tracked." },
              { icon: Wallet, t: "Unified wallet", d: "Invoice income + platform earnings stream into one balance, one statement." },
              { icon: ShieldCheck, t: "Tax-ready", d: "Live tax summaries by year and platform. Export to CSV in one click." },
              { icon: Sparkles, t: "AI co-pilot", d: "Forecast revenue and draft client follow-ups with Claude built-in." },
            ].map(({ icon: Icon, t, d }) => (
              <div key={t} className="p-8 border-r border-b border-[#262626] hover:bg-[#121212] transition-colors">
                <Icon size={20} strokeWidth={1.5} className="text-white" />
                <div className="mt-6 font-display text-xl tracking-tight">{t}</div>
                <p className="text-zinc-400 text-sm mt-3 leading-relaxed">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="border-b border-[#262626]">
        <div className="max-w-7xl mx-auto px-6 py-24">
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-4">How it works</div>
          <h2 className="font-display text-4xl md:text-5xl tracking-tighter mb-12">Four steps. One ledger.</h2>
          <div className="grid md:grid-cols-4 gap-px bg-[#262626] border border-[#262626]">
            {[
              { n: "01", t: "Connect", d: "Sign in with Google and link YouTube, Twitch, Stripe." },
              { n: "02", t: "Invoice", d: "Build, send, and let clients pay with card or crypto." },
              { n: "03", t: "Split", d: "Set percentages once. Collaborators get paid automatically." },
              { n: "04", t: "Cash out", d: "Withdraw to bank (ACH/wire) or stablecoins instantly." },
            ].map((s) => (
              <div key={s.n} className="bg-[#0A0A0A] p-8">
                <div className="font-mono text-xs text-zinc-500">{s.n}</div>
                <div className="font-display text-xl mt-4 tracking-tight">{s.t}</div>
                <p className="text-zinc-400 text-sm mt-3">{s.d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="border-b border-[#262626]">
        <div className="max-w-7xl mx-auto px-6 py-24 text-center">
          <h2 className="font-display text-4xl md:text-6xl tracking-tighter">
            Your money. <span className="text-zinc-500">All of it.</span> In one place.
          </h2>
          <button
            onClick={onCTA}
            data-testid="footer-cta-btn"
            className="mt-10 bg-white text-black px-8 py-3.5 rounded-md text-sm font-medium hover:bg-zinc-200 inline-flex items-center gap-2"
          >
            {user ? "Open dashboard" : "Start with Google"}
            <ArrowRight size={14} strokeWidth={2.5} />
          </button>
          <div className="mt-6 text-xs text-zinc-500 uppercase tracking-[0.2em]">No credit card. Sandbox-ready.</div>
        </div>
      </section>

      <footer className="py-10">
        <div className="max-w-7xl mx-auto px-6 flex items-center justify-between text-xs text-zinc-500">
          <div>© 2026 CreatorPay</div>
          <div className="font-mono">v0.1.0</div>
        </div>
      </footer>
    </div>
  );
};

export default Landing;
