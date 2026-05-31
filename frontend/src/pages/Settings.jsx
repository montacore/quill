import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import PageHeader from "@/components/PageHeader";
import { Switch } from "@/components/ui/switch";
import { ShieldCheck, Sparkles, Loader2, Bell, ExternalLink } from "lucide-react";
import { toast } from "sonner";

const COUNTRIES = ["US", "CA", "GB", "DE", "FR", "IN", "AU", "BR", "JP", "SG", "NL"];
const CURRENCIES = ["USD", "EUR", "GBP", "INR", "CAD", "AUD"];

const TIER_LABEL = { free: "Free", pro: "Pro", team: "Team" };

const formatExpiry = (iso) => {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: "numeric", month: "short", day: "numeric",
    });
  } catch {
    return null;
  }
};

const Settings = () => {
  const { user, refresh } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    business_name: user?.business_name || "",
    country: user?.country || "US",
    default_currency: user?.default_currency || "USD",
    crypto_address: user?.crypto_address || "",
  });
  const [prefs, setPrefs] = useState({
    payment_received: user?.notification_prefs?.payment_received ?? true,
    client_receipts: user?.notification_prefs?.client_receipts ?? true,
    split_scheduled: user?.notification_prefs?.split_scheduled ?? true,
  });
  const [busy, setBusy] = useState(false);
  const [prefsBusy, setPrefsBusy] = useState(false);
  const [billingStatus, setBillingStatus] = useState(null);

  // Keep prefs UI in sync when the user record refreshes.
  useEffect(() => {
    if (user?.notification_prefs) {
      setPrefs({
        payment_received: user.notification_prefs.payment_received ?? true,
        client_receipts: user.notification_prefs.client_receipts ?? true,
        split_scheduled: user.notification_prefs.split_scheduled ?? true,
      });
    }
  }, [user?.notification_prefs]);

  // Pull live subscription status (tier, expiry, pending invoice) from backend.
  useEffect(() => {
    let cancelled = false;
    api.get("/billing/status")
      .then((r) => { if (!cancelled) setBillingStatus(r.data); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [user?.subscription_tier]);

  const save = async () => {
    setBusy(true);
    try {
      await api.put("/profile", form);
      await refresh();
      toast.success("Profile saved");
    } catch (e) {
      toast.error("Failed to save");
    } finally {
      setBusy(false);
    }
  };

  const verify = async () => {
    await api.post("/profile/kyc");
    await refresh();
    toast.success("KYC verified (demo)");
  };

  const togglePref = async (key, value) => {
    const next = { ...prefs, [key]: value };
    setPrefs(next);
    setPrefsBusy(true);
    try {
      await api.put("/profile", { notification_prefs: next });
      await refresh();
      toast.success("Notification preferences updated");
    } catch {
      // revert on failure
      setPrefs(prefs);
      toast.error("Couldn't update preferences");
    } finally {
      setPrefsBusy(false);
    }
  };

  const PREF_ROWS = [
    {
      key: "payment_received",
      title: "Money-in alerts",
      desc: "Email me when a client's crypto payment confirms on-chain.",
      testid: "pref-payment-received",
    },
    {
      key: "client_receipts",
      title: "Client receipts",
      desc: "Send your clients an automatic payment-confirmed receipt.",
      testid: "pref-client-receipts",
    },
    {
      key: "split_scheduled",
      title: "Collaborator split alerts",
      desc: "Notify collaborators when their revenue split is scheduled.",
      testid: "pref-split-scheduled",
    },
  ];

  return (
    <div data-testid="settings-page">
      <PageHeader overline="Account" title="Settings" description="Manage your profile, currency defaults, and KYC." />

      <div className="p-8 grid md:grid-cols-12 gap-8">
        <section className="md:col-span-7 border border-[#262626] p-6">
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-5">Profile</div>
          <div className="space-y-4">
            <label className="block">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Business name</div>
              <input value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                data-testid="business-name-input"
                className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm focus:outline-none focus:border-white" />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Country</div>
                <select value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })}
                  data-testid="country-select"
                  className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm focus:outline-none focus:border-white">
                  {COUNTRIES.map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
              <label className="block">
                <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Default currency</div>
                <select value={form.default_currency} onChange={(e) => setForm({ ...form, default_currency: e.target.value })}
                  data-testid="currency-select"
                  className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm focus:outline-none focus:border-white">
                  {CURRENCIES.map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
            </div>
            <label className="block">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Crypto wallet address</div>
              <input value={form.crypto_address} onChange={(e) => setForm({ ...form, crypto_address: e.target.value })}
                placeholder="0x..."
                data-testid="crypto-address-input"
                className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-white" />
            </label>
            <button onClick={save} disabled={busy} data-testid="save-profile-btn"
              className="bg-white text-black text-sm font-medium px-4 py-2.5 rounded-md hover:bg-zinc-200 disabled:opacity-50">
              {busy ? "Saving…" : "Save profile"}
            </button>
          </div>
        </section>

        <section className="md:col-span-7 border border-[#262626] p-6" data-testid="notifications-section">
          <div className="flex items-center justify-between mb-5">
            <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.22em] text-zinc-500">
              <Bell size={12} /> Notifications
            </div>
            {prefsBusy && <Loader2 size={14} className="animate-spin text-zinc-500" />}
          </div>
          <p className="text-xs text-zinc-500 mb-5 leading-relaxed">
            Quill watches your wallet and fires transactional emails the moment a payment confirms on-chain. Toggle anything you don't want.
          </p>
          <div className="divide-y divide-[#262626]">
            {PREF_ROWS.map((row) => (
              <div key={row.key} className="flex items-start justify-between gap-6 py-4">
                <div>
                  <div className="text-sm text-white">{row.title}</div>
                  <div className="text-xs text-zinc-500 mt-1 max-w-md">{row.desc}</div>
                </div>
                <Switch
                  data-testid={row.testid}
                  checked={prefs[row.key]}
                  disabled={prefsBusy}
                  onCheckedChange={(v) => togglePref(row.key, v)}
                />
              </div>
            ))}
          </div>
        </section>

        <section className="md:col-span-5 space-y-6">
          <div className="border border-[#262626] p-6">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-3">Identity</div>
            <div className="text-sm text-zinc-300">{user?.email}</div>
            <div className="text-xs text-zinc-500 mt-1">User ID <span className="font-mono">{user?.user_id}</span></div>
          </div>
          <div className="border border-[#262626] p-6" data-testid="subscription-card">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-3">Subscription</div>
            <div className="flex items-center gap-2 text-sm">
              <Sparkles size={16} className={user?.subscription_tier && user.subscription_tier !== "free" ? "text-emerald-400" : "text-zinc-500"} />
              <span data-testid="subscription-tier-label">
                Quill {TIER_LABEL[user?.subscription_tier || "free"]}
              </span>
              {user?.subscription_status && (
                <span className="text-[10px] uppercase tracking-[0.18em] text-zinc-500">· {user.subscription_status}</span>
              )}
            </div>
            <div className="mt-4 flex gap-2 flex-wrap">
              {(user?.subscription_tier || "free") === "free" ? (
                <a href="/pricing" data-testid="upgrade-link"
                  className="bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200 inline-flex items-center gap-2">
                  Upgrade plan
                </a>
              ) : (
                <button onClick={openPortal} disabled={portalBusy} data-testid="settings-manage-subscription-btn"
                  className="border border-[#262626] hover:border-white text-zinc-300 hover:text-white text-sm px-4 py-2 rounded-md inline-flex items-center gap-2 disabled:opacity-50">
                  {portalBusy ? <Loader2 size={14} className="animate-spin" /> : null}
                  Manage subscription
                </button>
              )}
            </div>
          </div>
          <div className="border border-[#262626] p-6">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-3">KYC verification</div>
            <div className="flex items-center gap-2 text-sm">
              <ShieldCheck size={16} className={user?.kyc_status === "verified" ? "text-emerald-400" : "text-zinc-500"} />
              <span className="capitalize">{user?.kyc_status || "pending"}</span>
            </div>
            {user?.kyc_status !== "verified" && (
              <button onClick={verify} data-testid="verify-kyc-btn"
                className="mt-4 bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200">
                Verify identity (demo)
              </button>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};

export default Settings;
 text-amber-200"
                data-testid="pending-sub-invoice-banner"
              >
                <div className="font-medium">
                  {billingStatus.pending_invoice.status === "detected"
                    ? "Payment detected · counting confirmations"
                    : "Open subscription invoice"}
                </div>
                <div className="text-amber-300/80 mt-1">
                  {billingStatus.pending_invoice.amount_crypto} {billingStatus.pending_invoice.chain.toUpperCase()}
                  {" "}for Quill {TIER_LABEL[billingStatus.pending_invoice.tier]} · {billingStatus.pending_invoice.interval}
                </div>
                <button
                  onClick={() => navigate(`/checkout/${billingStatus.pending_invoice.sub_invoice_id}`)}
                  data-testid="resume-checkout-btn"
                  className="mt-3 inline-flex items-center gap-1.5 text-amber-100 hover:text-white text-[11px] uppercase tracking-[0.22em]"
                >
                  Resume checkout <ExternalLink size={11} />
                </button>
              </div>
            )}

            <div className="mt-4 flex gap-2 flex-wrap">
              {(user?.subscription_tier || "free") === "free" ? (
                <a href="/pricing" data-testid="upgrade-link"
                  className="bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200 inline-flex items-center gap-2">
                  Upgrade plan
                </a>
              ) : (
                <a href="/pricing" data-testid="settings-manage-subscription-btn"
                  className="border border-[#262626] hover:border-white text-zinc-300 hover:text-white text-sm px-4 py-2 rounded-md inline-flex items-center gap-2">
                  Change plan
                </a>
              )}
            </div>
          </div>
          <div className="border border-[#262626] p-6">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-3">KYC verification</div>
            <div className="flex items-center gap-2 text-sm">
              <ShieldCheck size={16} className={user?.kyc_status === "verified" ? "text-emerald-400" : "text-zinc-500"} />
              <span className="capitalize">{user?.kyc_status || "pending"}</span>
            </div>
            {user?.kyc_status !== "verified" && (
              <button onClick={verify} data-testid="verify-kyc-btn"
                className="mt-4 bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200">
                Verify identity (demo)
              </button>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};

export default Settings;
