import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, fmtMoney, fmtDate } from "@/lib/api";
import PageHeader from "@/components/PageHeader";
import { Plus, Send, Bell, Trash2, Sparkles, ExternalLink, Copy, X, Check } from "lucide-react";
import { toast } from "sonner";

const StatusPill = ({ s }) => {
  const label = s === "pending_confirmation" ? "awaiting confirm" : s;
  return (
    <span
      className={`text-[10px] uppercase tracking-[0.18em] px-2 py-1 border whitespace-nowrap ${
        s === "paid"
          ? "border-emerald-500/40 text-emerald-400"
          : s === "overdue"
          ? "border-rose-500/40 text-rose-400"
          : s === "pending_confirmation"
          ? "border-amber-500/40 text-amber-400 bg-amber-500/5"
          : s === "sent"
          ? "border-amber-500/40 text-amber-400"
          : "border-zinc-700 text-zinc-400"
      }`}
    >
      {label}
    </span>
  );
};

const Invoices = () => {
  const navigate = useNavigate();
  const [list, setList] = useState([]);
  const [followup, setFollowup] = useState(null);

  const load = async () => {
    const r = await api.get("/invoices");
    setList(r.data);
  };
  useEffect(() => { load(); }, []);

  const send = async (id) => {
    try {
      await api.post(`/invoices/${id}/send`, { origin_url: window.location.origin });
      toast.success("Invoice sent");
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Failed to send");
    }
  };

  const remind = async (id) => {
    try {
      await api.post(`/invoices/${id}/remind`, { origin_url: window.location.origin });
      toast.success("Reminder sent");
    } catch (e) {
      toast.error("Failed to remind");
    }
  };

  const del = async (id) => {
    if (!window.confirm("Delete invoice?")) return;
    await api.delete(`/invoices/${id}`);
    toast.success("Deleted");
    load();
  };

  const confirmPayment = async (id, number) => {
    if (!window.confirm(`Confirm that payment for ${number} has landed in your wallet? This will mark it as paid.`)) return;
    try {
      await api.post(`/invoices/${id}/confirm-payment`);
      toast.success("Invoice marked paid");
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Failed to confirm");
    }
  };

  const ai = async (id, number) => {
    setFollowup({ loading: true, number });
    try {
      const r = await api.post(`/ai/followup/${id}`);
      setFollowup({ loading: false, number, text: r.data.draft });
    } catch {
      setFollowup(null);
      toast.error("AI draft failed");
    }
  };

  const copyLink = (id) => {
    navigator.clipboard.writeText(`${window.location.origin}/pay/${id}`);
    toast.success("Payment link copied");
  };

  return (
    <div data-testid="invoices-page">
      <PageHeader
        overline="Billing"
        title="Invoices"
        description="Send branded invoices, get paid directly to your crypto wallet, and let AI draft follow-ups."
        actions={
          <button
            onClick={() => navigate("/invoices/new")}
            data-testid="create-invoice-btn"
            className="inline-flex items-center gap-2 bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200"
          >
            <Plus size={14} strokeWidth={2.5} /> New invoice
          </button>
        }
      />

      <div className="p-8">
        <div className="border border-[#262626]">
          {list.length === 0 ? (
            <div className="p-16 text-center" data-testid="invoices-empty">
              <div className="font-display text-2xl tracking-tight">No invoices yet</div>
              <div className="text-zinc-400 text-sm mt-2">Create one to start getting paid.</div>
              <button
                onClick={() => navigate("/invoices/new")}
                data-testid="empty-create-invoice-btn"
                className="mt-6 inline-flex items-center gap-2 bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200"
              >
                <Plus size={14} strokeWidth={2.5} /> Create your first invoice
              </button>
            </div>
          ) : (
            <table className="w-full">
              <thead>
                <tr className="text-left text-[10px] uppercase tracking-[0.18em] text-zinc-500 border-b border-[#262626]">
                  <th className="p-4 font-normal">Number</th>
                  <th className="p-4 font-normal">Client</th>
                  <th className="p-4 font-normal">Due</th>
                  <th className="p-4 font-normal text-right">Total</th>
                  <th className="p-4 font-normal">Status</th>
                  <th className="p-4 font-normal text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {list.map((inv) => (
                  <tr key={inv.invoice_id} className="border-b border-[#262626] last:border-b-0 hover:bg-[#121212]" data-testid={`invoice-row-${inv.number}`}>
                    <td className="p-4 font-mono text-sm">{inv.number}</td>
                    <td className="p-4 text-sm">
                      <div>{inv.client_name}</div>
                      <div className="text-xs text-zinc-500">{inv.client_email}</div>
                    </td>
                    <td className="p-4 text-sm text-zinc-400">{fmtDate(inv.due_date)}</td>
                    <td className="p-4 text-right font-mono text-sm">{fmtMoney(inv.total, inv.currency)}</td>
                    <td className="p-4"><StatusPill s={inv.status} /></td>
                    <td className="p-4">
                      <div className="flex items-center justify-end gap-1">
                        {inv.status === "draft" && (
                          <button
                            onClick={() => send(inv.invoice_id)}
                            data-testid={`send-invoice-${inv.number}`}
                            title="Send"
                            className="p-2 hover:bg-[#1A1A1A] rounded-md text-zinc-400 hover:text-white"
                          ><Send size={14} strokeWidth={1.5} /></button>
                        )}
                        {(inv.status === "sent" || inv.status === "overdue") && (
                          <button
                            onClick={() => remind(inv.invoice_id)}
                            data-testid={`remind-${inv.number}`}
                            title="Remind"
                            className="p-2 hover:bg-[#1A1A1A] rounded-md text-zinc-400 hover:text-white"
                          ><Bell size={14} strokeWidth={1.5} /></button>
                        )}
                        {inv.status === "pending_confirmation" && (
                          <button
                            onClick={() => confirmPayment(inv.invoice_id, inv.number)}
                            data-testid={`confirm-payment-${inv.number}`}
                            title="Confirm payment received"
                            className="p-2 hover:bg-emerald-500/10 rounded-md text-emerald-400 hover:text-emerald-300"
                          ><Check size={14} strokeWidth={2} /></button>
                        )}
                        <button
                          onClick={() => ai(inv.invoice_id, inv.number)}
                          data-testid={`ai-followup-${inv.number}`}
                          title="AI draft"
                          className="p-2 hover:bg-[#1A1A1A] rounded-md text-zinc-400 hover:text-white"
                        ><Sparkles size={14} strokeWidth={1.5} /></button>
                        <button
                          onClick={() => copyLink(inv.invoice_id)}
                          data-testid={`copy-link-${inv.number}`}
                          title="Copy link"
                          className="p-2 hover:bg-[#1A1A1A] rounded-md text-zinc-400 hover:text-white"
                        ><Copy size={14} strokeWidth={1.5} /></button>
                        <a
                          href={`/pay/${inv.invoice_id}`}
                          target="_blank"
                          rel="noreferrer"
                          data-testid={`open-${inv.number}`}
                          title="Open"
                          className="p-2 hover:bg-[#1A1A1A] rounded-md text-zinc-400 hover:text-white"
                        ><ExternalLink size={14} strokeWidth={1.5} /></a>
                        <button
                          onClick={() => del(inv.invoice_id)}
                          data-testid={`delete-${inv.number}`}
                          title="Delete"
                          className="p-2 hover:bg-[#1A1A1A] rounded-md text-zinc-400 hover:text-rose-400"
                        ><Trash2 size={14} strokeWidth={1.5} /></button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {followup && (
        <div className="fixed inset-0 bg-black/70 flex items-center justify-center p-6 z-50" data-testid="followup-modal">
          <div className="bg-[#121212] border border-[#262626] max-w-2xl w-full p-8 relative">
            <button
              onClick={() => setFollowup(null)}
              data-testid="close-followup-btn"
              className="absolute top-4 right-4 p-1 text-zinc-400 hover:text-white"
            ><X size={18} /></button>
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 flex items-center gap-2">
              <Sparkles size={12} /> AI follow-up draft · {followup.number}
            </div>
            {followup.loading ? (
              <div className="mt-6 text-zinc-400 text-sm">Drafting…</div>
            ) : (
              <>
                <pre className="mt-6 whitespace-pre-wrap text-sm text-zinc-200 leading-relaxed font-sans">{followup.text}</pre>
                <button
                  onClick={() => { navigator.clipboard.writeText(followup.text); toast.success("Copied"); }}
                  data-testid="copy-draft-btn"
                  className="mt-6 bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200 inline-flex items-center gap-2"
                ><Copy size={14} /> Copy draft</button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default Invoices;
