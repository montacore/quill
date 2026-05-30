# Lumen — PRD

## Original Problem Statement
Rebrand CreatorPay → **Lumen**, keep the Linear-meets-Stripe dark aesthetic, add smooth
animations, and pivot the payment flow from Stripe to a **Direct Wallet (no-KYC) crypto
payment** model. Creators get paid directly to a wallet address they control — no card
processor, no KYC, no platform fee from a third party.

## Product Vision
The financial OS for modern creators: invoice in any currency, accept stablecoins direct
to wallet, auto-split revenue with collaborators, and sync earnings from YouTube, Twitch,
and Patreon into one ledger.

## Personas
- **Solo creator** — wants a single invoice link clients can pay without signing up.
- **Creator collective** — needs auto-splits when an invoice gets paid.
- **Agency manager** — needs a single ledger view across platforms + invoices.

## Core Requirements (current scope)
1. Google sign-in (Emergent-managed)
2. Settings: single `crypto_address` field (BTC / ETH / SOL / USDC EVM)
3. Invoices: draft → sent → pending_confirmation → paid (or overdue / cancelled)
4. Public invoice link: QR code + copy address + "I've sent it" button (with optional tx_hash)
5. Creator confirms incoming transfer from Invoices page → splits + wallet credit fire
6. Revenue splits: % per collaborator, applied on paid via `_apply_paid_invoice`
7. Platform sync (sandbox): YouTube, Twitch, Patreon
8. Dashboard: monthly chart, recent activity, KPIs
9. Wallet ledger: credits/debits with 1.5% platform fee
10. AI follow-up email drafts (Emergent LLM key — Gemini)

## Direct Wallet Payment State Machine
```
draft ──(send)──▶ sent ──(/public/.../mark-sent)──▶ pending_confirmation ──(/.../confirm-payment)──▶ paid
                                                                                          │
                                                                                          ├─ wallet credit (amount * 0.985)
                                                                                          ├─ platform fee row (amount * 0.015)
                                                                                          └─ split_payouts per collaborator
```

## API Surface
- `POST /api/invoices` — create
- `POST /api/invoices/{id}/send` — email + status=sent
- `GET  /api/public/invoices/{id}` — unauthed payer view (returns creator.crypto_address)
- `POST /api/public/invoices/{id}/mark-sent` — unauthed, payer claims sent (+ optional tx_hash)
- `POST /api/invoices/{id}/confirm-payment` — auth, creator confirms → status=paid
- `PUT  /api/profile` — save crypto_address, business info
- `GET/POST /api/platforms/(connect|sync|disconnect)` — yt / twitch / patreon (sandbox)
- `GET  /api/dashboard` — KPIs + monthly chart (keys: YouTube / Twitch / Patreon / Invoices)
- `GET  /api/wallet` — credit/debit ledger

## DB Schema
- `users` { user_id, email, google_id, name, picture, business_name, crypto_address, created_at }
- `invoices` { invoice_id, user_id, number, client_name, client_email, currency, line_items, subtotal, total, status, payment_sent_at, payment_tx_hash, paid_at, created_at }
- `collaborators` (splits) { split_id, user_id, name, email, percent }
- `split_payouts` { split_payout_id, user_id, invoice_id, collaborator_id, amount, percent, currency, status }
- `wallet_entries` { entry_id, user_id, type, source, invoice_id, amount, fee, currency, created_at }
- `platform_connections` { platform: youtube | twitch | patreon, status, last_synced_at }
- `revenue_rows` { user_id, platform, label, amount, currency, dated_at }
- `sessions` { user_id, session_token, expires_at }

## Tech Stack
- Frontend: React 18 + Tailwind + Shadcn UI + framer-motion + qrcode.react + react-icons
- Backend: FastAPI + Motor (MongoDB) + Pydantic
- Integrations: Emergent LLM Key (Gemini for AI follow-ups), Resend (email),
  Emergent-managed Google Auth
- **Removed:** Stripe Checkout, stripe SDK, STRIPE_API_KEY env var, all webhook routes

## Test Credentials
See `/app/memory/test_credentials.md`. Auth uses session_token cookies seeded directly
into the DB for automated tests.

## Completed (Feb 2026)
- ✅ Full rebrand CreatorPay → Lumen (logo, copy, route, meta)
- ✅ Linear-meets-Stripe dark theme preserved (zinc-950 base, emerald accents, glassmorph)
- ✅ framer-motion entrance + hover animations across Landing, Dashboard, Invoices
- ✅ Stripe FULLY removed from code (server.py, Platforms.jsx, Landing.jsx, Dashboard.jsx),
  env (STRIPE_API_KEY), and deps (`pip uninstall stripe`, removed from requirements.txt)
- ✅ Replaced 3rd platform: Stripe → **Patreon** (sync, chart keys, icons, marketing copy)
- ✅ Direct Wallet flow end-to-end:
   - Settings → save `crypto_address`
   - Public invoice → QR (qrcode.react) + copy address + "I've sent it" (+ optional tx_hash)
   - Email notification to creator on mark-sent
   - Invoices page → "Confirm payment" button on pending_confirmation rows
   - `_apply_paid_invoice` → wallet credit (98.5%) + platform fee (1.5%) + split_payouts
- ✅ Invoices row now surfaces `payment_tx_hash` as a truncated chip with copy button
  and an auto-detected block-explorer link (Etherscan / mempool.space / Solscan) — or
  an inline "no tx hash provided" fallback (`/app/frontend/src/pages/Invoices.jsx`)
- ✅ Replaced `window.confirm()` on confirm-payment with a shadcn `AlertDialog` that
  shows invoice number, amount, full tx hash + copy + explorer link, and a clear
  warning (cannot be undone, triggers payouts + 1.5% fee). Confirming flips status
  to `paid`. Amber warning shown when no hash was provided.
- ✅ Testing: 15/15 backend pytest (iteration_2) + 7/7 frontend Playwright (iteration_3) pass
- ✅ Regression suite at `/app/backend/tests/test_direct_wallet.py`
- ✅ **Backend modular refactor (Feb 2026)** — gutted 934-line `server.py` into:
   - `routes/` (auth, invoices, public, splits, payouts, platforms, wallet, dashboard, tax, ai, profile, health)
   - `services/` (email, invoice_engine, wallet)
   - Shared modules: `config.py`, `db.py`, `deps.py`, `models.py`, `utils.py`
   - New `server.py` is ~70 lines: FastAPI app + `/api` APIRouter mount + CORS + Mongo shutdown
   - All relative imports converted to absolute (working dir = `/app/backend`)
   - Post-refactor regression: **31/31** pytest pass (iteration_4)
- ✅ Bug fix uncovered by refactor tests: `routes/platforms.py` & `routes/dashboard.py` were
   stepping months with `timedelta(days=30*i)`, which duplicated months / skipped Feb 2026.
   Replaced with `dateutil.relativedelta(months=i)` — always yields 6 distinct months.
- ✅ **Iteration-4 review fixes (Feb 2026)**:
   - `routes/auth.py` — session dedup via `replace_one({"session_token": …}, upsert=True)`
     and `expires_at` now stored as native BSON datetime (was ISO string)
   - `server.py` startup — created TTL index on `user_sessions.expires_at` (expireAfterSeconds=0)
     plus a unique index on `session_token`
   - `routes/payouts.py` — writes a `debit` row to `wallet_entries` on payout creation,
     and `services/wallet.py::get_wallet_data` no longer double-subtracts payouts.
     `wallet_entries` is now the single source of truth for balance math.
   - Test coverage extended: payout test now asserts balance drops by exactly the payout
     amount and that a `source="payout"` debit appears in recent_entries.

## Backlog / Roadmap
**P1**
- Simplify `_apply_paid_invoice` signature now that Stripe path is gone
- a11y polish across pages (the tx chip + dialog now have aria-labels — extend pattern to other icon-only buttons)

**P2**
- Recurring invoices
- PDF invoice download

**P3 / Future**
- Auto-verify crypto payments by polling block explorers (Etherscan, Solscan, mempool.space)
  → removes the manual creator-confirmation step entirely
- Real OAuth for YouTube / Twitch / Patreon (currently sandbox-synced)
- Multi-wallet per chain (separate BTC / ETH / SOL addresses)
- Public profile pages for creators

## Notes for Next Agent
- `/api/public/invoices/{id}/mark-sent` is **intentionally unauthenticated** — anyone with
  the invoice link can flip it to pending_confirmation. Final source of truth is the
  creator's manual confirm. Documented and accepted.
- All Stripe code/env/deps are gone. If you see "Stripe" anywhere in code, it's a regression.
- PRD.md may still mention Stripe in this "Removed" history section — that's fine.
