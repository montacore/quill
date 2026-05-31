"""Invoice PDF rendering.

WeasyPrint-based. Light/print theme — white background, Quill wordmark,
minimal rules. Sync function (WeasyPrint's render is CPU-bound and sync);
callers should run inside `asyncio.to_thread(...)` if they care about not
blocking the event loop.
"""
from __future__ import annotations

from datetime import datetime
from html import escape
from typing import Any, Mapping

from weasyprint import HTML


# ────────────────────────────────────────────────────────────────────
# Helpers
# ────────────────────────────────────────────────────────────────────
def _fmt_money(amount: float, currency: str) -> str:
    try:
        return f"{float(amount):,.2f} {currency}"
    except (TypeError, ValueError):
        return f"0.00 {currency}"


def _fmt_date(value: Any) -> str:
    if not value:
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%b %d, %Y")
    s = str(value)
    # ISO date or datetime — keep just the date part if possible.
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).strftime("%b %d, %Y")
    except ValueError:
        return s[:10]


def _status_pill(status: str) -> str:
    palette = {
        "paid": ("#0F7B3A", "#E5F5EB"),
        "sent": ("#1E40AF", "#E2E8F8"),
        "pending_confirmation": ("#8A5A00", "#FFF4DA"),
        "draft": ("#404040", "#EFEFEF"),
        "overdue": ("#9F1239", "#FCE7EC"),
        "cancelled": ("#525252", "#E5E5E5"),
    }
    fg, bg = palette.get(status, ("#404040", "#EFEFEF"))
    label = status.replace("_", " ").upper()
    return (
        f'<span style="display:inline-block;padding:4px 10px;font-size:9px;'
        f"letter-spacing:1.4px;font-weight:600;color:{fg};background:{bg};"
        f'border-radius:999px">{escape(label)}</span>'
    )


# ────────────────────────────────────────────────────────────────────
# HTML template
# ────────────────────────────────────────────────────────────────────
def invoice_html(inv: Mapping[str, Any], creator: Mapping[str, Any]) -> str:
    items = inv.get("items") or []
    currency = inv.get("currency") or "USD"
    rows = "".join(
        f"""
        <tr>
          <td class="desc">{escape(str(it.get("description") or ""))}</td>
          <td class="num">{float(it.get("quantity") or 0):g}</td>
          <td class="num">{_fmt_money(float(it.get("unit_price") or 0), currency)}</td>
          <td class="num">{_fmt_money(float(it.get("quantity") or 0) * float(it.get("unit_price") or 0), currency)}</td>
        </tr>
        """
        for it in items
    ) or '<tr><td colspan="4" class="muted">No line items.</td></tr>'

    creator_name = creator.get("business_name") or creator.get("name") or "Quill Creator"
    creator_email = creator.get("email") or ""
    crypto_address = creator.get("crypto_address") or ""
    notes = (inv.get("notes") or "").strip()
    tax_percent = float(inv.get("tax_percent") or 0)
    paid_at = _fmt_date(inv.get("paid_at"))
    tx_hash = (inv.get("payment_tx_hash") or "").strip()

    paid_block = ""
    if inv.get("status") == "paid":
        tx_row = (
            f'<div class="kv"><span class="k">Tx hash</span>'
            f'<span class="v mono">{escape(tx_hash)}</span></div>'
            if tx_hash else ""
        )
        paid_block = f"""
        <div class="paid-block">
          <div class="paid-title">Payment confirmed</div>
          <div class="kv"><span class="k">Paid on</span><span class="v">{paid_at}</span></div>
          {tx_row}
        </div>
        """

    notes_block = (
        f'<div class="notes"><div class="section-title">Notes</div><p>{escape(notes)}</p></div>'
        if notes else ""
    )

    crypto_block = (
        f'<div class="kv"><span class="k">Pay to</span>'
        f'<span class="v mono">{escape(crypto_address)}</span></div>'
        if crypto_address else ""
    )

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{escape(inv.get('number',''))}</title>
<style>
  @page {{ size: A4; margin: 22mm 18mm 22mm 18mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif;
    color: #111;
    font-size: 10.5pt;
    line-height: 1.45;
    -webkit-font-smoothing: antialiased;
  }}
  .header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    border-bottom: 1px solid #111;
    padding-bottom: 14pt;
    margin-bottom: 22pt;
  }}
  .wordmark {{
    font-size: 22pt;
    font-weight: 700;
    letter-spacing: -0.5pt;
    color: #111;
  }}
  .wordmark .dot {{ color:#999; }}
  .doc-label {{
    text-align: right;
    font-size: 9pt;
    letter-spacing: 2pt;
    color: #666;
    text-transform: uppercase;
  }}
  .doc-number {{
    text-align: right;
    font-size: 16pt;
    font-weight: 600;
    color: #111;
    margin-top: 2pt;
  }}
  .meta {{
    display: flex;
    justify-content: space-between;
    margin-bottom: 22pt;
    gap: 24pt;
  }}
  .meta .col {{ flex: 1; }}
  .section-title {{
    font-size: 8.5pt;
    letter-spacing: 1.6pt;
    color: #888;
    text-transform: uppercase;
    margin-bottom: 6pt;
  }}
  .party-name {{ font-weight: 600; font-size: 11pt; color: #111; }}
  .party-email {{ color: #555; font-size: 9.5pt; }}
  table.items {{
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 18pt;
  }}
  table.items th {{
    text-align: left;
    font-size: 8.5pt;
    letter-spacing: 1.4pt;
    color: #888;
    text-transform: uppercase;
    border-bottom: 1px solid #111;
    padding: 8pt 6pt;
    font-weight: 600;
  }}
  table.items td {{
    padding: 10pt 6pt;
    border-bottom: 1px solid #EAEAEA;
    vertical-align: top;
  }}
  table.items td.desc {{ width: 55%; }}
  table.items td.num,
  table.items th.num {{ text-align: right; white-space: nowrap; }}
  table.items td.muted {{ color: #999; text-align:center; padding: 14pt; }}
  .totals {{
    width: 50%;
    margin-left: auto;
    font-size: 10.5pt;
  }}
  .totals .row {{
    display: flex;
    justify-content: space-between;
    padding: 5pt 0;
  }}
  .totals .row.grand {{
    border-top: 1px solid #111;
    padding-top: 9pt;
    margin-top: 4pt;
    font-weight: 700;
    font-size: 12pt;
  }}
  .totals .label {{ color: #555; }}
  .totals .val {{ color: #111; }}
  .paid-block {{
    margin-top: 24pt;
    padding: 14pt 16pt;
    background: #F4FAF6;
    border-left: 3px solid #0F7B3A;
  }}
  .paid-title {{
    font-size: 9pt;
    letter-spacing: 1.6pt;
    text-transform: uppercase;
    color: #0F7B3A;
    font-weight: 600;
    margin-bottom: 6pt;
  }}
  .kv {{ display:flex; justify-content:space-between; padding: 3pt 0; font-size: 10pt; }}
  .kv .k {{ color:#666; }}
  .kv .v {{ color:#111; }}
  .mono {{ font-family: "SFMono-Regular", Menlo, Consolas, monospace; font-size: 9pt; word-break: break-all; }}
  .notes {{
    margin-top: 22pt;
    padding-top: 14pt;
    border-top: 1px solid #EAEAEA;
    color: #444;
  }}
  .notes p {{ margin: 0; white-space: pre-wrap; }}
  .footer {{
    position: fixed;
    bottom: 8mm;
    left: 18mm;
    right: 18mm;
    border-top: 1px solid #EAEAEA;
    padding-top: 6pt;
    font-size: 8pt;
    color: #999;
    display:flex;
    justify-content: space-between;
  }}
  .pay-info {{
    margin-top: 18pt;
    padding: 14pt 16pt;
    background: #FAFAFA;
    border: 1px solid #EAEAEA;
  }}
</style></head><body>
  <div class="header">
    <div>
      <div class="wordmark">Quill<span class="dot">.</span></div>
      <div style="font-size:9pt;color:#666;margin-top:2pt">Non-custodial invoicing for creators</div>
    </div>
    <div>
      <div class="doc-label">Invoice</div>
      <div class="doc-number">{escape(inv.get('number',''))}</div>
      <div style="margin-top:8pt">{_status_pill(inv.get('status','draft'))}</div>
    </div>
  </div>

  <div class="meta">
    <div class="col">
      <div class="section-title">From</div>
      <div class="party-name">{escape(creator_name)}</div>
      <div class="party-email">{escape(creator_email)}</div>
    </div>
    <div class="col">
      <div class="section-title">Billed to</div>
      <div class="party-name">{escape(inv.get('client_name',''))}</div>
      <div class="party-email">{escape(inv.get('client_email',''))}</div>
    </div>
    <div class="col">
      <div class="section-title">Details</div>
      <div class="kv"><span class="k">Issued</span><span class="v">{_fmt_date(inv.get('created_at'))}</span></div>
      <div class="kv"><span class="k">Due</span><span class="v">{_fmt_date(inv.get('due_date'))}</span></div>
      <div class="kv"><span class="k">Currency</span><span class="v">{escape(currency)}</span></div>
    </div>
  </div>

  <table class="items">
    <thead>
      <tr>
        <th>Description</th>
        <th class="num">Qty</th>
        <th class="num">Unit price</th>
        <th class="num">Amount</th>
      </tr>
    </thead>
    <tbody>{rows}</tbody>
  </table>

  <div class="totals">
    <div class="row"><span class="label">Subtotal</span><span class="val">{_fmt_money(inv.get('subtotal') or 0, currency)}</span></div>
    <div class="row"><span class="label">Tax ({tax_percent:g}%)</span><span class="val">{_fmt_money(inv.get('tax_amount') or 0, currency)}</span></div>
    <div class="row grand"><span class="label">Total due</span><span class="val">{_fmt_money(inv.get('total') or 0, currency)}</span></div>
  </div>

  {paid_block}

  {f'<div class="pay-info"><div class="section-title">Payment</div>{crypto_block}</div>' if crypto_block and inv.get('status') != 'paid' else ''}

  {notes_block}

  <div class="footer">
    <span>Generated by Quill — quill.app</span>
    <span>0% platform fee · non-custodial</span>
  </div>
</body></html>
"""


# ────────────────────────────────────────────────────────────────────
# Render
# ────────────────────────────────────────────────────────────────────
def render_invoice_pdf(inv: Mapping[str, Any], creator: Mapping[str, Any]) -> bytes:
    """Render an invoice document to PDF bytes."""
    html = invoice_html(inv, creator)
    return HTML(string=html).write_pdf()


def pdf_filename(inv: Mapping[str, Any]) -> str:
    """Sanitised, predictable filename for download."""
    raw = str(inv.get("number") or "invoice")
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in raw).strip("-") or "invoice"
    return f"Quill-{safe}.pdf"
