import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, fmtMoney, fmtDate } from "@/lib/api";
import { toast } from "sonner";

const PublicInvoice = () => {
  const { invoiceId } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const r = await api.get(`/public/invoices/${invoiceId}`);
        setData(r.data);
      } catch (e) {
        setErr("Invoice not found");
      }
    })();
  }, [invoiceId]);

  const pay = async () => {
    setLoading(true);
    try {
      const r = await api.post(`/public/invoices/${invoiceId}/checkout`, { origin_url: window.location.origin });
      window.location.href = r.data.url;
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Checkout failed");
      setLoading(false);
    }
  };

  if (err) return <div className="min-h-screen flex items-center justify-center text-zinc-400" data-testid="public-invoice-error">{err}</div>;
  if (!data) return <div className="min-h-screen flex items-center justify-center text-zinc-400">Loading…</div>;

  const inv = data.invoice;
  const isPaid = inv.status === "paid";

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white" data-testid="public-invoice-page">
      <div className="max-w-2xl mx-auto px-6 py-16">
        <div className="text-[10px] uppercase tracking-[0.28em] text-zinc-500 mb-2">CreatorPay Invoice</div>
        <div className="flex items-center justify-between mt-2">
          <h1 className="font-display text-4xl tracking-tighter">{inv.number}</h1>
          <span className={`text-[10px] uppercase tracking-[0.18em] px-3 py-1 border ${
            isPaid ? "border-emerald-500/40 text-emerald-400" : "border-zinc-700 text-zinc-300"
          }`} data-testid="invoice-status">{inv.status}</span>
        </div>

        <div className="mt-10 grid grid-cols-2 gap-6 text-sm">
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
        </div>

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
          <div className="text-white text-2xl mt-3" data-testid="public-invoice-total">{fmtMoney(inv.total, inv.currency)}</div>
        </div>

        {!isPaid && (
          <button
            onClick={pay}
            disabled={loading}
            data-testid="pay-invoice-btn"
            className="mt-10 w-full bg-white text-black py-4 rounded-md font-medium hover:bg-zinc-200 disabled:opacity-50"
          >
            {loading ? "Redirecting…" : `Pay ${fmtMoney(inv.total, inv.currency)}`}
          </button>
        )}

        {inv.notes && (
          <div className="mt-10 text-sm text-zinc-400 border-l-2 border-[#262626] pl-4">{inv.notes}</div>
        )}

        <div className="mt-16 text-center text-xs text-zinc-600">Powered by CreatorPay</div>
      </div>
    </div>
  );
};

export default PublicInvoice;
