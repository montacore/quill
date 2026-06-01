"""Invoice PDF rendering with 4 premium themes.

WeasyPrint-based. Each theme (mono, atelier, manuscript, modernist) is a
fully realised aesthetic — typography, rules, accent treatment. A unique
wax seal SVG is stamped onto paid invoices. Free-tier creators get a
discreet "Drafted with Quill" footer; Pro/Team are unbranded.

Sync function (WeasyPrint's render is CPU-bound and sync); callers should
run inside `asyncio.to_thread(...)` if they care about not blocking the
event loop.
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
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).strftime("%b %d, %Y")
    except ValueError:
        return s[:10]


# ────────────────────────────────────────────────────────────────────
# Wax Seal SVGs — one per theme. Each is a self-contained stamp,
# rendered at the bottom-right of paid invoices. Brand color tints
# the wax. Designed to feel pressed-into-paper, not "AI sticker".
# ────────────────────────────────────────────────────────────────────
def _wax_seal_svg(theme: str, brand: str) -> str:
    # Common ring + inner motif vary per theme.
    motifs = {
        "mono": (
            '<circle cx="60" cy="60" r="14" fill="none" stroke="rgba(255,255,255,0.55)" stroke-width="1.2"/>'
            '<path d="M53 60 L60 53 L67 60 L60 67 Z" fill="rgba(255,255,255,0.7)"/>'
            '<text x="60" y="38" text-anchor="middle" font-size="7" letter-spacing="2.2" '
            'fill="rgba(255,255,255,0.7)" font-family="Helvetica">PAID · QUILL</text>'
            '<text x="60" y="92" text-anchor="middle" font-size="7" letter-spacing="2.2" '
            'fill="rgba(255,255,255,0.7)" font-family="Helvetica">SETTLED</text>'
        ),
        "atelier": (
            '<path d="M60 44 L72 60 L60 76 L48 60 Z" fill="none" stroke="rgba(255,255,255,0.65)" stroke-width="1.4"/>'
            '<circle cx="60" cy="60" r="3.5" fill="rgba(255,255,255,0.75)"/>'
            '<text x="60" y="36" text-anchor="middle" font-size="6.5" letter-spacing="3" '
            'fill="rgba(255,255,255,0.7)" font-family="Georgia">ATELIER</text>'
            '<text x="60" y="92" text-anchor="middle" font-size="6.5" letter-spacing="3" '
            'fill="rgba(255,255,255,0.7)" font-family="Georgia">CONFIRMED</text>'
        ),
        "manuscript": (
            '<path d="M50 50 Q60 40 70 50 Q80 60 70 70 Q60 80 50 70 Q40 60 50 50 Z" '
            'fill="none" stroke="rgba(255,255,255,0.55)" stroke-width="1"/>'
            '<text x="60" y="64" text-anchor="middle" font-size="14" font-style="italic" '
            'fill="rgba(255,255,255,0.85)" font-family="Georgia">P</text>'
            '<text x="60" y="36" text-anchor="middle" font-size="6.5" letter-spacing="2.5" '
            'fill="rgba(255,255,255,0.7)" font-family="Georgia">SIGILLUM</text>'
            '<text x="60" y="92" text-anchor="middle" font-size="6.5" letter-spacing="2.5" '
            'fill="rgba(255,255,255,0.7)" font-family="Georgia">QUILL · MMXXVI</text>'
        ),
        "modernist": (
            '<rect x="46" y="46" width="28" height="28" fill="none" stroke="rgba(255,255,255,0.7)" stroke-width="1.5"/>'
            '<line x1="60" y1="46" x2="60" y2="74" stroke="rgba(255,255,255,0.7)" stroke-width="1.5"/>'
            '<line x1="46" y1="60" x2="74" y2="60" stroke="rgba(255,255,255,0.7)" stroke-width="1.5"/>'
            '<text x="60" y="36" text-anchor="middle" font-size="7" letter-spacing="3" '
            'fill="rgba(255,255,255,0.7)" font-family="Helvetica">SETTLED ◼ PAID</text>'
            '<text x="60" y="92" text-anchor="middle" font-size="7" letter-spacing="3" '
            'fill="rgba(255,255,255,0.7)" font-family="Helvetica">QUILL · LEDGER</text>'
        ),
    }
    inner = motifs.get(theme, motifs["mono"])
    # Outer wax disc with a slight inner-shadow ring for "pressed" feel.
    return f"""
    <svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg" width="110" height="110">
      <defs>
        <radialGradient id="wax_{theme}" cx="40%" cy="38%" r="65%">
          <stop offset="0%" stop-color="{brand}" stop-opacity="0.95"/>
          <stop offset="60%" stop-color="{brand}" stop-opacity="0.9"/>
          <stop offset="100%" stop-color="#000" stop-opacity="0.75"/>
        </radialGradient>
      </defs>
      <circle cx="60" cy="60" r="52" fill="url(#wax_{theme})"/>
      <circle cx="60" cy="60" r="52" fill="none" stroke="rgba(0,0,0,0.35)" stroke-width="1.5"/>
      <circle cx="60" cy="60" r="46" fill="none" stroke="rgba(255,255,255,0.25)" stroke-width="0.8"/>
      {inner}
    </svg>
    """


# ────────────────────────────────────────────────────────────────────
# Theme CSS — each theme is a distinct visual language.
# ────────────────────────────────────────────────────────────────────
def _theme_css(theme: str, brand: str) -> str:
    base = f"""
    * {{ box-sizing: border-box; }}
    @page {{ size: A4; margin: 22mm 18mm 22mm 18mm; }}
    body {{ color: #111; font-size: 10.5pt; line-height: 1.5; }}
    .accent {{ color: {brand}; }}
    .bg-accent {{ background: {brand}; }}
    .border-accent {{ border-color: {brand}; }}
    .mono {{ font-family: "SFMono-Regular", Menlo, Consolas, monospace; font-size: 9pt; word-break: break-all; }}
    .num {{ text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }}
    .desc {{ width: 55%; }}
    .muted {{ color: #999; text-align: center; padding: 14pt; }}
    .seal {{ position: absolute; right: 0; top: -10pt; opacity: 0.94; }}
    .seal-wrap {{ position: relative; }}
    .quill-foot {{ position: fixed; bottom: 6mm; left: 18mm; right: 18mm;
                   font-size: 7.5pt; color: #b5b5b5; letter-spacing: 1.5pt;
                   text-align: center; text-transform: uppercase; }}
    .logo-img {{ max-height: 44pt; max-width: 130pt; display: block; }}
    .tax-id {{ font-size: 8.5pt; color: #777; margin-top: 3pt; letter-spacing: 0.4pt; }}
    """

    if theme == "atelier":
        return base + f"""
        body {{ font-family: "Georgia", "Times New Roman", serif; }}
        .head {{ display: flex; justify-content: space-between; align-items: flex-end;
                 padding-bottom: 18pt; margin-bottom: 28pt;
                 border-bottom: 3px double {brand}; }}
        .wordmark {{ font-size: 26pt; font-weight: 400; letter-spacing: -0.5pt;
                     font-style: italic; color: #111; }}
        .doc-label {{ text-align: right; font-size: 8.5pt; letter-spacing: 4pt;
                      color: {brand}; text-transform: uppercase; font-weight: 600; }}
        .doc-number {{ text-align: right; font-size: 22pt; font-weight: 400;
                       font-style: italic; color: #111; margin-top: 4pt; }}
        .section-title {{ font-size: 8pt; letter-spacing: 3pt; color: {brand};
                          text-transform: uppercase; margin-bottom: 6pt; font-weight: 600; }}
        .party-name {{ font-weight: 600; font-size: 11.5pt; }}
        .party-email {{ color: #777; font-size: 10pt; font-style: italic; }}
        table.items {{ width: 100%; border-collapse: collapse; margin-bottom: 18pt; }}
        table.items th {{ text-align: left; font-size: 8pt; letter-spacing: 2.5pt;
                          color: {brand}; text-transform: uppercase;
                          border-bottom: 1.5pt solid {brand}; padding: 9pt 6pt;
                          font-weight: 600; }}
        table.items td {{ padding: 11pt 6pt; border-bottom: 0.5pt dotted #c8c8c8; }}
        .totals {{ width: 52%; margin-left: auto; }}
        .totals .row {{ display: flex; justify-content: space-between; padding: 5pt 0; }}
        .totals .row.grand {{ border-top: 1.5pt solid {brand}; padding-top: 9pt;
                              margin-top: 6pt; font-weight: 700; font-size: 13pt; }}
        .paid-block {{ margin-top: 26pt; padding: 16pt 18pt;
                       background: #faf6f0; border-left: 3pt solid {brand}; }}
        .paid-title {{ font-size: 9pt; letter-spacing: 3pt; text-transform: uppercase;
                       color: {brand}; font-weight: 600; margin-bottom: 6pt; }}
        .pay-info {{ margin-top: 18pt; padding: 16pt 18pt;
                     border: 1pt solid {brand}; background: #fdfbf7; }}
        .notes {{ margin-top: 22pt; padding-top: 14pt;
                  border-top: 1pt solid {brand}; color: #444; font-style: italic; }}
        """

    if theme == "manuscript":
        return base + f"""
        body {{ font-family: "Garamond", "Georgia", "Times New Roman", serif;
                background: #fdfcf7; }}
        @page {{ background: #fdfcf7; }}
        .head {{ text-align: center; padding-bottom: 22pt; margin-bottom: 30pt;
                 border-bottom: 0.5pt solid #d6cfb8; position: relative; }}
        .head::after {{ content: "❦"; position: absolute; bottom: -10pt; left: 50%;
                         transform: translateX(-50%); background: #fdfcf7;
                         padding: 0 12pt; color: {brand}; font-size: 14pt; }}
        .wordmark {{ font-size: 30pt; font-style: italic; font-weight: 400;
                     color: #111; letter-spacing: -0.5pt; }}
        .doc-label {{ font-size: 8pt; letter-spacing: 5pt; color: #888;
                      text-transform: uppercase; margin-top: 12pt; }}
        .doc-number {{ font-size: 18pt; font-style: italic; color: {brand}; margin-top: 4pt; }}
        .section-title {{ font-size: 8pt; letter-spacing: 3pt; color: #888;
                          text-transform: uppercase; margin-bottom: 6pt;
                          font-style: italic; font-weight: 400; }}
        .party-name {{ font-weight: 600; font-size: 11pt; }}
        .party-email {{ color: #888; font-size: 9.5pt; font-style: italic; }}
        table.items {{ width: 100%; border-collapse: collapse; margin-bottom: 18pt; }}
        table.items th {{ text-align: left; font-size: 8pt; letter-spacing: 2.5pt;
                          color: #888; text-transform: uppercase;
                          border-top: 0.5pt solid #c8c0a8; border-bottom: 0.5pt solid #c8c0a8;
                          padding: 10pt 6pt; font-weight: 400; font-style: italic; }}
        table.items td {{ padding: 11pt 6pt; border-bottom: 0.3pt solid #e2dcc6; }}
        .totals {{ width: 50%; margin-left: auto; }}
        .totals .row {{ display: flex; justify-content: space-between; padding: 5pt 0; }}
        .totals .row.grand {{ border-top: 1.5pt double {brand}; padding-top: 10pt;
                              margin-top: 6pt; font-weight: 700; font-size: 13pt;
                              font-style: italic; }}
        .paid-block {{ margin-top: 26pt; padding: 16pt 18pt;
                       background: #f7f3e6; border: 0.5pt solid {brand}; }}
        .paid-title {{ font-size: 9pt; letter-spacing: 3pt; text-transform: uppercase;
                       color: {brand}; font-style: italic; margin-bottom: 6pt; }}
        .pay-info {{ margin-top: 18pt; padding: 16pt 18pt;
                     background: #f7f3e6; border: 0.5pt solid #d6cfb8; }}
        .notes {{ margin-top: 22pt; padding: 14pt 20pt; border-left: 3pt solid {brand};
                  font-style: italic; color: #555; background: #f7f3e6; }}
        """

    if theme == "modernist":
        return base + f"""
        body {{ font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; }}
        .head {{ position: relative; padding: 0 0 24pt 0; margin-bottom: 32pt; }}
        .head::before {{ content: ""; position: absolute; left: 0; right: 0; bottom: 0;
                          height: 8pt; background: {brand}; }}
        .wordmark {{ font-size: 36pt; font-weight: 900; letter-spacing: -2pt;
                     color: #111; text-transform: uppercase; line-height: 1; }}
        .doc-label {{ text-align: right; font-size: 8.5pt; font-weight: 700;
                      letter-spacing: 3pt; color: #111; text-transform: uppercase; }}
        .doc-number {{ text-align: right; font-size: 20pt; font-weight: 900;
                       color: {brand}; margin-top: 4pt; letter-spacing: -0.5pt; }}
        .section-title {{ font-size: 8pt; letter-spacing: 2.5pt; color: #111;
                          text-transform: uppercase; margin-bottom: 6pt;
                          font-weight: 700; }}
        .section-title::before {{ content: "◼ "; color: {brand}; }}
        .party-name {{ font-weight: 700; font-size: 11pt; }}
        .party-email {{ color: #555; font-size: 9.5pt; }}
        table.items {{ width: 100%; border-collapse: collapse; margin-bottom: 18pt; }}
        table.items th {{ text-align: left; font-size: 8pt; letter-spacing: 2pt;
                          color: #fff; background: #111;
                          padding: 10pt 8pt; font-weight: 700; text-transform: uppercase; }}
        table.items td {{ padding: 11pt 8pt; border-bottom: 0.5pt solid #ddd; }}
        table.items tr:nth-child(even) td {{ background: #fafafa; }}
        .totals {{ width: 50%; margin-left: auto; }}
        .totals .row {{ display: flex; justify-content: space-between; padding: 6pt 0; }}
        .totals .row.grand {{ background: {brand}; color: #fff;
                              padding: 12pt 14pt; margin-top: 8pt;
                              font-weight: 700; font-size: 13pt;
                              text-transform: uppercase; letter-spacing: 1pt; }}
        .paid-block {{ margin-top: 26pt; padding: 16pt 18pt;
                       background: #111; color: #fff;
                       border-left: 8pt solid {brand}; }}
        .paid-block .kv .k, .paid-block .kv .v {{ color: #fff; }}
        .paid-title {{ font-size: 9pt; letter-spacing: 3pt; text-transform: uppercase;
                       color: {brand}; font-weight: 700; margin-bottom: 6pt; }}
        .pay-info {{ margin-top: 18pt; padding: 16pt 18pt; background: #fafafa;
                     border-left: 4pt solid {brand}; }}
        .notes {{ margin-top: 22pt; padding: 14pt 16pt; background: #fafafa;
                  border-left: 4pt solid #111; color: #333; }}
        """

    # Default: mono (Linear/Vercel aesthetic)
    return base + f"""
    body {{ font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; }}
    .head {{ display: flex; justify-content: space-between; align-items: flex-start;
             border-bottom: 1px solid #111; padding-bottom: 14pt; margin-bottom: 26pt; }}
    .wordmark {{ font-size: 22pt; font-weight: 700; letter-spacing: -0.5pt; color: #111; }}
    .wordmark .dot {{ color: {brand}; }}
    .doc-label {{ text-align: right; font-size: 9pt; letter-spacing: 2.2pt;
                  color: #666; text-transform: uppercase; }}
    .doc-number {{ text-align: right; font-size: 16pt; font-weight: 600;
                   color: #111; margin-top: 2pt; font-variant-numeric: tabular-nums; }}
    .section-title {{ font-size: 8.5pt; letter-spacing: 1.8pt; color: #888;
                      text-transform: uppercase; margin-bottom: 6pt; }}
    .party-name {{ font-weight: 600; font-size: 11pt; color: #111; }}
    .party-email {{ color: #555; font-size: 9.5pt; }}
    table.items {{ width: 100%; border-collapse: collapse; margin-bottom: 18pt; }}
    table.items th {{ text-align: left; font-size: 8.5pt; letter-spacing: 1.6pt;
                      color: #888; text-transform: uppercase;
                      border-bottom: 1px solid #111; padding: 8pt 6pt; font-weight: 600; }}
    table.items td {{ padding: 10pt 6pt; border-bottom: 1px solid #EAEAEA;
                      vertical-align: top; }}
    .totals {{ width: 50%; margin-left: auto; }}
    .totals .row {{ display: flex; justify-content: space-between; padding: 5pt 0; }}
    .totals .row.grand {{ border-top: 1px solid #111; padding-top: 9pt;
                          margin-top: 4pt; font-weight: 700; font-size: 12pt; }}
    .paid-block {{ margin-top: 24pt; padding: 14pt 16pt;
                   background: #f8faf9; border-left: 3px solid {brand}; }}
    .paid-title {{ font-size: 9pt; letter-spacing: 1.8pt; text-transform: uppercase;
                   color: {brand}; font-weight: 600; margin-bottom: 6pt; }}
    .pay-info {{ margin-top: 18pt; padding: 14pt 16pt; background: #fafafa;
                 border: 1px solid #EAEAEA; }}
    .notes {{ margin-top: 22pt; padding-top: 14pt; border-top: 1px solid #EAEAEA; color: #444; }}
    """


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

    theme = (creator.get("invoice_theme") or "mono").lower()
    if theme not in {"mono", "atelier", "manuscript", "modernist"}:
        theme = "mono"
    brand = creator.get("brand_color") or "#111111"
    tier = (creator.get("subscription_tier") or "free").lower()
    is_free = tier == "free"

    creator_name = creator.get("business_name") or creator.get("name") or "Quill Creator"
    creator_email = creator.get("email") or ""
    crypto_address = creator.get("crypto_address") or ""
    tax_id = (creator.get("tax_id") or "").strip()
    logo_url = (creator.get("logo_url") or "").strip()
    notes = (inv.get("notes") or "").strip()
    tax_percent = float(inv.get("tax_percent") or 0)
    paid_at = _fmt_date(inv.get("paid_at"))
    tx_hash = (inv.get("payment_tx_hash") or "").strip()
    is_paid = inv.get("status") == "paid"

    paid_block = ""
    if is_paid:
        tx_row = (
            f'<div class="kv"><span class="k">Tx hash</span>'
            f'<span class="v mono">{escape(tx_hash)}</span></div>'
            if tx_hash else ""
        )
        paid_block = f"""
        <div class="seal-wrap">
          <div class="seal">{_wax_seal_svg(theme, brand)}</div>
          <div class="paid-block">
            <div class="paid-title">Payment confirmed</div>
            <div class="kv"><span class="k">Paid on</span><span class="v">{paid_at}</span></div>
            {tx_row}
          </div>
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

    # Header brand block — logo if present, otherwise wordmark + business name.
    if logo_url:
        brand_block = f'<img src="{escape(logo_url)}" class="logo-img" alt="logo"/>'
        if creator.get("business_name"):
            brand_block += (
                f'<div style="margin-top:6pt;font-size:10pt;font-weight:600;color:#111">'
                f'{escape(creator_name)}</div>'
            )
    else:
        brand_block = (
            f'<div class="wordmark">{escape(creator_name)}</div>'
            f'<div style="font-size:9pt;color:#666;margin-top:2pt">Issued via Quill</div>'
        )
    if tax_id:
        brand_block += f'<div class="tax-id">Tax ID · {escape(tax_id)}</div>'

    quill_foot = (
        '<div class="quill-foot">Drafted with Quill · quillpay.org</div>'
        if is_free else ""
    )

    kv = (
        f'<div class="kv"><span class="k">Issued</span><span class="v">{_fmt_date(inv.get("created_at"))}</span></div>'
        f'<div class="kv"><span class="k">Due</span><span class="v">{_fmt_date(inv.get("due_date"))}</span></div>'
        f'<div class="kv"><span class="k">Currency</span><span class="v">{escape(currency)}</span></div>'
    )

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{escape(inv.get('number',''))}</title>
<style>
  {_theme_css(theme, brand)}
  .kv {{ display:flex; justify-content:space-between; padding: 3pt 0; font-size: 10pt; }}
  .kv .k {{ color:#666; }}
  .kv .v {{ color:#111; }}
  .meta {{ display: flex; justify-content: space-between; margin-bottom: 22pt; gap: 24pt; }}
  .meta .col {{ flex: 1; }}
</style></head><body>
  <div class="head">
    <div>{brand_block}</div>
    <div>
      <div class="doc-label">Invoice</div>
      <div class="doc-number">{escape(inv.get('number',''))}</div>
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
      {kv}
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

  {f'<div class="pay-info"><div class="section-title">Payment</div>{crypto_block}</div>' if crypto_block and not is_paid else ''}

  {notes_block}

  {quill_foot}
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
