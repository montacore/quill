"""Resend email helpers."""
import asyncio
import logging
import resend

from ..config import SENDER_EMAIL

logger = logging.getLogger("lumen")


async def send_email_async(to: str, subject: str, html: str):
    """Send email via Resend without blocking the event loop."""
    try:
        params = {"from": SENDER_EMAIL, "to": [to], "subject": subject, "html": html}
        return await asyncio.to_thread(resend.Emails.send, params)
    except Exception as e:
        logger.warning(f"Email send failed to {to}: {e}")
        return None


def invoice_html(inv: dict, payment_url: str, creator_name: str) -> str:
    items_rows = "".join(
        f"<tr><td style='padding:8px;border-bottom:1px solid #262626;color:#a1a1aa'>{it['description']}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #262626;text-align:right;color:#fff;font-family:monospace'>{it['quantity']}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #262626;text-align:right;color:#fff;font-family:monospace'>{it['unit_price']:.2f}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #262626;text-align:right;color:#fff;font-family:monospace'>{it['quantity']*it['unit_price']:.2f}</td></tr>"
        for it in inv["items"]
    )
    return f"""
    <div style="background:#0A0A0A;padding:32px;font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#fff">
      <div style="max-width:600px;margin:0 auto;background:#121212;border:1px solid #262626;padding:32px">
        <div style="font-size:11px;letter-spacing:0.2em;color:#71717a;text-transform:uppercase">Lumen Invoice</div>
        <h1 style="font-size:32px;margin:8px 0 24px;color:#fff">Invoice {inv['number']}</h1>
        <p style="color:#a1a1aa">From <strong style="color:#fff">{creator_name}</strong></p>
        <p style="color:#a1a1aa">To <strong style="color:#fff">{inv['client_name']}</strong></p>
        <table style="width:100%;border-collapse:collapse;margin-top:24px">
          <thead><tr>
            <th style="text-align:left;padding:8px;color:#71717a;font-size:11px;letter-spacing:0.15em;text-transform:uppercase;border-bottom:1px solid #262626">Item</th>
            <th style="text-align:right;padding:8px;color:#71717a;font-size:11px;letter-spacing:0.15em;text-transform:uppercase;border-bottom:1px solid #262626">Qty</th>
            <th style="text-align:right;padding:8px;color:#71717a;font-size:11px;letter-spacing:0.15em;text-transform:uppercase;border-bottom:1px solid #262626">Price</th>
            <th style="text-align:right;padding:8px;color:#71717a;font-size:11px;letter-spacing:0.15em;text-transform:uppercase;border-bottom:1px solid #262626">Total</th>
          </tr></thead>
          <tbody>{items_rows}</tbody>
        </table>
        <div style="margin-top:24px;text-align:right;font-family:monospace">
          <div style="color:#a1a1aa">Subtotal: {inv['subtotal']:.2f} {inv['currency']}</div>
          <div style="color:#a1a1aa">Tax: {inv['tax_amount']:.2f} {inv['currency']}</div>
          <div style="color:#fff;font-size:24px;margin-top:8px">Total: {inv['total']:.2f} {inv['currency']}</div>
        </div>
        <div style="margin-top:32px;text-align:center">
          <a href="{payment_url}" style="display:inline-block;background:#fff;color:#0A0A0A;padding:14px 28px;text-decoration:none;font-weight:600;border-radius:6px">Pay Invoice</a>
        </div>
        <p style="margin-top:24px;color:#71717a;font-size:12px">Powered by Lumen — the financial hub built for creators.</p>
      </div>
    </div>
    """
