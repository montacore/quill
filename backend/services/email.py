"""Resend email helpers."""
import asyncio
import logging
import resend

from config import SENDER_EMAIL

logger = logging.getLogger("quill")


async def send_email_async(to: str, subject: str, html: str):
    """Send email via Resend without blocking the event loop."""
    try:
        params = {"from": SENDER_EMAIL, "to": [to], "subject": subject, "html": html}
        return await asyncio.to_thread(resend.Emails.send, params)
    except Exception as e:
        logger.warning(f"Email send failed to {to}: {e}")
        return None


# ───────────────────────────────────────────────────────────────────────────
# Shared layout
# ───────────────────────────────────────────────────────────────────────────
def _wrap(inner: str) -> str:
    return f"""
    <div style="background:#0A0A0A;padding:32px;font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#fff">
      <div style="max-width:600px;margin:0 auto;background:#121212;border:1px solid #262626;padding:32px">
        {inner}
        <p style="margin-top:32px;color:#71717a;font-size:12px;border-top:1px solid #262626;padding-top:16px">
          Quill is non-custodial — funds move directly between wallets. This is an informational notification, not a custody event.
        </p>
        <p style="color:#71717a;font-size:11px;margin-top:8px">Powered by Quill — the financial hub built for creators.</p>
      </div>
    </div>
    """


# ───────────────────────────────────────────────────────────────────────────
# Money-movement templates
# ───────────────────────────────────────────────────────────────────────────
def payment_received_html(inv: dict, creator_name: str) -> str:
    """Email to the CREATOR when their invoice is confirmed paid (money IN)."""
    inner = f"""
      <div style="font-size:11px;letter-spacing:0.2em;color:#10B981;text-transform:uppercase">Money in</div>
      <h1 style="font-size:28px;margin:8px 0 16px;color:#fff">Payment received</h1>
      <p style="color:#a1a1aa;line-height:1.6">
        Hi {creator_name}, your invoice <strong style="color:#fff">{inv['number']}</strong> from
        <strong style="color:#fff">{inv['client_name']}</strong> just settled on-chain.
      </p>
      <div style="margin:24px 0;padding:20px;background:#0A0A0A;border:1px solid #262626">
        <div style="font-size:11px;letter-spacing:0.15em;color:#71717a;text-transform:uppercase">Amount</div>
        <div style="font-size:32px;color:#10B981;font-family:monospace;margin-top:4px">
          +{inv['total']:.2f} {inv['currency']}
        </div>
        <div style="color:#71717a;font-size:12px;margin-top:8px;font-family:monospace">
          Tx: {(inv.get('payment_tx_hash') or '—')[:32]}{'…' if inv.get('payment_tx_hash') and len(inv['payment_tx_hash']) > 32 else ''}
        </div>
      </div>
      <p style="color:#a1a1aa;font-size:14px">
        Your wallet ledger has been updated. Collaborator splits (if any) were scheduled.
      </p>
    """
    return _wrap(inner)


def payment_receipt_html(inv: dict, creator_name: str) -> str:
    """Email to the CLIENT/PAYER confirming their payment landed (receipt)."""
    inner = f"""
      <div style="font-size:11px;letter-spacing:0.2em;color:#71717a;text-transform:uppercase">Receipt</div>
      <h1 style="font-size:28px;margin:8px 0 16px;color:#fff">Payment confirmed</h1>
      <p style="color:#a1a1aa;line-height:1.6">
        Hi {inv['client_name']}, your payment to <strong style="color:#fff">{creator_name}</strong> for invoice
        <strong style="color:#fff">{inv['number']}</strong> has been confirmed on-chain. Thank you.
      </p>
      <div style="margin:24px 0;padding:20px;background:#0A0A0A;border:1px solid #262626">
        <div style="display:flex;justify-content:space-between;margin-bottom:8px">
          <span style="color:#71717a;font-size:12px">Invoice</span>
          <span style="color:#fff;font-family:monospace">{inv['number']}</span>
        </div>
        <div style="display:flex;justify-content:space-between;margin-bottom:8px">
          <span style="color:#71717a;font-size:12px">Paid to</span>
          <span style="color:#fff">{creator_name}</span>
        </div>
        <div style="display:flex;justify-content:space-between;margin-bottom:8px">
          <span style="color:#71717a;font-size:12px">Amount</span>
          <span style="color:#fff;font-family:monospace">{inv['total']:.2f} {inv['currency']}</span>
        </div>
        <div style="display:flex;justify-content:space-between">
          <span style="color:#71717a;font-size:12px">Transaction</span>
          <span style="color:#fff;font-family:monospace;font-size:11px">{(inv.get('payment_tx_hash') or '—')[:24]}{'…' if inv.get('payment_tx_hash') and len(inv['payment_tx_hash']) > 24 else ''}</span>
        </div>
      </div>
      <p style="color:#71717a;font-size:12px">Keep this email for your records.</p>
    """
    return _wrap(inner)


def split_scheduled_html(split: dict, inv: dict, creator_name: str) -> str:
    """Email to a COLLABORATOR when their split is scheduled (money OUT preview)."""
    inner = f"""
      <div style="font-size:11px;letter-spacing:0.2em;color:#F59E0B;text-transform:uppercase">Split scheduled</div>
      <h1 style="font-size:28px;margin:8px 0 16px;color:#fff">You're getting paid</h1>
      <p style="color:#a1a1aa;line-height:1.6">
        Hi {split['name']}, <strong style="color:#fff">{creator_name}</strong> has scheduled your
        {split['percent']:.1f}% revenue split from invoice <strong style="color:#fff">{inv['number']}</strong>
        ({inv['client_name']}), now confirmed paid.
      </p>
      <div style="margin:24px 0;padding:20px;background:#0A0A0A;border:1px solid #262626">
        <div style="font-size:11px;letter-spacing:0.15em;color:#71717a;text-transform:uppercase">Your share</div>
        <div style="font-size:32px;color:#F59E0B;font-family:monospace;margin-top:4px">
          {split['amount']:.2f} {inv['currency']}
        </div>
        <div style="color:#71717a;font-size:12px;margin-top:8px">
          {split['percent']:.1f}% of {inv['total']:.2f} {inv['currency']}
        </div>
      </div>
      <p style="color:#a1a1aa;font-size:14px">
        {creator_name} will settle this with you directly. Quill does not move the funds — we only schedule and log the split.
      </p>
    """
    return _wrap(inner)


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
        <div style="font-size:11px;letter-spacing:0.2em;color:#71717a;text-transform:uppercase">Quill Invoice</div>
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
        <p style="margin-top:24px;color:#71717a;font-size:12px">Powered by Quill — the financial hub built for creators.</p>
      </div>
    </div>
    """



# ───────────────────────────────────────────────────────────────────────────
# Subscription renewal
# ───────────────────────────────────────────────────────────────────────────
def _renewal_html(inv: dict, app_base: str) -> str:
    pay_url = f"{app_base.rstrip('/')}/checkout/{inv.get('sub_invoice_id', '')}"
    tier = (inv.get("tier") or "pro").title()
    interval = (inv.get("interval") or "monthly").title()
    amount_usd = inv.get("amount_usd", 0)
    amount_crypto = inv.get("amount_crypto", 0)
    chain = (inv.get("chain") or "eth").upper()
    pay_to = inv.get("pay_to_address", "")
    inner = f"""
      <div style="font-size:11px;letter-spacing:0.2em;color:#FFD9B5;text-transform:uppercase">Renewal due</div>
      <h1 style="font-size:28px;margin:8px 0 16px;color:#fff">Your Quill {tier} renewal</h1>
      <p style="color:#a1a1aa;line-height:1.55;margin:0 0 24px">
        Heads up — your {interval.lower()} {tier} subscription renews soon. Pay the invoice below
        in {chain} to keep your account active. No payment, no problem — your account just steps
        down to the free tier on the renewal date.
      </p>
      <div style="background:#0A0A0A;border:1px solid #262626;padding:20px;margin:24px 0">
        <div style="color:#a1a1aa;font-size:12px;text-transform:uppercase;letter-spacing:0.18em">Amount</div>
        <div style="color:#fff;font-size:28px;margin-top:6px">{amount_crypto} {chain}</div>
        <div style="color:#71717a;font-size:13px;margin-top:4px">≈ ${amount_usd:.2f} USD</div>
        <div style="color:#a1a1aa;font-size:12px;text-transform:uppercase;letter-spacing:0.18em;margin-top:18px">Send to</div>
        <div style="color:#fff;font-family:ui-monospace,Menlo,monospace;font-size:13px;margin-top:6px;word-break:break-all">{pay_to}</div>
      </div>
      <div style="margin-top:32px;text-align:center">
        <a href="{pay_url}" style="display:inline-block;background:linear-gradient(180deg,#FFF6E5,#FFD9B5);color:#1F1B17;padding:14px 28px;text-decoration:none;font-weight:600;border-radius:6px">View renewal invoice</a>
      </div>
    """
    return _wrap(inner)


async def send_renewal_email(to: str, inv: dict, app_base: str = "https://quill.app"):
    """Email a customer that their subscription renewal invoice is ready to pay."""
    tier = (inv.get("tier") or "pro").title()
    subject = f"Your Quill {tier} renewal invoice is ready"
    html = _renewal_html(inv, app_base)
    return await send_email_async(to, subject, html)
