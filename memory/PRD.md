# Lumen — PRD

## Original Problem Statement
**Lumen** (formerly CreatorPay) is a fintech platform built for creators to invoice clients, get paid globally,
split revenue with collaborators, sync earnings from creator platforms (YouTube, Twitch, Stripe),
and accept crypto/stablecoin payouts. The product is a unified financial OS for creators —
"Linear meets Stripe" aesthetic, dark-mode by default, premium high-contrast monochrome, with
smooth micro-animations powered by framer-motion.

## User Personas
- **Solo creator** — wants a clean invoicing flow + global card / stablecoin checkout.
- **Creator team / collective** — needs auto revenue splits to collaborators.
- **Multi-platform creator** — wants YouTube/Twitch/Stripe revenue unified in one ledger.

## Phase Plan & Status
- **Phase 1 (Foundation) — DONE**
  - React + FastAPI + MongoDB scaffolding
  - Emergent-managed Google Auth (session_id → cookie + Authorization fallback)
  - User & KYC schema, profile endpoints
- **Phase 2 (Invoicing) — DONE**
  - Invoice CRUD, builder UI, line items, tax, multi-currency
  - Email send/remind via Resend
  - Stripe Checkout via emergentintegrations (card + crypto)
  - Public invoice page + payment status polling
- **Phase 3 (Cross-border / Crypto) — DONE (sandbox)**
  - Multi-rail payouts: ACH, wire, USDC, USDT
  - Crypto wallet address per user
- **Phase 4 (Splits & Sync) — DONE (mocked sync)**
  - Collaborators + percentage splits (cap at 100%)
  - Auto split_payout on paid invoices (after 1.5% platform fee)
  - Mocked monthly revenue sync for YouTube/Twitch/Stripe with realistic jitter
- **Phase 5 (Tax & Polish) — DONE**
  - Tax summary endpoint (annual gross, est. income tax, est. SE tax)
  - CSV export (invoices + platform revenue + payouts)
  - Responsive, dark, monochrome Swiss/Linear aesthetic
- **AI** — Claude Sonnet 4.5 powered:
  - `/api/ai/followup/:invoice_id` — drafts polite follow-up emails
  - `/api/ai/forecast` — 30-day revenue forecast with one tactical suggestion

## Tech Stack
- Frontend: React 19 + react-router 7 + Tailwind + recharts + lucide-react + react-icons + sonner
- Backend: FastAPI + motor + emergentintegrations (Stripe + LLM) + resend + httpx
- DB: MongoDB
- LLM: Anthropic Claude Sonnet 4.5 via Emergent LLM Key
- Payments: Stripe (sandbox key `sk_test_emergent`)
- Email: Resend (`onboarding@resend.dev` sender)
- Auth: Emergent-managed Google Auth (`https://auth.emergentagent.com/`)

## API Endpoints
- Auth: `POST /api/auth/session`, `GET /api/auth/me`, `POST /api/auth/logout`
- Profile: `PUT /api/profile`, `POST /api/profile/kyc`
- Invoices: `GET/POST /api/invoices`, `GET/DELETE /api/invoices/:id`, `POST /api/invoices/:id/send`, `POST /api/invoices/:id/remind`
- Public: `GET /api/public/invoices/:id`, `POST /api/public/invoices/:id/checkout`
- Payments: `GET /api/payments/status/:session_id`, `POST /api/webhook/stripe`
- Splits: `GET/POST /api/splits`, `DELETE /api/splits/:id`
- Wallet: `GET /api/wallet`
- Payouts: `GET/POST /api/payouts`
- Platforms: `GET /api/platforms`, `POST /api/platforms/connect`, `POST /api/platforms/disconnect`, `POST /api/platforms/sync`
- Dashboard: `GET /api/dashboard`
- Tax: `GET /api/tax/summary?year=`
- AI: `POST /api/ai/followup/:invoice_id`, `POST /api/ai/forecast`

## Data Model (collections)
- `users` — user_id, email, name, picture, business_name, country, kyc_status, default_currency, crypto_address
- `user_sessions` — session_token, user_id, expires_at
- `invoices` — invoice_id, user_id, number, client_name, client_email, items, currency, tax_percent, totals, status, paid_at
- `collaborators` — split_id, user_id, name, email, role, percent
- `split_payouts` — per-collaborator share entries from paid invoices
- `wallet_entries` — credit/debit ledger
- `payouts` — payout_id, amount, rail, method, status, fee
- `platform_connections` — user_id, platform, handle, last_synced_at
- `platform_revenue` — user_id, platform, period (YYYY-MM), amount
- `payment_transactions` — Stripe session record (idempotent)

## Roadmap / Backlog
- P1: Real Stripe Connect Express onboarding (currently single platform account)
- P1: Real platform OAuth (YouTube Data API, Twitch Helix, Stripe Connect) replacing sandbox sync
- P2: Recurring invoices / subscriptions
- P2: PDF invoice download (server-rendered)
- P2: Webhooks for collaborators (notify on share paid)
- P2: Multi-user team accounts with roles
- P2: Mobile-optimised public pay page

## Test Credentials
Auth is via Google OAuth (Emergent-managed). Backend test sessions can be seeded directly in
MongoDB (see `/app/memory/test_credentials.md` for the testing-agent recipe).
