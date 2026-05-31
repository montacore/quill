import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { QRCodeSVG } from "qrcode.react";
import { Copy, Check, Wallet, Send, Loader2, Link2, FileDown } from "lucide-react";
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

const StatusPill = ({ status }) => {
  const map = {
    paid: "border-emerald-500/40 text-emerald-400 bg-emerald-500/5",
    pending_confirmation: "border-amber-500/40 text-amber-400 bg-amber-500/5",
    sent: "border-zinc-700 text-zinc-300",
    overdue: "border-rose-500/40 text-rose-400",
    draft: "border-zinc-700 text-zinc-400",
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

const ShareInvoice = ({ invoice, creator }) => {
  const [copiedLink, setCopiedLink] = useState(false);
  const url = typeof window !== "undefined" ? window.location.href : "";
  const fromName = creator?.business_name || creator?.name || "a creator";
  const amount = `${invoice.currency} ${Number(invoice.total).toFixed(2)}`;
  const message = `Invoice ${invoice.number} from ${fromName} — ${amount}. Pay here: ${url}`;

  const waHref = `https://wa.me/?text=${encodeURIComponent(message)}`;
  const tgHref = `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(
    `Invoice ${invoice.number} from ${fromName} — ${amount}`
  )}`;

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
      className="mt-12 border-t border-[#262626] pt-8"
      data-testid="share-invoice-section"
    >
      <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-4">
        Share this invoice
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <a
          href={waHref}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="share-whatsapp-btn"
          className="inline-flex items-center justify-center gap-2 border border-[#262626] hover:border-emerald-500/60 hover:text-emerald-400 text-zinc-300 py-3 rounded-md text-sm transition-colors"
        >
          <WhatsAppIcon size={16} /> WhatsApp
        </a>
        <a
          href={tgHref}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="share-telegram-btn"
          className="inline-flex items-center justify-center gap-2 border border-[#262626] hover:border-sky-500/60 hover:text-sky-400 text-zinc-300 py-3 rounded-md text-sm transition-colors"
        >
          <TelegramIcon size={16} /> Telegram
        </a>
        <a
          href={`${API}/public/invoices/${invoice.invoice_id}/pdf`}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="download-pdf-btn"
          className="inline-flex items-center justify-center gap-2 border border-[#262626] hover:border-white hover:text-white text-zinc-300 py-3 rounded-md text-sm transition-colors"
        >
          <FileDown size={14} /> PDF
        </a>
        <button
          onClick={copyLink}
          data-testid="share-copy-link-btn"
          className="inline-flex items-center justify-center gap-2 border border-[#262626] hover:border-white hover:text-white text-zinc-300 py-3 rounded-md text-sm transition-colors"
        >
          {copiedLink ? <Check size={14} className="text-emerald-400" /> : <Link2 size={14} />}
          {copiedLink ? "Copied" : "Copy link"}
        </button>
      </div>
    </motion.div>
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

  if (err)
    return (
      <div className="min-h-screen flex items-center justify-center text-zinc-400" data-testid="public-invoice-error">
        {err}
      </div>
    );
  if (!data) return <div className="min-h-screen flex items-center justify-center text-zinc-400">Loading…</div>;

  const inv = data.invoice;
  const address = data.creator.crypto_address || "";
  const isPaid = inv.status === "paid";
  const isPending = inv.status === "pending_confirmation";
  const hasAddress = !!address;

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white" data-testid="public-invoice-page">
      <div className="max-w-2xl mx-auto px-6 py-16">
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45 }}>
          <div className="text-[10px] uppercase tracking-[0.28em] text-zinc-500 mb-2">Quill Invoice</div>
          <div className="flex items-center justify-between mt-2">
            <h1 className="font-display text-4xl tracking-tighter">{inv.number}</h1>
            <StatusPill status={inv.status} />
          </div>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.08 }}
          className="mt-10 grid grid-cols-2 gap-6 text-sm"
        >
          <div>
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-1">From</div>
            <div className="text-white">{data.creator.business_name || data.creator.name}</div>
            <div className="text-zinc-500 text-xs">{data.creator.name}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-1">To</div>
            <div className="text-white">{inv.client_name}</div>
            <div className="text-zinc-500 text-xs">{inv.client_email}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-1">Due</div>
            <div className="text-white font-mono text-sm">{fmtDate(inv.due_date)}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-1">Currency</div>
            <div className="text-white font-mono text-sm">{inv.currency}</div>
          </div>
        </motion.div>

        <table className="w-full mt-12">
          <thead>
            <tr className="text-left text-[10px] uppercase tracking-[0.18em] text-zinc-500 border-b border-[#262626]">
              <th className="py-3 font-normal">Item</th>
              <th className="py-3 font-normal text-right">Qty</th>
              <th className="py-3 font-normal text-right">Price</th>
              <th className="py-3 font-normal text-right">Total</th>
            </tr>
          </thead>
          <tbody>
            {inv.items.map((it, i) => (
              <tr key={`${i}-${it.description}`} className="border-b border-[#262626]">
                <td className="py-3 text-sm">{it.description}</td>
                <td className="py-3 text-right font-mono text-sm text-zinc-300">{it.quantity}</td>
                <td className="py-3 text-right font-mono text-sm text-zinc-300">{fmtMoney(it.unit_price, inv.currency)}</td>
                <td className="py-3 text-right font-mono text-sm">{fmtMoney(it.quantity * it.unit_price, inv.currency)}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="mt-6 space-y-1 text-right font-mono text-sm">
          <div className="text-zinc-400">Subtotal: {fmtMoney(inv.subtotal, inv.currency)}</div>
          <div className="text-zinc-400">Tax: {fmtMoney(inv.tax_amount, inv.currency)}</div>
          <div className="text-white text-2xl mt-3" data-testid="public-invoice-total">
            {fmtMoney(inv.total, inv.currency)}
          </div>
        </div>

        {/* Payment block */}
        {isPaid && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            data-testid="invoice-paid-banner"
            className="mt-10 border border-emerald-500/30 bg-emerald-500/5 p-6 text-center"
          >
            <div className="text-emerald-400 text-sm uppercase tracking-[0.22em]">Paid</div>
            <div className="text-zinc-400 text-sm mt-2">This invoice has been confirmed by the creator.</div>
          </motion.div>
        )}

        {isPending && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            data-testid="invoice-pending-banner"
            className="mt-10 border border-amber-500/30 bg-amber-500/5 p-6 text-center"
          >
            <div className="text-amber-400 text-sm uppercase tracking-[0.22em]">Awaiting confirmation</div>
            <div className="text-zinc-400 text-sm mt-2">
              Thanks — we're watching the blockchain. This invoice will auto-mark paid once your transaction confirms.
            </div>
          </motion.div>
        )}

        {!isPaid && !isPending && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.15 }}
            className="mt-12 border border-[#262626] p-6"
            data-testid="pay-wallet-section"
          >
            <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.22em] text-zinc-500">
              <Wallet size={12} /> Direct wallet payment
            </div>

            {!hasAddress ? (
              <div className="mt-6 text-sm text-zinc-400" data-testid="no-wallet-warning">
                The creator hasn't set a payment wallet yet. Please reach out to them directly.
              </div>
            ) : (
              <>
                <div className="mt-6 flex flex-col sm:flex-row gap-6 items-center sm:items-start">
                  <div
                    className="bg-white p-3 rounded-md shrink-0"
                    data-testid="wallet-qr"
                  >
                    <QRCodeSVG value={address} size={148} level="M" />
                  </div>
                  <div className="flex-1 w-full">
                    <div className="text-xs text-zinc-500 mb-2">
                      Send <span className="text-white font-mono">{fmtMoney(inv.total, inv.currency)}</span> worth of crypto to:
                    </div>
                    <div className="flex items-stretch gap-2">
                      <div
                        className="flex-1 bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 font-mono text-xs text-zinc-200 break-all"
                        data-testid="wallet-address"
                        title={address}
                      >
                        <span className="hidden sm:inline">{address}</span>
                        <span className="sm:hidden">{truncate(address)}</span>
                      </div>
                      <button
                        onClick={copyAddress}
                        data-testid="copy-wallet-btn"
                        className="px-3 border border-[#262626] hover:border-white text-zinc-300 hover:text-white transition-colors"
                        title="Copy"
                      >
                        {copied ? <Check size={14} className="text-emerald-400" /> : <Copy size={14} />}
                      </button>
                    </div>
                    <div className="mt-3 text-[11px] text-zinc-500 leading-relaxed">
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
                      className="mt-6 w-full bg-white text-black py-3.5 rounded-md font-medium hover:bg-zinc-200 transition-colors inline-flex items-center justify-center gap-2"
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
                        <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">
                          Transaction hash (optional)
                        </div>
                        <input
                          value={txHash}
                          onChange={(e) => setTxHash(e.target.value)}
                          placeholder="0x… or signature"
                          data-testid="tx-hash-input"
                          className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-white"
                        />
                        <div className="text-[11px] text-zinc-500 mt-2">
                          Adding a tx hash lets the creator verify the transfer on-chain.
                        </div>
                      </label>
                      <div className="flex gap-2 mt-4">
                        <button
                          onClick={() => setShowSentForm(false)}
                          data-testid="cancel-sent-btn"
                          disabled={submitting}
                          className="flex-1 border border-[#262626] hover:border-white text-zinc-300 hover:text-white py-3 rounded-md text-sm transition-colors"
                        >
                          Cancel
                        </button>
                        <button
                          onClick={markSent}
                          disabled={submitting}
                          data-testid="confirm-sent-btn"
                          className="flex-1 bg-white text-black py-3 rounded-md font-medium hover:bg-zinc-200 transition-colors inline-flex items-center justify-center gap-2 disabled:opacity-50"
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

        {inv.notes && (
          <div className="mt-10 text-sm text-zinc-400 border-l-2 border-[#262626] pl-4">{inv.notes}</div>
        )}

        {/* Share invoice */}
        <ShareInvoice
          invoice={inv}
          creator={data.creator}
        />

        {(data.creator?.subscription_tier || "free") === "free" && (
          <div
            className="mt-16 text-center text-xs text-zinc-600"
            data-testid="quill-watermark"
          >
            Powered by Quill
          </div>
        )}
      </div>
    </div>
  );
};

export default PublicInvoice;
