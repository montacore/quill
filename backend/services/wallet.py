"""Wallet aggregation."""
from typing import Dict

from db import db
from utils import serialize_doc


async def get_wallet_data(user_id: str) -> dict:
    entries = await db.wallet_entries.find({"user_id": user_id}, {"_id": 0}).to_list(2000)
    balances: Dict[str, float] = {}
    for e in entries:
        c = e["currency"]
        sign = 1 if e["type"] == "credit" else -1
        balances[c] = balances.get(c, 0.0) + sign * float(e["amount"])
    balances = {k: round(v, 2) for k, v in balances.items()}
    return {"balances": balances, "recent_entries": [serialize_doc(e) for e in entries[-20:][::-1]]}
