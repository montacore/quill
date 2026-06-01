import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import PageHeader from "@/components/PageHeader";
import { Switch } from "@/components/ui/switch";
import { ShieldCheck, Sparkles, Loader2, Bell, ExternalLink, Bitcoin, Copy, Trash2, Upload, X, Palette, Lock } from "lucide-react";
import { toast } from "sonner";

const COUNTRIES = ["US", "CA", "GB", "DE", "FR", "IN", "AU", "BR", "JP", "SG", "NL"];
const CURRENCIES = ["USD", "EUR", "GBP", "INR", "CAD", "AUD"];

const TIER_LABEL = { free: "Free", pro: "Pro", team: "Team" };

const THEMES = [
  { id: "mono",       label: "Mono",       blurb: "Editorial. Razor-thin rules, restrained type." },
  { id: "atelier",    label: "Atelier",    blurb: "Warm ivory, soft serifs, hand-finished feel." },
  { id: "manuscript", label: "Manuscript", blurb: "Cream paper, copperplate accents, classical." },
  { id: "modernist",  label: "Modernist",  blurb: "Bold grid, oversized numerals, swiss precision." },
];

const LOGO_MAX_BYTES = 500 * 1024; // matches backend cap
const HEX_RE = /^#[0-9A-Fa-f]{6}$/;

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
  const [brand, setBrand] = useState({
    tax_id: user?.tax_id || "",
    brand_color: user?.brand_color || "#E8E8E8",
    logo_url: user?.logo_url || "",
    invoice_theme: user?.invoice_theme || "mono",
  });
  const [brandBusy, setBrandBusy] = useState(false);
  const [logoErr, setLogoErr] = useState("");
  const [prefs, setPrefs] = useState({
    payment_received: user?.notification_prefs?.payment_received ?? true,
    client_receipts: user?.notification_prefs?.client_receipts ?? true,
    split_scheduled: user?.notification_prefs?.split_scheduled ?? true,
  });
  const [busy, setBusy] = useState(false);
  const [prefsBusy, setPrefsBusy] = useState(false);
  const [billingStatus, setBillingStatus] = useState(null);
  const [purgeBusy, setPurgeBusy] = useState(false);
  const [purgeConfirm, setPurgeConfirm] = useState(false);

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

  // Pull live subscription status (tier, expiry, pending crypto invoice) from backend.
  // Poll every 6s while a pending crypto invoice exists so confirmations & banner stay fresh.
  useEffect(() => {
    let cancelled = false;
    let timer = null;
    const fetchStatus = async () => {
      try {
        const r = await api.get("/billing/status");
        if (cancelled) return;
        setBillingStatus(r.data);
        if (r.data?.pending_invoice) {
          timer = setTimeout(fetchStatus, 6000);
        }
      } catch { /* swallow */ }
    };
    fetchStatus();
    return () => { cancelled = true; if (timer) clearTimeout(timer); };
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

  // ---- Branding (Pro/Team monetization) ----
  const isPaidTier = (user?.subscription_tier || "free") !== "free";

  const onLogoFile = (file) => {
    setLogoErr("");
    if (!file) return;
    if (!/^image\/(png|jpe?g|svg\+xml|webp|gif)$/.test(file.type)) {
      setLogoErr("Use PNG, JPG, SVG, WEBP or GIF.");
      return;
    }
    if (file.size > LOGO_MAX_BYTES) {
      setLogoErr(`Logo too large — ${Math.round(file.size / 1024)}KB, max 500KB.`);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || "");
      // Final length check against base64 expansion
      if (dataUrl.length > LOGO_MAX_BYTES) {
        setLogoErr("Encoded logo exceeds 500KB. Please compress and retry.");
        return;
      }
      setBrand((b) => ({ ...b, logo_url: dataUrl }));
    };
    reader.onerror = () => setLogoErr("Couldn't read that file.");
    reader.readAsDataURL(file);
  };

  const saveBrand = async () => {
    if (brand.brand_color && !HEX_RE.test(brand.brand_color)) {
      toast.error("Brand color must be a #RRGGBB hex value");
      return;
    }
    setBrandBusy(true);
    try {
      await api.put("/profile", {
        tax_id: brand.tax_id || null,
        brand_color: brand.brand_color || null,
        logo_url: brand.logo_url || null,
        invoice_theme: brand.invoice_theme || "mono",
      });
      await refresh();
      toast.success("Branding saved — invoices will reflect this immediately.");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Couldn't save branding");
    } finally {
      setBrandBusy(false);
    }
  };

  const purgeLegacy = async () => {
    setPurgeBusy(true);
    try {
      const r = await api.delete("/wallet/purge-legacy");
      const total =
        (r.data?.wallet_entries_deleted || 0) +
        (r.data?.platform_revenue_deleted || 0);
      toast.success(
        total > 0
          ? `Removed ${total} legacy revenue ${total === 1 ? "row" : "rows"}.`
          : "No legacy data found — you're already clean."
      );
      setPurgeConfirm(false);
    } catch {
      toast.error("Couldn't purge legacy data. Try again in a moment.");
    } finally {
      setPurgeBusy(false);
    }
  };

  const togglePref = async (key, value) => {    const next = { ...prefs, [key]: value };
    setPrefs(next);
    setPrefsBusy(true);
    try {
      await api.put("/profile", { notification_prefs: next });
      await refresh();
      toast.success("Notification preferences updated");
    } catch {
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

  const tier = user?.subscription_tier || "free";
  const isPaid = tier !== "free";
  const expiry = formatExpiry(billingStatus?.current_period_end);
  const pending = billingStatus?.pending_invoice;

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

        <section
          className="md:col-span-7 border border-[#262626] p-6"
          data-testid="branding-section"
        >
          <div className="flex items-center justify-between mb-5">
            <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.22em] text-zinc-500">
              <Palette size={12} /> Branding & Invoice Theme
            </div>
            {!isPaidTier && (
              <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-[0.22em] text-amber-300/80">
                <Lock size={11} /> Pro / Team
              </div>
            )}
          </div>

          <p className="text-xs text-zinc-500 mb-6 leading-relaxed">
            Stamp every invoice and public payment page with your own mark — tax ID, logo,
            accent color, and one of four hand-crafted invoice themes. Free invoices carry
            a small <span className="text-zinc-300">Drafted with Quill</span> signature;
            upgrade to remove it.
          </p>

          <fieldset
            disabled={!isPaidTier}
            className={!isPaidTier ? "opacity-60 pointer-events-none" : ""}
          >
            <div className="grid grid-cols-2 gap-3 mb-4">
              <label className="block">
                <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2 flex items-center gap-1.5">
                  <span>Tax ID / VAT</span>
                  <span
                    className="text-[9px] text-zinc-600 normal-case tracking-normal"
                    data-testid="tax-id-hint"
                  >
                    · EIN, VAT, ABN, GSTIN — any ID printed on your invoices
                  </span>
                </div>
                <input
                  value={brand.tax_id}
                  onChange={(e) => setBrand({ ...brand, tax_id: e.target.value })}
                  placeholder="e.g. 12-3456789 (US EIN) or EU-VAT-123456789"
                  data-testid="tax-id-input"
                  className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-white"
                />
              </label>
              <label className="block">
                <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">
                  Brand color
                </div>
                <div className="flex gap-2">
                  <input
                    type="color"
                    value={HEX_RE.test(brand.brand_color) ? brand.brand_color : "#E8E8E8"}
                    onChange={(e) =>
                      setBrand({ ...brand, brand_color: e.target.value.toUpperCase() })
                    }
                    data-testid="brand-color-picker"
                    aria-label="Brand color picker"
                    className="w-10 h-10 bg-[#0A0A0A] border border-[#262626] cursor-pointer"
                  />
                  <input
                    value={brand.brand_color}
                    onChange={(e) =>
                      setBrand({ ...brand, brand_color: e.target.value })
                    }
                    placeholder="#RRGGBB"
                    data-testid="brand-color-input"
                    className="flex-1 bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-white"
                  />
                </div>
              </label>
            </div>

            <div className="mb-6">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">
                Logo
              </div>
              <div className="flex items-start gap-4">
                <div
                  className="w-20 h-20 border border-[#262626] bg-[#0A0A0A] flex items-center justify-center overflow-hidden shrink-0"
                  data-testid="logo-preview"
                >
                  {brand.logo_url ? (
                    <img
                      src={brand.logo_url}
                      alt="Brand logo preview"
                      className="max-w-full max-h-full object-contain"
                    />
                  ) : (
                    <span className="text-[9px] uppercase tracking-[0.22em] text-zinc-600">
                      No logo
                    </span>
                  )}
                </div>
                <div className="flex-1">
                  <label
                    className="inline-flex items-center gap-2 border border-[#262626] hover:border-white text-zinc-300 hover:text-white text-xs px-3 py-2 rounded-md cursor-pointer"
                    data-testid="logo-upload-label"
                  >
                    <Upload size={12} />
                    {brand.logo_url ? "Replace logo" : "Upload logo"}
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/svg+xml,image/webp,image/gif"
                      onChange={(e) => onLogoFile(e.target.files?.[0])}
                      data-testid="logo-upload-input"
                      className="hidden"
                    />
                  </label>
                  {brand.logo_url && (
                    <button
                      type="button"
                      onClick={() => setBrand({ ...brand, logo_url: "" })}
                      data-testid="logo-remove-btn"
                      className="ml-2 inline-flex items-center gap-1 text-[11px] text-zinc-500 hover:text-red-300"
                    >
                      <X size={11} /> Remove
                    </button>
                  )}
                  <div className="text-[10px] text-zinc-500 mt-2">
                    PNG, JPG, SVG, WEBP or GIF · max 500KB. Embedded as base64 on every invoice.
                  </div>
                  {logoErr && (
                    <div
                      data-testid="logo-error"
                      className="text-[11px] text-red-300 mt-1"
                    >
                      {logoErr}
                    </div>
                  )}
                </div>
              </div>
            </div>

            <div className="mb-5">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">
                Invoice theme
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                {THEMES.map((t) => {
                  const active = brand.invoice_theme === t.id;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setBrand({ ...brand, invoice_theme: t.id })}
                      data-testid={`theme-card-${t.id}`}
                      aria-pressed={active}
                      className={`text-left p-3 border transition-colors ${
                        active
                          ? "border-white bg-white/[0.03]"
                          : "border-[#262626] hover:border-zinc-600"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <div className="text-sm text-white">{t.label}</div>
                        {active && (
                          <div className="text-[9px] uppercase tracking-[0.22em] text-emerald-400">
                            Selected
                          </div>
                        )}
                      </div>
                      <div className="text-[11px] text-zinc-500 leading-relaxed">
                        {t.blurb}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <button
              onClick={saveBrand}
              disabled={brandBusy || !isPaidTier}
              data-testid="save-brand-btn"
              className="bg-white text-black text-sm font-medium px-4 py-2.5 rounded-md hover:bg-zinc-200 disabled:opacity-50 inline-flex items-center gap-2"
            >
              {brandBusy && <Loader2 size={14} className="animate-spin" />}
              {brandBusy ? "Saving…" : "Save branding"}
            </button>
          </fieldset>

          {!isPaidTier && (
            <div
              className="mt-5 pt-5 border-t border-[#262626] flex items-center justify-between gap-4"
              data-testid="branding-paywall-cta"
            >
              <div className="text-[11px] text-zinc-500 leading-relaxed">
                Unlock branding, themes, unlimited invoices, and remove the Quill signature.
              </div>
              <a
                href="/pricing"
                data-testid="branding-upgrade-link"
                className="bg-white text-black text-xs font-medium px-3 py-2 rounded-md hover:bg-zinc-200 inline-flex items-center gap-1.5 shrink-0"
              >
                Upgrade
              </a>
            </div>
          )}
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
              <Sparkles size={16} className={isPaid ? "text-emerald-400" : "text-zinc-500"} />
              <span data-testid="subscription-tier-label">
                Quill {TIER_LABEL[tier]}
              </span>
              {billingStatus?.status && isPaid && (
                <span className="text-[10px] uppercase tracking-[0.18em] text-zinc-500">· {billingStatus.status}</span>
              )}
            </div>

            {isPaid && expiry && (
              <div className="mt-3 text-xs text-zinc-500" data-testid="subscription-expiry">
                Renews/expires <span className="text-zinc-300">{expiry}</span>
                {billingStatus?.subscription_chain && (
                  <> · paid in <span className="text-zinc-300 uppercase">{billingStatus.subscription_chain}</span></>
                )}
              </div>
            )}

            {pending && (
              <div
                className="mt-4 border border-amber-500/40 bg-amber-500/5 p-3 text-[11px] text-amber-200"
                data-testid="pending-sub-invoice-banner"
              >
                <div className="font-medium">
                  {pending.status === "detected"
                    ? "Payment detected · counting confirmations"
                    : "Open subscription invoice"}
                </div>
                <div className="text-amber-300/80 mt-1">
                  {pending.amount_crypto} {pending.chain.toUpperCase()}
                  {" "}for Quill {TIER_LABEL[pending.tier]} · {pending.interval}
                </div>
                <button
                  onClick={() => navigate(`/checkout/${pending.sub_invoice_id}`)}
                  data-testid="resume-checkout-btn"
                  className="mt-3 inline-flex items-center gap-1.5 text-amber-100 hover:text-white text-[11px] uppercase tracking-[0.22em]"
                >
                  Resume checkout <ExternalLink size={11} />
                </button>
              </div>
            )}

            <div className="mt-4 flex gap-2 flex-wrap">
              {!isPaid ? (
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

            {billingStatus?.platform_wallets && (
              <div
                className="mt-5 pt-4 border-t border-[#262626]"
                data-testid="platform-wallets-block"
              >
                <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">
                  Platform wallets
                </div>
                <p className="text-[11px] text-zinc-500 leading-relaxed mb-3">
                  Subscription payments land directly at these self-custody addresses.
                  Quill never holds your funds.
                </p>
                <div className="space-y-2">
                  {["eth", "btc"].map((c) => {
                    const addr = billingStatus.platform_wallets[c];
                    if (!addr) return null;
                    return (
                      <div
                        key={c}
                        className="flex items-center gap-2 text-[11px]"
                        data-testid={`platform-wallet-${c}`}
                      >
                        <Bitcoin
                          size={12}
                          className={c === "btc" ? "text-amber-400" : "text-zinc-500"}
                        />
                        <span className="text-zinc-500 uppercase w-7">{c}</span>
                        <span className="font-mono text-zinc-300 truncate flex-1">{addr}</span>
                        <button
                          onClick={() => {
                            navigator.clipboard.writeText(addr);
                            toast.success(`${c.toUpperCase()} address copied`);
                          }}
                          title="Copy address"
                          aria-label={`Copy ${c.toUpperCase()} platform wallet address`}
                          data-testid={`copy-platform-wallet-${c}`}
                          className="p-1 text-zinc-500 hover:text-white"
                        >
                          <Copy size={11} strokeWidth={2} />
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          <div className="border border-[#262626] p-6">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-3">Identity</div>
            <p className="text-[11px] text-zinc-500 leading-relaxed mb-3">
              Quill is non-custodial — funds flow straight from your client to your wallet,
              so you don't need to hand us any KYC documents to get paid.
            </p>
            <div className="flex items-center gap-2 text-sm">
              <ShieldCheck size={16} className="text-emerald-400" />
              <span>Non-custodial · no KYC required</span>
            </div>
          </div>

          <div
            className="border border-red-900/40 bg-red-950/10 p-6"
            data-testid="danger-zone-card"
          >
            <div className="text-[10px] uppercase tracking-[0.22em] text-red-400/80 mb-3">
              Danger zone
            </div>
            <div className="text-sm text-zinc-200 mb-1">Purge legacy revenue data</div>
            <p className="text-[11px] text-zinc-500 leading-relaxed mb-4">
              Removes seeded YouTube, Twitch, and Patreon revenue rows from your wallet
              history. Real invoice payments and payouts are never touched. This can't
              be undone.
            </p>
            {!purgeConfirm ? (
              <button
                onClick={() => setPurgeConfirm(true)}
                disabled={purgeBusy}
                data-testid="open-purge-legacy-btn"
                className="border border-red-900/60 hover:border-red-500 text-red-300 hover:text-red-200 text-sm px-4 py-2 rounded-md inline-flex items-center gap-2 disabled:opacity-50"
              >
                <Trash2 size={14} />
                Purge legacy data
              </button>
            ) : (
              <div
                className="flex flex-wrap items-center gap-3"
                data-testid="purge-legacy-confirm"
              >
                <span className="text-[11px] text-red-300">
                  Are you sure? This deletes all simulated platform revenue.
                </span>
                <button
                  onClick={purgeLegacy}
                  disabled={purgeBusy}
                  data-testid="confirm-purge-legacy-btn"
                  className="bg-red-600 hover:bg-red-500 text-white text-sm px-4 py-2 rounded-md inline-flex items-center gap-2 disabled:opacity-60"
                >
                  {purgeBusy && <Loader2 size={14} className="animate-spin" />}
                  Yes, delete
                </button>
                <button
                  onClick={() => setPurgeConfirm(false)}
                  disabled={purgeBusy}
                  data-testid="cancel-purge-legacy-btn"
                  className="text-sm px-3 py-2 rounded-md text-zinc-400 hover:text-white"
                >
                  Cancel
                </button>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};

export default Settings;
