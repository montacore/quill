import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { QRCodeSVG } from "qrcode.react";
import { Copy, Check, Wallet, Send, Loader2 } from "lucide-react";
import { api, fmtMoney, fmtDate } from "@/lib/api";
import { toast } from "sonner";

const truncate = (s) => (s && s.length > 16 ? `${s.slice(0, 8)}…${s.slice(-6)}` : s);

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
              <tr key={i} className="border-b border-[#262626]">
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
