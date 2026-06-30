import React, { useEffect, useState } from "react";
import { api, fmtMoney } from "@/lib/api";
import PageHeader from "@/components/PageHeader";
import StatCard from "@/components/StatCard";
import { Download } from "lucide-react";
import { toast } from "sonner";

const Tax = () => {
  const currentYear = new Date().getFullYear();
  const [year, setYear] = useState(currentYear);
  const [data, setData] = useState(null);

  const load = async (y) => {
    const r = await api.get(`/tax/summary?year=${y}`);
    setData(r.data);
  };
  useEffect(() => { load(year); }, [year]);

  const exportCSV = async () => {
    if (!data) return;
    const [invR, revR, payR] = await Promise.all([
      api.get("/invoices"),
      api.get("/platforms"),
      api.get("/payouts"),
    ]);
    const rows = [["type", "date", "source", "amount", "currency", "status"]];
    invR.data.forEach((i) => rows.push(["invoice", i.paid_at || i.created_at, i.client_name, i.total, i.currency, i.status]));
    revR.data.revenue.forEach((r) => rows.push(["platform", r.period, r.platform, r.amount, r.currency, "synced"]));
    payR.data.forEach((p) => rows.push(["payout", p.created_at, p.rail, -p.amount, p.currency, p.status]));
    const csv = rows.map((r) => r.map((v) => `"${String(v ?? "").replace(/"/g, '""')}"`).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `quill-${year}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success("CSV exported");
  };

  if (!data) return <div className="p-10 text-zinc-500 text-sm">Loading…</div>;

  const years = [currentYear, currentYear - 1, currentYear - 2];

  return (
    <div data-testid="tax-page">
      <PageHeader
        overline="Compliance"
        title="Tax summary"
        description="Estimated income and tax liability across all your revenue streams."
        actions={
          <div className="flex items-center gap-2">
            <select value={year} onChange={(e) => setYear(Number(e.target.value))}
              data-testid="year-select"
              className="bg-[#0A0A0A] border border-[#2c241e] px-3 py-2 text-sm focus:outline-none focus:border-white">
              {years.map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
            <button onClick={exportCSV} data-testid="export-csv-btn"
              className="inline-flex items-center gap-2 bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200">
              <Download size={14} strokeWidth={2.5} /> Export CSV
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-2 md:grid-cols-4 border-t border-l border-[#2c241e]">
        <StatCard label="Gross income" value={fmtMoney(data.gross_total)} sub={`Year ${data.year}`} testId="tax-gross" />
        <StatCard label="Invoice revenue" value={fmtMoney(data.invoice_revenue)} testId="tax-invoices" />
        <StatCard label="Est. income tax" value={fmtMoney(data.estimated_tax_25pct)} sub="25% bracket" accent="warning" testId="tax-income" />
        <StatCard label="Est. self-employment" value={fmtMoney(data.estimated_se_tax_15_3pct)} sub="15.3% SE tax" accent="warning" testId="tax-se" />
      </div>

      <div className="p-4 md:p-8">
        <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-4">By platform</div>
        <div className="border border-[#2c241e]">
          {Object.keys(data.platform_revenue).length === 0 ? (
            <div className="p-4 md:p-8 text-center text-zinc-500 text-sm" data-testid="tax-platforms-empty">No platform revenue this year.</div>
          ) : (
            <table className="w-full">
              <thead>
                <tr className="text-left text-[10px] uppercase tracking-[0.18em] text-zinc-500 border-b border-[#2c241e]">
                  <th className="p-4 font-normal">Platform</th>
                  <th className="p-4 font-normal text-right">Total</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.platform_revenue).map(([p, v]) => (
                  <tr key={p} className="border-b border-[#2c241e] last:border-b-0">
                    <td className="p-4 capitalize">{p}</td>
                    <td className="p-4 text-right font-mono">{fmtMoney(v)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
        <div className="text-xs text-zinc-500 mt-4 max-w-2xl">
          Estimates are for guidance only and based on a flat 25% income tax assumption and 15.3% US
          self-employment tax. Consult a tax professional for advice specific to your jurisdiction.
        </div>
      </div>
    </div>
  );
};

export default Tax;
