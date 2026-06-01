import React, { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { QRCodeSVG } from "qrcode.react";
import { Copy, Check, Wallet, Send, Loader2, Link2, FileDown, Linkedin } from "lucide-react";
import { api, API, fmtMoney, fmtDate } from "@/lib/api";
import { toast } from "sonner";

const truncate = (s) => (s && s.length > 16 ? `${s.slice(0, 8)}…${s.slice(-6)}` : s);

const WhatsAppIcon = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M.057 24l1.687-6.163a11.867 11.867 0 01-1.587-5.946C.16 5.335 5.495 0 12.05 0a11.82 11.82 0 018.413 3.488 11.82 11.82 0 013.48 8.414c-.003 6.554-5.338 11.892-11.893 11.892a11.9 11.9 0 01-5.688-1.448L.057 24zm6.597-3.807c1.676.995 3.276 1.591 5.392 1.592 5.448 0 9.886-4.434 9.889-9.885.002-5.462-4.415-9.89-9.881-9.892-5.452 0-9.887 4.434-9.889 9.884-.001 2.225.651 3.891 1.746 5.634l-.999 3.648 3.742-.981zm11.387-5.464c-.074-.124-.272-.198-.57-.347-.297-.149-1.758-.868-2.031-.967-.272-.099-.47-.149-.669.149-.198.297-.768.967-.941 1.165-.173.198-.347.223-.644.074-.297-.149-1.255-.462-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.297-.347.446-.521.151-.172.2-.296.3-.495.099-.198.05-.372-.025-.521-.075-.148-.669-1.611-.916-2.206-.242-.579-.487-.501-.669-.51l-.57-.01c-.198 0-.52.074-.792.372s-1.04 1.016-1.04 2.479 1.065 2.876 1.213 3.074c.149.198 2.095 3.2 5.076 4.487.709.306 1.263.489 1.694.626.712.226 1.36.194 1.872.118.571-.085 1.758-.719 2.006-1.413.248-.695.248-1.29.173-1.414z"/>
  </svg>
);

const TelegramIcon = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M11.944 0A12 12 0 000 12a12 12 0 0012 12 12 12 0 0012-12A12 12 0 0012 0a12 12 0 00-.056 0zm4.962 7.224c.1-.002.321.023.465.14a.506.506 0 01.171.325c.016.093.036.306.02.472-.18 1.898-.962 6.502-1.36 8.627-.168.9-.499 1.201-.82 1.23-.696.065-1.225-.46-1.9-.902-1.056-.693-1.653-1.124-2.678-1.8-1.185-.78-.417-1.21.258-1.91.177-.184 3.247-2.977 3.307-3.23.007-.032.014-.15-.056-.212s-.174-.041-.249-.024c-.106.024-1.793 1.14-5.061 3.345-.48.33-.913.49-1.302.48-.428-.008-1.252-.241-1.865-.44-.752-.245-1.349-.374-1.297-.789.027-.216.325-.437.893-.663 3.498-1.524 5.83-2.529 6.998-3.014 3.332-1.386 4.025-1.627 4.476-1.635z"/>
  </svg>
);

const XIcon = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>
  </svg>
);

// ───────────────────────────────────────────────────────────────────
// Theme tokens — each theme is a distinct visual language.
// Mirrors the 4 themes available in the PDF renderer (services/pdf.py).
// ───────────────────────────────────────────────────────────────────
const THEMES = {
  mono: {
    page: "bg-[#0A0A0A] text-white",
    surface: "border-[#262626] bg-transparent",
    muted: "text-zinc-500",
    body: "text-zinc-300",
    rule: "border-[#262626]",
    accentRule: "border-[#262626]",
    headingFont: "font-display tracking-tighter",
    numberCls: "text-4xl",
    labelCls: "text-[10px] uppercase tracking-[0.28em] text-zinc-500",
    sectionLabel: "text-[10px] uppercase tracking-[0.22em] text-zinc-500",
    totalCls: "text-white text-2xl",
    payCardCls: "border border-[#262626]",
    addressCls: "bg-[#0A0A0A] border border-[#262626] text-zinc-200",
    inputCls: "bg-[#0A0A0A] border border-[#262626] focus:border-white",
    primaryBtn: "bg-white text-black hover:bg-zinc-200",
    ghostBtn: "border border-[#262626] hover:border-white text-zinc-300 hover:text-white",
    qrFrame: "bg-white p-3 rounded-md",
    notesCls: "text-zinc-400 border-l-2 border-[#262626] pl-4",
    footerCls: "text-zinc-600",
    bannerPaid: "border-emerald-500/30 bg-emerald-500/5 text-emerald-400",
    bannerPending: "border-amber-500/30 bg-amber-500/5 text-amber-400",
    sealRing: "rgba(255,255,255,0.55)",
    sealInk: "rgba(255,255,255,0.78)",
    bgAccent: false,
  },
  atelier: {
    page: "bg-[#0E0B08] text-[#f1e7d5]",
    surface: "border-[#3a2f23] bg-transparent",
    muted: "text-[#a89a82]",
    body: "text-[#e7d9c2]",
    rule: "border-[#3a2f23]",
    accentRule: "border-double border-b-[3px]",
    headingFont: "italic",
    numberCls: "text-4xl",
    labelCls: "text-[10px] uppercase tracking-[0.4em]",
    sectionLabel: "text-[9px] uppercase tracking-[0.3em] font-semibold",
    totalCls: "text-3xl italic",
    payCardCls: "border",
    addressCls: "bg-[#15110c] border text-[#f1e7d5]",
    inputCls: "bg-[#15110c] border focus:border-[#f1e7d5]",
    primaryBtn: "bg-[#f1e7d5] text-[#0E0B08] hover:opacity-90",
    ghostBtn: "border hover:opacity-90 text-[#e7d9c2]",
    qrFrame: "bg-[#f1e7d5] p-3",
    notesCls: "italic pl-4 border-l-2",
    footerCls: "italic",
    bannerPaid: "border bg-[#f1e7d5]/5",
    bannerPending: "border bg-amber-500/5 text-amber-300",
    sealRing: "rgba(241,231,213,0.6)",
    sealInk: "rgba(241,231,213,0.85)",
    fontFamily: "Georgia, 'Times New Roman', serif",
    bgAccent: true, // borders/dividers driven by brand color
  },
  manuscript: {
    page: "bg-[#FBF7EC] text-[#231d12]",
    surface: "border-[#d6cfb8] bg-[#FBF7EC]",
    muted: "text-[#8a7f63]",
    body: "text-[#3a3122]",
    rule: "border-[#d6cfb8]",
    accentRule: "border-b border-[#d6cfb8]",
    headingFont: "italic",
    numberCls: "text-4xl",
    labelCls: "text-[10px] uppercase tracking-[0.45em] text-[#8a7f63]",
    sectionLabel: "text-[9px] uppercase tracking-[0.35em] text-[#8a7f63] italic",
    totalCls: "text-3xl italic",
    payCardCls: "border border-[#d6cfb8] bg-[#f7f3e6]",
    addressCls: "bg-[#f7f3e6] border border-[#d6cfb8] text-[#231d12]",
    inputCls: "bg-[#f7f3e6] border border-[#d6cfb8] focus:border-[#231d12]",
    primaryBtn: "bg-[#231d12] text-[#FBF7EC] hover:opacity-90",
    ghostBtn: "border border-[#d6cfb8] hover:border-[#231d12] text-[#3a3122]",
    qrFrame: "bg-white p-3 border border-[#d6cfb8]",
    notesCls: "italic text-[#5a4f3b] bg-[#f7f3e6] border-l-[3px] pl-4 py-3",
    footerCls: "italic text-[#8a7f63]",
    bannerPaid: "border bg-[#f7f3e6]",
    bannerPending: "border border-amber-600/40 bg-amber-50 text-amber-700",
    sealRing: "rgba(35,29,18,0.5)",
    sealInk: "rgba(255,250,235,0.92)",
    fontFamily: "Garamond, Georgia, 'Times New Roman', serif",
    centeredHead: true,
    ornament: true,
    bgAccent: true,
  },
  modernist: {
    page: "bg-white text-[#0a0a0a]",
    surface: "border-[#e5e5e5] bg-white",
    muted: "text-[#777]",
    body: "text-[#1a1a1a]",
    rule: "border-[#e5e5e5]",
    accentRule: "",
    headingFont: "font-black tracking-[-0.04em] uppercase",
    numberCls: "text-5xl",
    labelCls: "text-[10px] uppercase tracking-[0.32em] font-bold",
    sectionLabel: "text-[9px] uppercase tracking-[0.28em] font-bold",
    totalCls: "text-3xl font-black uppercase tracking-tight",
    payCardCls: "border-l-[6px] bg-[#fafafa]",
    addressCls: "bg-white border border-[#e5e5e5] text-[#0a0a0a]",
    inputCls: "bg-white border border-[#e5e5e5] focus:border-[#0a0a0a]",
    primaryBtn: "bg-[#0a0a0a] text-white hover:bg-[#222]",
    ghostBtn: "border border-[#e5e5e5] hover:border-[#0a0a0a] text-[#1a1a1a]",
    qrFrame: "bg-white p-3 border border-[#e5e5e5]",
    notesCls: "bg-[#fafafa] border-l-4 pl-4 py-3 text-[#222]",
    footerCls: "font-bold uppercase tracking-[0.32em] text-[#777]",
    bannerPaid: "border-l-[6px] bg-[#0a0a0a] text-white",
    bannerPending: "border-l-[6px] bg-amber-500/10 text-amber-700",
    sealRing: "rgba(255,255,255,0.7)",
    sealInk: "rgba(255,255,255,0.92)",
    bigAccentBar: true,
    bgAccent: true,
  },
};

const resolveTheme = (name) =>
  THEMES[(name || "mono").toLowerCase()] ? THEMES[(name || "mono").toLowerCase()] : THEMES.mono;

// ───────────────────────────────────────────────────────────────────
// Wax Seal — pressed-into-paper stamp, only shown when invoice paid.
// Per-theme inner motif, mirrors PDF for visual continuity.
// ───────────────────────────────────────────────────────────────────
const WaxSeal = ({ theme = "mono", brand = "#111111" }) => {
  const t = THEMES[theme] || THEMES.mono;
  const ring = t.sealRing;
  const ink = t.sealInk;
  const fontSerif = "Georgia, serif";
  const fontSans = "Helvetica, Arial, sans-serif";

  const motifs = {
    mono: (
      <>
        <circle cx="60" cy="60" r="14" fill="none" stroke={ring} strokeWidth="1.2" />
        <path d="M53 60 L60 53 L67 60 L60 67 Z" fill={ink} />
        <text x="60" y="38" textAnchor="middle" fontSize="7" letterSpacing="2.2" fill={ink} fontFamily={fontSans}>
          PAID · QUILL
        </text>
        <text x="60" y="92" textAnchor="middle" fontSize="7" letterSpacing="2.2" fill={ink} fontFamily={fontSans}>
          SETTLED
        </text>
      </>
    ),
    atelier: (
      <>
        <path d="M60 44 L72 60 L60 76 L48 60 Z" fill="none" stroke={ring} strokeWidth="1.4" />
        <circle cx="60" cy="60" r="3.5" fill={ink} />
        <text x="60" y="36" textAnchor="middle" fontSize="6.5" letterSpacing="3" fill={ink} fontFamily={fontSerif}>
          ATELIER
        </text>
        <text x="60" y="92" textAnchor="middle" fontSize="6.5" letterSpacing="3" fill={ink} fontFamily={fontSerif}>
          CONFIRMED
        </text>
      </>
    ),
    manuscript: (
      <>
        <path
          d="M50 50 Q60 40 70 50 Q80 60 70 70 Q60 80 50 70 Q40 60 50 50 Z"
          fill="none"
          stroke={ring}
          strokeWidth="1"
        />
        <text x="60" y="65" textAnchor="middle" fontSize="16" fontStyle="italic" fill={ink} fontFamily={fontSerif}>
          P
        </text>
        <text x="60" y="36" textAnchor="middle" fontSize="6.5" letterSpacing="2.5" fill={ink} fontFamily={fontSerif}>
          SIGILLUM
        </text>
        <text x="60" y="92" textAnchor="middle" fontSize="6.5" letterSpacing="2.5" fill={ink} fontFamily={fontSerif}>
          QUILL · MMXXVI
        </text>
      </>
    ),
    modernist: (
      <>
        <rect x="46" y="46" width="28" height="28" fill="none" stroke={ring} strokeWidth="1.5" />
        <line x1="60" y1="46" x2="60" y2="74" stroke={ring} strokeWidth="1.5" />
        <line x1="46" y1="60" x2="74" y2="60" stroke={ring} strokeWidth="1.5" />
        <text x="60" y="36" textAnchor="middle" fontSize="7" letterSpacing="3" fill={ink} fontFamily={fontSans}>
          SETTLED ◼ PAID
        </text>
        <text x="60" y="92" textAnchor="middle" fontSize="7" letterSpacing="3" fill={ink} fontFamily={fontSans}>
          QUILL · LEDGER
        </text>
      </>
    ),
  };
  const inner = motifs[theme] || motifs.mono;
  const gradId = `wax-${theme}`;

  return (
    <motion.svg
      initial={{ scale: 0.6, rotate: -18, opacity: 0 }}
      animate={{ scale: 1, rotate: -8, opacity: 1 }}
      transition={{ type: "spring", stiffness: 120, damping: 14, delay: 0.15 }}
      viewBox="0 0 120 120"
      width="128"
      height="128"
      data-testid="wax-seal"
      style={{ filter: "drop-shadow(0 6px 12px rgba(0,0,0,0.45))" }}
    >
      <defs>
        <radialGradient id={gradId} cx="40%" cy="38%" r="65%">
          <stop offset="0%" stopColor={brand} stopOpacity="0.96" />
          <stop offset="60%" stopColor={brand} stopOpacity="0.9" />
          <stop offset="100%" stopColor="#000" stopOpacity="0.78" />
        </radialGradient>
      </defs>
      <circle cx="60" cy="60" r="52" fill={`url(#${gradId})`} />
      <circle cx="60" cy="60" r="52" fill="none" stroke="rgba(0,0,0,0.35)" strokeWidth="1.5" />
      <circle cx="60" cy="60" r="46" fill="none" stroke="rgba(255,255,255,0.22)" strokeWidth="0.8" />
      {inner}
    </motion.svg>
  );
};

const StatusPill = ({ status, theme }) => {
  const t = theme;
  const map = {
    paid: "border-emerald-500/40 text-emerald-500",
    pending_confirmation: "border-amber-500/40 text-amber-500",
    sent: `${t.rule} ${t.body}`,
    overdue: "border-rose-500/40 text-rose-500",
    draft: `${t.rule} ${t.muted}`,
  };
  const label = status === "pending_confirmation" ? "awaiting confirmation" : status;
  return (
    <span
      data-testid="invoice-status"
      className={`text-[10px] uppercase tracking-[0.18em] px-3 py-1 border ${map[status] || map.draft}`}
    >
      {label}
    </span>
  );
};

const ShareInvoice = ({ invoice, creator, theme }) => {
  const [copiedLink, setCopiedLink] = useState(false);
  const url = typeof window !== "undefined" ? window.location.href : "";
  const fromName = creator?.business_name || creator?.name || "a creator";
  const amount = `${invoice.currency} ${Number(invoice.total).toFixed(2)}`;
  const message = `Invoice ${invoice.number} from ${fromName} — ${amount}. Pay here: ${url}`;

  const waHref = `https://wa.me/?text=${encodeURIComponent(message)}`;
  const tgHref = `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(
    `Invoice ${invoice.number} from ${fromName} — ${amount}`
  )}`;
  const xText = `Invoice ${invoice.number} from ${fromName} — ${amount}. Drafted with Quill.`;
  const xHref = `https://twitter.com/intent/tweet?text=${encodeURIComponent(xText)}&url=${encodeURIComponent(url)}`;
  const liHref = `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`;

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setCopiedLink(true);
      toast.success("Invoice link copied");
      setTimeout(() => setCopiedLink(false), 1800);
    } catch {
      toast.error("Couldn't copy link");
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: 0.1 }}
      className={`mt-12 border-t pt-8 ${theme.rule}`}
      data-testid="share-invoice-section"
    >
      <div className={`${theme.sectionLabel} mb-4`}>Share this invoice</div>
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
        <a
          href={xHref}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="share-x-btn"
          className={`inline-flex items-center justify-center gap-2 py-3 rounded-md text-sm transition-colors ${theme.ghostBtn}`}
        >
          <XIcon size={14} /> X
        </a>
        <a
          href={liHref}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="share-linkedin-btn"
          className={`inline-flex items-center justify-center gap-2 py-3 rounded-md text-sm transition-colors ${theme.ghostBtn}`}
        >
          <Linkedin size={14} /> LinkedIn
        </a>
        <a
          href={waHref}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="share-whatsapp-btn"
          className={`inline-flex items-center justify-center gap-2 py-3 rounded-md text-sm transition-colors ${theme.ghostBtn}`}
        >
          <WhatsAppIcon size={16} /> WhatsApp
        </a>
        <a
          href={tgHref}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="share-telegram-btn"
          className={`inline-flex items-center justify-center gap-2 py-3 rounded-md text-sm transition-colors ${theme.ghostBtn}`}
        >
          <TelegramIcon size={14} /> Telegram
        </a>
        <a
          href={`${API}/public/invoices/${invoice.invoice_id}/pdf`}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="download-pdf-btn"
          className={`inline-flex items-center justify-center gap-2 py-3 rounded-md text-sm transition-colors ${theme.ghostBtn}`}
        >
          <FileDown size={14} /> PDF
        </a>
        <button
          onClick={copyLink}
          data-testid="share-copy-link-btn"
          className={`inline-flex items-center justify-center gap-2 py-3 rounded-md text-sm transition-colors ${theme.ghostBtn}`}
        >
          {copiedLink ? <Check size={14} className="text-emerald-400" /> : <Link2 size={14} />}
          {copiedLink ? "Copied" : "Copy link"}
        </button>
      </div>
    </motion.div>
  );
};

const BrandHeader = ({ creator, theme, themeName }) => {
  const logo = (creator.logo_url || "").trim();
  const business = creator.business_name || creator.name;
  const taxId = (creator.tax_id || "").trim();

  if (logo) {
    return (
      <div className="flex flex-col gap-2">
        <img src={logo} alt="Brand logo" className="h-10 w-auto max-w-[180px] object-contain" data-testid="brand-logo" />
        <div className={`${theme.body} text-sm font-medium`}>{business}</div>
        {taxId && <div className={`${theme.muted} text-xs tracking-wide`}>Tax ID · {taxId}</div>}
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-1">
      <div className={`${theme.body} text-base ${themeName === "modernist" ? "font-black uppercase tracking-tight" : "font-semibold"}`}>
        {business}
      </div>
      <div className={`${theme.muted} text-xs`}>Issued via Quill</div>
      {taxId && <div className={`${theme.muted} text-xs tracking-wide mt-1`}>Tax ID · {taxId}</div>}
    </div>
  );
};

const PublicInvoice = () => {
  const { invoiceId } = useParams();
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);
  const [copied, setCopied] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [showSentForm, setShowSentForm] = useState(false);
  const [txHash, setTxHash] = useState("");

  const load = async () => {
    try {
      const r = await api.get(`/public/invoices/${invoiceId}`);
      setData(r.data);
    } catch (e) {
      setErr("Invoice not found");
    }
  };

  useEffect(() => {
    load();
  }, [invoiceId]); // eslint-disable-line

  const copyAddress = async () => {
    if (!data?.creator?.crypto_address) return;
    try {
      await navigator.clipboard.writeText(data.creator.crypto_address);
      setCopied(true);
      toast.success("Wallet address copied");
      setTimeout(() => setCopied(false), 1800);
    } catch {
      toast.error("Couldn't copy");
    }
  };

  const markSent = async () => {
    setSubmitting(true);
    try {
      await api.post(`/public/invoices/${invoiceId}/mark-sent`, {
        tx_hash: txHash.trim() || null,
      });
      toast.success("Thanks — the creator has been notified.");
      setShowSentForm(false);
      await load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Couldn't submit");
    } finally {
      setSubmitting(false);
    }
  };

  const themeName = (data?.creator?.invoice_theme || "mono").toLowerCase();
  const theme = useMemo(() => resolveTheme(themeName), [themeName]);
  const brand = data?.creator?.brand_color || "#ffffff";

  if (err)
    return (
      <div className="min-h-screen bg-[#0A0A0A] flex items-center justify-center text-zinc-400" data-testid="public-invoice-error">
        {err}
      </div>
    );
  if (!data)
    return (
      <div className="min-h-screen bg-[#0A0A0A] flex items-center justify-center text-zinc-400">
        Loading…
      </div>
    );

  const inv = data.invoice;
  const address = data.creator.crypto_address || "";
  const isPaid = inv.status === "paid";
  const isPending = inv.status === "pending_confirmation";
  const hasAddress = !!address;
  const isFree = (data.creator?.subscription_tier || "free").toLowerCase() === "free";

  // Brand-color-driven borders for atelier/manuscript/modernist
  const accentStyle = theme.bgAccent ? { borderColor: brand } : undefined;
  const fontFamilyStyle = theme.fontFamily ? { fontFamily: theme.fontFamily } : undefined;

  return (
    <div
      className={`min-h-screen ${theme.page}`}
      style={fontFamilyStyle}
      data-testid="public-invoice-page"
      data-theme={themeName}
    >
      <div className="max-w-2xl mx-auto px-6 py-16">
        {/* Modernist top accent bar */}
        {theme.bigAccentBar && (
          <div className="h-2 w-full mb-10" style={{ background: brand }} data-testid="theme-accent-bar" />
        )}

        {/* Header */}
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45 }}>
          <div className={theme.labelCls}>Quill Invoice</div>
          <div
            className={`mt-4 flex ${theme.centeredHead ? "flex-col items-center text-center gap-4" : "items-start justify-between"} gap-6`}
          >
            <BrandHeader creator={data.creator} theme={theme} themeName={themeName} />
            <div className={theme.centeredHead ? "" : "text-right"}>
              <div className={`${theme.sectionLabel} mb-1`} style={theme.bgAccent ? { color: brand } : undefined}>
                Invoice
              </div>
              <div
                className={`${theme.headingFont} ${theme.numberCls}`}
                style={themeName === "manuscript" ? { color: brand } : undefined}
                data-testid="invoice-number"
              >
                {inv.number}
              </div>
              <div className="mt-3 inline-block">
                <StatusPill status={inv.status} theme={theme} />
              </div>
            </div>
          </div>
          {/* Accent rule for atelier (double rule under header) */}
          {themeName === "atelier" && (
            <div className="mt-6 border-double border-b-[3px]" style={{ borderColor: brand }} />
          )}
          {/* Manuscript ornament */}
          {theme.ornament && (
            <div className="mt-6 relative" data-testid="manuscript-ornament">
              <div className={`border-t ${theme.rule}`} />
              <div
                className="absolute left-1/2 -translate-x-1/2 -top-3 px-3 text-lg"
                style={{ background: "#FBF7EC", color: brand }}
              >
                ❦
              </div>
            </div>
          )}
        </motion.div>

        {/* Meta */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.08 }}
          className="mt-10 grid grid-cols-2 gap-6 text-sm"
        >
          <div>
            <div className={`${theme.sectionLabel} mb-1`}>From</div>
            <div className={theme.body}>{data.creator.business_name || data.creator.name}</div>
            <div className={`${theme.muted} text-xs`}>{data.creator.name}</div>
          </div>
          <div>
            <div className={`${theme.sectionLabel} mb-1`}>To</div>
            <div className={theme.body}>{inv.client_name}</div>
            <div className={`${theme.muted} text-xs`}>{inv.client_email}</div>
          </div>
          <div>
            <div className={`${theme.sectionLabel} mb-1`}>Due</div>
            <div className={`${theme.body} font-mono text-sm`}>{fmtDate(inv.due_date)}</div>
          </div>
          <div>
            <div className={`${theme.sectionLabel} mb-1`}>Currency</div>
            <div className={`${theme.body} font-mono text-sm`}>{inv.currency}</div>
          </div>
        </motion.div>

        {/* Line items */}
        <table className="w-full mt-12">
          <thead>
            <tr
              className={`text-left text-[10px] uppercase tracking-[0.18em] ${theme.muted} border-b ${theme.rule}`}
              style={themeName === "atelier" ? { borderColor: brand, color: brand } : undefined}
            >
              <th className="py-3 font-normal">Item</th>
              <th className="py-3 font-normal text-right">Qty</th>
              <th className="py-3 font-normal text-right">Price</th>
              <th className="py-3 font-normal text-right">Total</th>
            </tr>
          </thead>
          <tbody>
            {inv.items.map((it, i) => (
              <tr key={`${i}-${it.description}`} className={`border-b ${theme.rule}`}>
                <td className={`py-3 text-sm ${theme.body}`}>{it.description}</td>
                <td className={`py-3 text-right font-mono text-sm ${theme.body}`}>{it.quantity}</td>
                <td className={`py-3 text-right font-mono text-sm ${theme.body}`}>{fmtMoney(it.unit_price, inv.currency)}</td>
                <td className={`py-3 text-right font-mono text-sm ${theme.body}`}>
                  {fmtMoney(it.quantity * it.unit_price, inv.currency)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {/* Totals */}
        <div className="mt-6 space-y-1 text-right font-mono text-sm">
          <div className={theme.muted}>Subtotal: {fmtMoney(inv.subtotal, inv.currency)}</div>
          <div className={theme.muted}>Tax: {fmtMoney(inv.tax_amount, inv.currency)}</div>
          {themeName === "modernist" ? (
            <div
              className="mt-3 inline-block px-5 py-3 text-white"
              style={{ background: brand }}
              data-testid="public-invoice-total"
            >
              <span className="text-[10px] uppercase tracking-[0.28em] font-bold mr-3 opacity-80">Total due</span>
              <span className="text-2xl font-black">{fmtMoney(inv.total, inv.currency)}</span>
            </div>
          ) : (
            <div
              className={`${theme.totalCls} mt-3`}
              style={themeName === "atelier" || themeName === "manuscript" ? { color: brand } : undefined}
              data-testid="public-invoice-total"
            >
              {fmtMoney(inv.total, inv.currency)}
            </div>
          )}
        </div>

        {/* Paid banner with wax seal */}
        {isPaid && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            data-testid="invoice-paid-banner"
            className={`mt-10 relative border p-6 ${theme.bannerPaid}`}
            style={theme.bgAccent ? { borderColor: brand } : undefined}
          >
            <div className="text-sm uppercase tracking-[0.22em]" style={{ color: brand }}>
              Paid
            </div>
            <div className={`${theme.muted} text-sm mt-2 max-w-[70%]`}>
              This invoice has been confirmed by the creator.
            </div>
            <div className="absolute -top-6 -right-4 pointer-events-none">
              <WaxSeal theme={themeName} brand={brand} />
            </div>
          </motion.div>
        )}

        {isPending && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            data-testid="invoice-pending-banner"
            className={`mt-10 border p-6 ${theme.bannerPending}`}
          >
            <div className="text-sm uppercase tracking-[0.22em]">Awaiting confirmation</div>
            <div className={`${theme.muted} text-sm mt-2`}>
              Thanks — we're watching the blockchain. This invoice will auto-mark paid once your transaction confirms.
            </div>
          </motion.div>
        )}

        {/* Payment block */}
        {!isPaid && !isPending && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.15 }}
            className={`mt-12 p-6 ${theme.payCardCls}`}
            style={theme.bgAccent ? { ...accentStyle } : undefined}
            data-testid="pay-wallet-section"
          >
            <div className={`flex items-center gap-2 ${theme.sectionLabel}`}>
              <Wallet size={12} /> Direct wallet payment
            </div>

            {!hasAddress ? (
              <div className={`mt-6 text-sm ${theme.muted}`} data-testid="no-wallet-warning">
                The creator hasn't set a payment wallet yet. Please reach out to them directly.
              </div>
            ) : (
              <>
                <div className="mt-6 flex flex-col sm:flex-row gap-6 items-center sm:items-start">
                  <div className={`shrink-0 ${theme.qrFrame}`} data-testid="wallet-qr">
                    <QRCodeSVG value={address} size={148} level="M" />
                  </div>
                  <div className="flex-1 w-full">
                    <div className={`text-xs ${theme.muted} mb-2`}>
                      Send <span className={`${theme.body} font-mono`}>{fmtMoney(inv.total, inv.currency)}</span> worth of crypto to:
                    </div>
                    <div className="flex items-stretch gap-2">
                      <div
                        className={`flex-1 px-3 py-2.5 font-mono text-xs break-all ${theme.addressCls}`}
                        data-testid="wallet-address"
                        title={address}
                      >
                        <span className="hidden sm:inline">{address}</span>
                        <span className="sm:hidden">{truncate(address)}</span>
                      </div>
                      <button
                        onClick={copyAddress}
                        data-testid="copy-wallet-btn"
                        className={`px-3 transition-colors ${theme.ghostBtn}`}
                        title="Copy"
                      >
                        {copied ? <Check size={14} className="text-emerald-400" /> : <Copy size={14} />}
                      </button>
                    </div>
                    <div className={`mt-3 text-[11px] ${theme.muted} leading-relaxed`}>
                      Send only on the network this address belongs to. Funds sent on the wrong network may be lost.
                    </div>
                  </div>
                </div>

                <AnimatePresence mode="wait">
                  {!showSentForm ? (
                    <motion.button
                      key="trigger"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      onClick={() => setShowSentForm(true)}
                      data-testid="ive-sent-it-btn"
                      className={`mt-6 w-full py-3.5 rounded-md font-medium transition-colors inline-flex items-center justify-center gap-2 ${theme.primaryBtn}`}
                    >
                      <Send size={14} /> I've sent it
                    </motion.button>
                  ) : (
                    <motion.div
                      key="form"
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      className="mt-6 overflow-hidden"
                    >
                      <label className="block">
                        <div className={`${theme.sectionLabel} mb-2`}>Transaction hash (optional)</div>
                        <input
                          value={txHash}
                          onChange={(e) => setTxHash(e.target.value)}
                          placeholder="0x… or signature"
                          data-testid="tx-hash-input"
                          className={`w-full px-3 py-2.5 text-sm font-mono focus:outline-none ${theme.inputCls}`}
                        />
                        <div className={`text-[11px] ${theme.muted} mt-2`}>
                          Adding a tx hash lets the creator verify the transfer on-chain.
                        </div>
                      </label>
                      <div className="flex gap-2 mt-4">
                        <button
                          onClick={() => setShowSentForm(false)}
                          data-testid="cancel-sent-btn"
                          disabled={submitting}
                          className={`flex-1 py-3 rounded-md text-sm transition-colors ${theme.ghostBtn}`}
                        >
                          Cancel
                        </button>
                        <button
                          onClick={markSent}
                          disabled={submitting}
                          data-testid="confirm-sent-btn"
                          className={`flex-1 py-3 rounded-md font-medium transition-colors inline-flex items-center justify-center gap-2 disabled:opacity-50 ${theme.primaryBtn}`}
                        >
                          {submitting ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
                          Notify creator
                        </button>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </>
            )}
          </motion.div>
        )}

        {inv.notes && <div className={`mt-10 text-sm ${theme.notesCls}`}>{inv.notes}</div>}

        <ShareInvoice invoice={inv} creator={data.creator} theme={theme} />

        {/* Drafted with Quill — Free tier only, both on web + already in PDF */}
        {isFree && (
          <div
            className={`mt-16 text-center text-xs ${theme.footerCls}`}
            data-testid="quill-watermark"
          >
            Drafted with Quill · quillpay.org
          </div>
        )}
      </div>
    </div>
  );
};

export default PublicInvoice;
