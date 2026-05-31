"""On-chain payment verification via public block explorers.

Goal: given an invoice's recipient `crypto_address` and a payer-supplied
`payment_tx_hash`, confirm the transaction exists, is confirmed on-chain,
and pays the recipient.

We intentionally do NOT verify the *amount* against the invoice fiat total —
Quill stores fiat totals but accepts arbitrary crypto, and there is no
price oracle wired in. Auto-verification therefore proves "the payer
broadcast a confirmed tx to the creator's wallet" — the creator retains
the manual `confirm-payment` action as a final fallback.

Public endpoints (no key required, low volume MVP):
  • BTC  — https://mempool.space/api/tx/{hash}
  • ETH  — https://api.etherscan.io/api?module=proxy&action=eth_getTransactionByHash
           +  &action=eth_getTransactionReceipt  (keyless free tier)
  • SOL  — https://api.mainnet-beta.solana.com  (JSON-RPC getTransaction)
"""
from __future__ import annotations

import logging
import re
from typing import Literal, Optional, Tuple

import httpx

logger = logging.getLogger("quill.verifier")

Chain = Literal["btc", "eth", "sol"]

# ---------------------------------------------------------------------------
# Chain detection from the recipient address (the source of truth — the payer
# can only have sent to the creator's single advertised address, so the chain
# is determined by that address's format).
# ---------------------------------------------------------------------------
_ETH_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
_BTC_RE = re.compile(r"^(bc1[a-z0-9]{20,80}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})$")
_SOL_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")  # base58, no 0/O/I/l


def detect_chain(address: str) -> Optional[Chain]:
    if not address:
        return None
    a = address.strip()
    if _ETH_RE.match(a):
        return "eth"
    if _BTC_RE.match(a):
        return "btc"
    if _SOL_RE.match(a):
        return "sol"
    return None


# ---------------------------------------------------------------------------
# Per-chain verifiers — each returns (ok, info_dict).
# ok=True ⇒ tx confirmed and recipient matches. ok=False ⇒ tx pending,
# missing, or sent to a different address. `info` is a small structured
# payload (status, confirmations, recipient) for logging.
# ---------------------------------------------------------------------------
async def _verify_btc(client: httpx.AsyncClient, tx_hash: str, address: str) -> Tuple[bool, dict]:
    r = await client.get(f"https://mempool.space/api/tx/{tx_hash}")
    if r.status_code == 404:
        return False, {"chain": "btc", "status": "not_found", "confirmations": 0}
    r.raise_for_status()
    try:
        data = r.json()
    except ValueError:
        return False, {"chain": "btc", "status": "not_found", "confirmations": 0}
    if not isinstance(data, dict):
        return False, {"chain": "btc", "status": "not_found", "confirmations": 0}
    status = data.get("status", {}) or {}
    confirmed = bool(status.get("confirmed"))
    recipients = {v.get("scriptpubkey_address") for v in data.get("vout", []) if v.get("scriptpubkey_address")}
    address_match = address in recipients
    # Confirmation count = tip_height - block_height + 1 (only once mined)
    confirmations = 0
    if confirmed and status.get("block_height") is not None:
        try:
            tip_r = await client.get("https://mempool.space/api/blocks/tip/height")
            tip_r.raise_for_status()
            tip = int(tip_r.text.strip())
            confirmations = max(0, tip - int(status["block_height"]) + 1)
        except Exception:
            confirmations = 1  # mined but tip unknown — conservative fallback
    return (
        confirmed and address_match,
        {
            "chain": "btc",
            "status": "confirmed" if confirmed else "mempool",
            "address_match": address_match,
            "confirmations": confirmations,
        },
    )


async def _verify_eth(client: httpx.AsyncClient, tx_hash: str, address: str) -> Tuple[bool, dict]:
    base = "https://api.etherscan.io/api"
    # 1) Was it broadcast?
    tx_r = await client.get(base, params={"module": "proxy", "action": "eth_getTransactionByHash", "txhash": tx_hash})
    tx_r.raise_for_status()
    tx_payload = tx_r.json().get("result")
    # Etherscan may return a plain string (rate-limit, "invalid hash") under `result` —
    # treat anything non-dict as "tx not found" so we don't blow up.
    if not isinstance(tx_payload, dict):
        return False, {"chain": "eth", "status": "not_found"}
    to_addr = (tx_payload.get("to") or "").lower()
    address_match = to_addr == address.lower()
    # 2) Has it been mined? (receipt has a blockNumber once mined)
    rc_r = await client.get(base, params={"module": "proxy", "action": "eth_getTransactionReceipt", "txhash": tx_hash})
    rc_r.raise_for_status()
    receipt = rc_r.json().get("result")
    if not isinstance(receipt, dict):
        receipt = {}
    confirmed = bool(receipt.get("blockNumber")) and receipt.get("status") == "0x1"
    return (
        confirmed and address_match,
        {
            "chain": "eth",
            "status": "confirmed" if confirmed else "pending",
            "address_match": address_match,
        },
    )


async def _verify_sol(client: httpx.AsyncClient, tx_hash: str, address: str) -> Tuple[bool, dict]:
    rpc_url = "https://api.mainnet-beta.solana.com"
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTransaction",
        "params": [tx_hash, {"encoding": "jsonParsed", "commitment": "confirmed", "maxSupportedTransactionVersion": 0}],
    }
    r = await client.post(rpc_url, json=payload)
    r.raise_for_status()
    body = r.json()
    result = body.get("result")
    if not result:
        return False, {"chain": "sol", "status": "not_found"}
    if result.get("meta", {}).get("err") is not None:
        return False, {"chain": "sol", "status": "tx_error"}
    # Recipient match: scan account keys (signer + writable accounts include the recipient).
    keys = []
    msg = result.get("transaction", {}).get("message", {})
    for k in msg.get("accountKeys", []):
        keys.append(k.get("pubkey") if isinstance(k, dict) else k)
    address_match = address in keys
    return (
        address_match,
        {"chain": "sol", "status": "confirmed", "address_match": address_match},
    )


_DISPATCH = {"btc": _verify_btc, "eth": _verify_eth, "sol": _verify_sol}


async def verify_payment(chain: Chain, tx_hash: str, address: str) -> Tuple[bool, dict]:
    """Return (ok, info). `ok` is True only if tx is confirmed AND pays `address`."""
    fn = _DISPATCH.get(chain)
    if not fn:
        return False, {"status": "unsupported_chain"}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            return await fn(client, tx_hash.strip(), address.strip())
    except httpx.HTTPError as exc:
        logger.warning("verifier %s http_error tx=%s err=%s", chain, tx_hash, exc)
        return False, {"status": "explorer_error", "error": str(exc)}
    except Exception as exc:  # pragma: no cover — defensive
        logger.exception("verifier %s unexpected error", chain)
        return False, {"status": "internal_error", "error": str(exc)}
