import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, fmtMoney } from "@/lib/api";
import PageHeader from "@/components/PageHeader";
import { Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";

const CURRENCIES = ["USD", "EUR", "GBP", "INR", "CAD", "AUD"];

const InvoiceBuilder = () => {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    client_name: "",
    client_email: "",
    currency: "USD",
    tax_percent: 0,
    notes: "",
    due_date: "",
    accept_crypto: false,
  });
  const [items, setItems] = useState([{ description: "", quantity: 1, unit_price: 0 }]);
  const [saving, setSaving] = useState(false);

  const totals = useMemo(() => {
    const subtotal = items.reduce((s, i) => s + Number(i.quantity || 0) * Number(i.unit_price || 0), 0);
    const tax = subtotal * (Number(form.tax_percent || 0) / 100);
    return { subtotal, tax, total: subtotal + tax };
  }, [items, form.tax_percent]);

  const setItem = (i, k, v) => setItems((p) => p.map((it, idx) => (idx === i ? { ...it, [k]: v } : it)));
  const addItem = () => setItems((p) => [...p, { description: "", quantity: 1, unit_price: 0 }]);
  const removeItem = (i) => setItems((p) => p.filter((_, idx) => idx !== i));

  const submit = async (sendNow) => {
    if (!form.client_name || !form.client_email) {
      toast.error("Client name & email required");
      return;
    }
    setSaving(true);
    try {
      const r = await api.post("/invoices", {
        ...form,
        tax_percent: Number(form.tax_percent || 0),
        items: items.map((i) => ({
          description: i.description,
          quantity: Number(i.quantity || 0),
          unit_price: Number(i.unit_price || 0),
        })),
      });
      if (sendNow) {
        await api.post(`/invoices/${r.data.invoice_id}/send`, { origin_url: window.location.origin });
        toast.success("Invoice created & sent");
      } else {
        toast.success("Invoice saved as draft");
      }
      navigate("/invoices");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Failed to save");
    } finally {
      setSaving(false);
    }
  };

  const Input = ({ label, ...rest }) => (
    <label className="block">
      <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">{label}</div>
      <input
        {...rest}
        className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm text-white focus:outline-none focus:border-white"
      />
    </label>
  );

  return (
    <div data-testid="invoice-builder-page">
      <PageHeader
        overline="Billing"
        title="New invoice"
        description="Bill any client in any currency. Accept card or stablecoin payments."
        actions={
          <div className="flex items-center gap-2">
            <button
              onClick={() => submit(false)}
              disabled={saving}
              data-testid="save-draft-btn"
              className="px-4 py-2 rounded-md text-sm border border-[#262626] hover:border-zinc-500 disabled:opacity-50"
            >Save draft</button>
            <button
              onClick={() => submit(true)}
              disabled={saving}
              data-testid="send-now-btn"
              className="bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200 disabled:opacity-50"
            >Send invoice</button>
          </div>
        }
      />

      <div className="p-8 grid md:grid-cols-12 gap-8">
        <div className="md:col-span-8 space-y-8">
          {/* Client */}
          <section className="border border-[#262626] p-6">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-5">Client</div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Input
                label="Name"
                value={form.client_name}
                onChange={(e) => setForm({ ...form, client_name: e.target.value })}
                data-testid="client-name-input"
                placeholder="Acme Co."
              />
              <Input
                label="Email"
                type="email"
                value={form.client_email}
                onChange={(e) => setForm({ ...form, client_email: e.target.value })}
                data-testid="client-email-input"
                placeholder="billing@acme.com"
              />
            </div>
          </section>

          {/* Items */}
          <section className="border border-[#262626] p-6">
            <div className="flex items-center justify-between mb-5">
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">Line items</div>
              <button
                onClick={addItem}
                data-testid="add-item-btn"
                className="text-sm inline-flex items-center gap-1 text-zinc-300 hover:text-white"
              ><Plus size={14} /> Add item</button>
            </div>
            <div className="space-y-3">
              {items.map((it, i) => (
                <div key={i} className="grid grid-cols-12 gap-3 items-center" data-testid={`item-row-${i}`}>
                  <input
                    placeholder="Description"
                    value={it.description}
                    onChange={(e) => setItem(i, "description", e.target.value)}
                    data-testid={`item-desc-${i}`}
                    className="col-span-6 bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm focus:outline-none focus:border-white"
                  />
                  <input
                    type="number"
                    step="0.01"
                    placeholder="Qty"
                    value={it.quantity}
                    onChange={(e) => setItem(i, "quantity", e.target.value)}
                    data-testid={`item-qty-${i}`}
                    className="col-span-2 bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-white"
                  />
                  <input
                    type="number"
                    step="0.01"
                    placeholder="Price"
                    value={it.unit_price}
                    onChange={(e) => setItem(i, "unit_price", e.target.value)}
                    data-testid={`item-price-${i}`}
                    className="col-span-3 bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-white"
                  />
                  <button
                    onClick={() => removeItem(i)}
                    data-testid={`item-remove-${i}`}
                    className="col-span-1 text-zinc-500 hover:text-rose-400 flex justify-center"
                  ><Trash2 size={14} /></button>
                </div>
              ))}
            </div>
          </section>

          {/* Notes */}
          <section className="border border-[#262626] p-6">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Notes (optional)</div>
            <textarea
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
              data-testid="notes-input"
              placeholder="Thank you for your business."
              rows={3}
              className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm focus:outline-none focus:border-white"
            />
          </section>
        </div>

        {/* Sidebar */}
        <aside className="md:col-span-4 space-y-6">
          <section className="border border-[#262626] p-6">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-5">Settings</div>
            <div className="space-y-4">
              <label className="block">
                <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">Currency</div>
                <select
                  value={form.currency}
                  onChange={(e) => setForm({ ...form, currency: e.target.value })}
                  data-testid="currency-select"
                  className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2.5 text-sm focus:outline-none focus:border-white"
                >
                  {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </label>
              <Input
                label="Tax %"
                type="number"
                step="0.1"
                value={form.tax_percent}
                onChange={(e) => setForm({ ...form, tax_percent: e.target.value })}
                data-testid="tax-input"
              />
              <Input
                label="Due date"
                type="date"
                value={form.due_date}
                onChange={(e) => setForm({ ...form, due_date: e.target.value })}
                data-testid="due-date-input"
              />
              <label className="flex items-center gap-3 text-sm cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.accept_crypto}
                  onChange={(e) => setForm({ ...form, accept_crypto: e.target.checked })}
                  data-testid="accept-crypto-toggle"
                  className="accent-white"
                />
                Accept crypto / stablecoin
              </label>
            </div>
          </section>

          <section className="border border-[#262626] p-6">
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-5">Summary</div>
            <div className="space-y-3 font-mono">
              <div className="flex justify-between text-sm text-zinc-400">
                <span>Subtotal</span>
                <span>{fmtMoney(totals.subtotal, form.currency)}</span>
              </div>
              <div className="flex justify-between text-sm text-zinc-400">
                <span>Tax</span>
                <span>{fmtMoney(totals.tax, form.currency)}</span>
              </div>
              <div className="border-t border-[#262626] pt-3 flex justify-between text-base text-white" data-testid="invoice-total">
                <span className="font-sans text-[10px] uppercase tracking-[0.22em] text-zinc-500 self-center">Total</span>
                <span>{fmtMoney(totals.total, form.currency)}</span>
              </div>
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
};

export default InvoiceBuilder;
