import React, { useEffect, useState } from "react";
import { api, fmtMoney, fmtDate } from "@/lib/api";
import PageHeader from "@/components/PageHeader";
import { Send, ShieldCheck, Info } from "lucide-react";
import { toast } from "sonner";

const RAILS = [
  { id: "ach", label: "Bank · ACH", method: "bank", fee: "$0.50", time: "1-3 days" },
  { id: "wire", label: "Bank · Wire", method: "bank", fee: "$4.00", time: "Same day" },
  { id: "usdc", label: "Crypto · USDC", method: "crypto", fee: "$0.30", time: "Minutes" },
  { id: "usdt", label: "Crypto · USDT", method: "crypto", fee: "$0.30", time: "Minutes" },
];

const Wallet = () => {
  const [wallet, setWallet] = useState(null);
  const [payouts, setPayouts] = useState([]);
  const [form, setForm] = useState({ amount: "", currency: "USD", rail: "ach", destination: "" });
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const [w, p] = await Promise.all([api.get("/wallet"), api.get("/payouts")]);
    setWallet(w.data);
    setPayouts(p.data);
  };
  useEffect(() => { load(); }, []);

  const rail = RAILS.find((r) => r.id === form.rail);

  const submit = async () => {
    if (!form.amount) return toast.error("Enter an amount");
    setBusy(true);
    try {
      await api.post("/payouts", {
        amount: Number(form.amount),
        currency: form.currency,
        method: rail.method,
        rail: form.rail,
        destination: form.destination,
      });
      toast.success("Payout requested");
      setForm({ ...form, amount: "", destination: "" });
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Failed");
    } finally {
      setBusy(false);
    }
  };

  if (!wallet) return <div className="p-10 text-zinc-500 text-sm">Loading…</div>;

  return (
    <div data-testid="wallet-page">
      <PageHeader
        overline="Treasury · Non-custodial"
        title="Wallet ledger"
        description="An informational ledger of on-chain receipts. Quill never holds your funds — payments settle directly to the wallet address you control."
      />

      {/* Non-custodial honesty banner */}
      <div
        className="mx-8 mt-2 mb-2 border border-[#262626] bg-[#0E0E0E] p-4 flex items-start gap-3"
        data-testid="non-custodial-banner"
      >
        <ShieldCheck size={16} className="mt-0.5 text-emerald-400 shrink-0" />
        <div className="text-xs text-zinc-400 leading-relaxed">
          <span className="text-zinc-200 font-medium">Non-custodial.</span>{" "}
          The balances below are an{" "}
          <span className="text-zinc-200">informational ledger</span> of invoices
          marked paid on-chain. Quill does <span className="text-zinc-200">not</span> hold,
          custody or move your funds — every client payment lands directly in the
          external wallet address you set in{" "}
          <a href="/settings" className="underline hover:text-white">Settings</a>.
          "Payout" rows below are bookkeeping entries you can use to reconcile
          off-platform transfers you initiate yourself.
        </div>
      </div>

      {/* Balances */}
      <div className="grid grid-cols-1 md:grid-cols-4 border-t border-l border-[#262626]">
        {(Object.keys(wallet.balances).length > 0 ? Object.entries(wallet.balances) : [["USD", 0]]).map(([ccy, v]) => (
          <div key={ccy} className="p-6 border-r border-b border-[#262626]" data-testid={`balance-${ccy}`}>
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 flex items-center gap-1.5">
              Ledger · {ccy}
              <span
                title="Sum of invoices marked paid on-chain in this currency. Funds are in your external wallet, not held by Quill."
                className="text-zinc-600 hover:text-zinc-300 cursor-help"
                data-testid={`ledger-tooltip-${ccy}`}
              >
                <Info size={11} />
              </span>
            </div>
            <div className="mt-3 font-mono text-3xl tracking-tight text-white">{fmtMoney(v, ccy)}</div>
            <div className="mt-1 text-[10px] uppercase tracking-[0.22em] text-zinc-600">
              Informational only
            </div>
          </div>
        ))}
      </div>

      <div className="p-8 grid md:grid-cols-12 gap-8">
        {/* Payout form */}
        <section className="md:col-span-5 border border-[#262626] p-6">
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-1">Record a payout</div>
          <div className="text-[10px] text-zinc-600 mb-5 leading-relaxed">
            Bookkeeping only — logs a transfer you've already made off-platform so
            your ledger stays balanced. Quill does not move money on your behalf.
          </div>
          <div className="space-y-4">
            <label className="block">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Rail</div>
              <div className="grid grid-cols-2 gap-2">
                {RAILS.map((r) => (
                  <button
                    key={r.id}
                    onClick={() => setForm({ ...form, rail: r.id })}
                    data-testid={`rail-${r.id}`}
                    className={`p-3 text-left border text-sm ${
                      form.rail === r.id ? "border-white bg-[#1A1A1A]" : "border-[#262626] hover:border-zinc-500"
                    }`}
                  >
                    <div className="text-white">{r.label}</div>
                    <div className="text-[10px] text-zinc-500 mt-1 font-mono">{r.fee} · {r.time}</div>
                  </button>
                ))}
              </div>
            </label>

            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Amount</div>
                <input type="number" step="0.01" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })}
                  data-testid="payout-amount-input"
                  className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-white" />
              </label>
              <label className="block">
                <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Currency</div>
                <select value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value })}
                  data-testid="payout-currency-select"
                  className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm focus:outline-none focus:border-white">
                  {Object.keys(wallet.balances).length ? Object.keys(wallet.balances).map(c => <option key={c}>{c}</option>) : <option>USD</option>}
                </select>
              </label>
            </div>

            <label className="block">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">
                {rail.method === "crypto" ? "Wallet address" : "Bank account"}
              </div>
              <input value={form.destination} onChange={(e) => setForm({ ...form, destination: e.target.value })}
                placeholder={rail.method === "crypto" ? "0x..." : "•••• 4242"}
                data-testid="payout-destination-input"
                className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-white" />
            </label>

            <button onClick={submit} disabled={busy} data-testid="request-payout-btn"
              className="w-full bg-white text-black text-sm font-medium px-4 py-2.5 rounded-md hover:bg-zinc-200 disabled:opacity-50 inline-flex items-center justify-center gap-2">
              <Send size={14} strokeWidth={2.5} /> Log payout
            </button>
          </div>
        </section>

        {/* History */}
        <section className="md:col-span-7">
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-4">Payout history</div>
          <div className="border border-[#262626]">
            {payouts.length === 0 ? (
              <div className="p-10 text-center text-zinc-500 text-sm" data-testid="payouts-empty">No payouts yet.</div>
            ) : (
              <table className="w-full">
                <thead>
                  <tr className="text-left text-[10px] uppercase tracking-[0.18em] text-zinc-500 border-b border-[#262626]">
                    <th className="p-4 font-normal">Date</th>
                    <th className="p-4 font-normal">Rail</th>
                    <th className="p-4 font-normal text-right">Amount</th>
                    <th className="p-4 font-normal">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {payouts.map((p) => (
                    <tr key={p.payout_id} className="border-b border-[#262626] last:border-b-0" data-testid={`payout-row-${p.payout_id}`}>
                      <td className="p-4 text-sm text-zinc-400">{fmtDate(p.created_at)}</td>
                      <td className="p-4 text-sm uppercase font-mono">{p.rail}</td>
                      <td className="p-4 text-right font-mono text-sm">{fmtMoney(p.amount, p.currency)}</td>
                      <td className="p-4 text-xs uppercase tracking-[0.18em] text-amber-400">{p.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mt-8 mb-4">Recent ledger entries</div>
          <div className="border border-[#262626]">
            {wallet.recent_entries.length === 0 ? (
              <div className="p-8 text-center text-zinc-500 text-sm" data-testid="ledger-empty">No activity yet.</div>
            ) : (
              <table className="w-full">
                <tbody>
                  {wallet.recent_entries.map((e) => (
                    <tr key={e.entry_id} className="border-b border-[#262626] last:border-b-0">
                      <td className="p-3 text-sm">{e.source.replace(/_/g, " ")}</td>
                      <td className="p-3 text-xs text-zinc-500 text-right">{fmtDate(e.created_at)}</td>
                      <td className={`p-3 text-right font-mono text-sm ${e.type === "credit" ? "text-emerald-400" : "text-zinc-300"}`}>
                        {e.type === "credit" ? "+" : "−"}{fmtMoney(e.amount, e.currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};

export default Wallet;
