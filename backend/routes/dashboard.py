"""Dashboard KPIs + monthly chart."""
from collections import defaultdict
from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends

from db import db
from deps import current_user
from services.wallet import get_wallet_data
from utils import now_utc, serialize_doc

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
async def dashboard(user=Depends(current_user)):
    invoices = await db.invoices.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(1000)
    revenue = await db.platform_revenue.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(1000)
    wallet_data = await get_wallet_data(user["user_id"])

    total_paid = sum(float(i["total"]) for i in invoices if i.get("status") == "paid")
    pending_amount = sum(float(i["total"]) for i in invoices if i.get("status") in ("sent", "overdue"))
    pending_count = sum(1 for i in invoices if i.get("status") in ("sent", "overdue"))
    platform_total = sum(float(r["amount"]) for r in revenue)

    by_month = defaultdict(lambda: defaultdict(float))
    now = now_utc()
    for i in range(5, -1, -1):
        month = (now.replace(day=1) - relativedelta(months=i)).strftime("%Y-%m")
        by_month[month]["YouTube"] = 0
        by_month[month]["Twitch"] = 0
        by_month[month]["Patreon"] = 0
        by_month[month]["Invoices"] = 0
    for r in revenue:
        label = r["platform"].capitalize()
        if r["period"] in by_month:
            by_month[r["period"]][label] += float(r["amount"])
    for inv in invoices:
        if inv.get("status") == "paid" and inv.get("paid_at"):
            try:
                paid = datetime.fromisoformat(inv["paid_at"])
                m = paid.strftime("%Y-%m")
                if m in by_month:
                    by_month[m]["Invoices"] += float(inv["total"])
            except Exception:
                pass
    months_sorted = sorted(by_month.keys())
    chart = [{"month": m, **by_month[m]} for m in months_sorted]

    next_payout = sum(wallet_data["balances"].values())

    # Onboarding checklist state — used by the dashboard widget for new signups.
    has_wallet = bool(user.get("crypto_address"))
    has_sent_invoice = any(i.get("status") in ("sent", "paid", "overdue") for i in invoices)
    has_received_payment = any(i.get("status") == "paid" for i in invoices)
    onboarding = {
        "dismissed": bool(user.get("onboarding_dismissed", False)),
        "steps": {
            "add_wallet": has_wallet,
            "send_invoice": has_sent_invoice,
            "get_paid": has_received_payment,
        },
        "complete": has_wallet and has_sent_invoice and has_received_payment,
    }

    return {
        "kpis": {
            "total_earnings": round(total_paid + platform_total, 2),
            "pending_amount": round(pending_amount, 2),
            "pending_count": pending_count,
            "next_payout": round(next_payout, 2),
            "platform_total": round(platform_total, 2),
        },
        "wallet": wallet_data,
        "chart": chart,
        "recent_invoices": [serialize_doc(i) for i in invoices[:5]],
        "onboarding": onboarding,
    }


@router.post("/dashboard/onboarding/dismiss")
async def dismiss_onboarding(user=Depends(current_user)):
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {"onboarding_dismissed": True}},
    )
    return {"ok": True}
