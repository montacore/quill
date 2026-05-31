import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Check, Loader2, ArrowLeft } from "lucide-react";
import PageHeader from "@/components/PageHeader";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { toast } from "sonner";

const ORDER = ["free", "pro", "team"];

const Pricing = () => {
  const { user, loading } = useAuth();
  const navigate = useNavigate();
  const [plans, setPlans] = useState(null);
  const [busyTier, setBusyTier] = useState(null);
  const [portalBusy, setPortalBusy] = useState(false);

  const currentTier = user ? (user?.subscription_tier || "free") : null;

  useEffect(() => {
    api.get("/billing/plans").then((r) => setPlans(r.data)).catch(() => {});
  }, []);

  const checkout = async (tier) => {
    if (!user) {
      navigate("/");
      return;
    }
    setBusyTier(tier);
    try {
      const r = await api.post("/billing/create-checkout-session", {
        tier,
        origin_url: window.location.origin,
      });
      window.location.href = r.data.url;
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Couldn't start checkout");
      setBusyTier(null);
    }
  };

  const openPortal = async () => {
    setPortalBusy(true);
    try {
      const r = await api.post("/billing/portal", {
        origin_url: window.location.origin,
        return_url: `${window.location.origin}/settings`,
      });
      window.location.href = r.data.url;
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Couldn't open portal");
      setPortalBusy(false);
    }
  };

  if (loading || !plans) {
    return (
      <div className="min-h-screen bg-[#0A0A0A] text-zinc-400 flex items-center justify-center">
        <Loader2 className="animate-spin" size={20} />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white" data-testid="pricing-page">
      {!user && (
        <div className="px-8 pt-6">
          <button
            onClick={() => navigate("/")}
            data-testid="pricing-back-home"
            className="inline-flex items-center gap-2 text-xs uppercase tracking-[0.22em] text-zinc-500 hover:text-white transition-colors"
          >
            <ArrowLeft size={12} /> Back
          </button>
        </div>
      )}

      <PageHeader
        overline="Plans"
        title="Pricing"
        description="Lumen is free forever for getting started. Upgrade when you outgrow it."
        actions={
          user && currentTier !== "free" ? (
            <button
              onClick={openPortal}
              disabled={portalBusy}
              data-testid="manage-subscription-btn"
              className="px-4 py-2 rounded-md text-sm border border-[#262626] hover:border-white text-zinc-300 hover:text-white inline-flex items-center gap-2 disabled:opacity-50"
            >
              {portalBusy ? <Loader2 size={14} className="animate-spin" /> : null}
              Manage subscription
            </button>
          ) : null
        }
      />

      <div className="p-8 grid md:grid-cols-3 gap-6 max-w-6xl">
        {ORDER.map((key, idx) => {
          const p = plans[key];
          if (!p) return null;
          const isCurrent = currentTier === key;
          const isFree = key === "free";
          const accent = key === "pro";

          return (
            <motion.section
              key={key}
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, delay: idx * 0.08 }}
              data-testid={`plan-card-${key}`}
              className={`relative border p-6 flex flex-col ${
                accent
                  ? "border-white/80 bg-[#0E0E0E]"
                  : "border-[#262626] bg-[#0A0A0A]"
              }`}
            >
              {accent && (
                <div
                  className="absolute -top-2.5 left-6 bg-white text-black text-[10px] uppercase tracking-[0.22em] px-2 py-0.5"
                  data-testid="plan-recommended-badge"
                >
                  Recommended
                </div>
              )}

              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
                {p.name}
              </div>
              <div className="mt-4 flex items-baseline gap-1">
                <div className="font-display text-5xl tracking-tighter">
                  ${p.price_usd}
                </div>
                <div className="text-sm text-zinc-500">/mo</div>
              </div>

              <ul className="mt-6 space-y-2 flex-1">
                {p.features.map((f, i) => (
                  <li
                    key={i}
                    className="flex items-start gap-2 text-sm text-zinc-300"
                  >
                    <Check
                      size={14}
                      className="mt-0.5 text-emerald-400 shrink-0"
                      strokeWidth={2.5}
                    />
                    <span>{f}</span>
                  </li>
                ))}
              </ul>

              <div className="mt-8">
                {isCurrent ? (
                  <div
                    className="w-full text-center py-3 text-xs uppercase tracking-[0.22em] text-zinc-500 border border-[#262626]"
                    data-testid={`plan-current-${key}`}
                  >
                    Current plan
                  </div>
                ) : isFree ? (
                  <div
                    className="w-full text-center py-3 text-xs uppercase tracking-[0.22em] text-zinc-500"
                    data-testid={`plan-free-note`}
                  >
                    No card required
                  </div>
                ) : (
                  <button
                    onClick={() => checkout(key)}
                    disabled={busyTier === key}
                    data-testid={`upgrade-${key}-btn`}
                    className={`w-full py-3 rounded-md text-sm font-medium inline-flex items-center justify-center gap-2 transition-colors disabled:opacity-50 ${
                      accent
                        ? "bg-white text-black hover:bg-zinc-200"
                        : "border border-[#262626] hover:border-white text-zinc-200 hover:text-white"
                    }`}
                  >
                    {busyTier === key && (
                      <Loader2 size={14} className="animate-spin" />
                    )}
                    {user ? `Upgrade to ${p.name}` : "Sign in to upgrade"}
                  </button>
                )}
              </div>
            </motion.section>
          );
        })}
      </div>

      <div className="px-8 pb-16 max-w-3xl text-xs text-zinc-500 leading-relaxed">
        Billed monthly in USD via Stripe. Cancel any time from the customer portal.
        Lumen's invoice flow remains direct-wallet crypto — your subscription only
        unlocks platform features.
      </div>
    </div>
  );
};

export default Pricing;
