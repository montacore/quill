"""Annual tax summary."""
from datetime import datetime
from typing import Dict, Optional

from fastapi import APIRouter, Depends

from ..db import db
from ..deps import current_user
from ..utils import now_utc

router = APIRouter(prefix="/tax", tags=["tax"])


@router.get("/summary")
async def tax_summary(user=Depends(current_user), year: Optional[int] = None):
    y = year or now_utc().year
    invoices = await db.invoices.find({"user_id": user["user_id"], "status": "paid"}, {"_id": 0}).to_list(1000)
    revenue = await db.platform_revenue.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(1000)
    inv_total = 0.0
    plat_totals: Dict[str, float] = {}
    for inv in invoices:
        if inv.get("paid_at"):
            try:
                if datetime.fromisoformat(inv["paid_at"]).year == y:
                    inv_total += float(inv["total"])
            except Exception:
                pass
    for r in revenue:
        try:
            ry = int(r["period"].split("-")[0])
            if ry == y:
                plat_totals[r["platform"]] = plat_totals.get(r["platform"], 0) + float(r["amount"])
        except Exception:
            pass
    gross = inv_total + sum(plat_totals.values())
    return {
        "year": y,
        "invoice_revenue": round(inv_total, 2),
        "platform_revenue": {k: round(v, 2) for k, v in plat_totals.items()},
        "gross_total": round(gross, 2),
        "estimated_tax_25pct": round(gross * 0.25, 2),
        "estimated_se_tax_15_3pct": round(gross * 0.153, 2),
    }
