"""Wallet aggregation."""
from typing import Dict

from ..db import db
from ..utils import serialize_doc


async def get_wallet_data(user_id: str) -> dict:
    entries = await db.wallet_entries.find({"user_id": user_id}, {"_id": 0}).to_list(2000)
    payouts = await db.payouts.find({"user_id": user_id}, {"_id": 0}).to_list(500)
    balances: Dict[str, float] = {}
    for e in entries:
        c = e["currency"]
        balances[c] = balances.get(c, 0.0) + (float(e["amount"]) if e["type"] == "credit" else -float(e["amount"]))
    for p in payouts:
        if p["status"] in ("pending", "processing", "completed"):
            c = p["currency"]
            balances[c] = balances.get(c, 0.0) - float(p["amount"])
    balances = {k: round(v, 2) for k, v in balances.items()}
    return {"balances": balances, "recent_entries": [serialize_doc(e) for e in entries[-20:][::-1]]}
