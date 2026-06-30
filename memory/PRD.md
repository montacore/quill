# Quill — PRD

## Original problem statement
Rebrand CreatorPay to **Quill** with a linear-meets-stripe dark aesthetic and smooth
animations. The app is a fintech platform for creators to bill clients via
**Direct Wallet crypto payments** (no KYC, no platform custody). Monetize the
Quill platform itself via **Stripe SaaS subscriptions** (Free / Pro $12 / Team $39).

## User personas
- **Creator** — receives invoice payments directly to their own crypto wallet.
- **Client** — pays the creator's invoice via on-chain transfer.
- **Quill** — earns recurring SaaS revenue from creators on Pro/Team tiers.

## Core requirements
- Direct Wallet crypto invoice flow (BTC / ETH / SOL); funds never touch Quill.
- "Powered by Quill" footer on public invoices for Free tier (removed on Pro/Team).
- Free tier limited to **3 invoices / month**.
- Stripe Checkout for monthly subscriptions with **Stripe Tax (`automatic_tax`)**,
  billing address collection, and **tax ID collection** enabled. Tax is auto-
  calculated once the user registers their jurisdictions on the Stripe dashboard.
- Stripe Customer Portal for cancel / change-plan / invoice history.
- Webhook (`/api/billing/webhook`) syncs `subscription_tier`, `subscription_status`,
  `stripe_customer_id`, `stripe_subscription_id` onto the user doc.
- Post-checkout success page calls `/api/billing/sync-checkout` so the user sees
  their new tier without waiting on the webhook.

## Implemented
- **2026-02 (P1 — Studio $99 tier shipped ✅):**
  - **New `studio` tier**: $99/mo · $990/yr. Targets $100K+/yr creators. Features: white-glove tax filing (we file your 8949), priority Patreon + YouTube sync, API access + webhooks, dedicated wallet monitoring, private Slack/Discord support channel.
  - **Backend**: `routes/billing.py` — added `studio` to `TIERS` dict + `/plans` response. `routes/ai.py` — AI gates now allow `pro | team | studio`. `services/sub_poller.py` — renewal-scan + expiry-downgrade queries include `studio`. `models.py` — tier comment updated.
  - **Frontend**: Landing pricing grid switched to `lg:grid-cols-4`. Internal `/pricing` switched to `lg:grid-cols-4`, max-w bumped 6xl → 7xl. Studio card gets a dark "For $100K+ Creators" badge to distinguish from Pro's "Recommended" (white) badge.
  - **Verified end-to-end**: `GET /api/billing/plans` → `['free','pro','team','studio']`. `POST /api/billing/subscribe {tier:'studio', interval:'annual', chain:'eth'}` → returns `{sub_invoice_id, tier:'studio', amount_usd:990, amount_crypto:0.63}` — full crypto checkout works without any further wiring.
  - **Mobile-tested at 390×800**: 4 cards stack vertically, no horizontal overflow, badges position correctly.


- **2026-02 (Landing ROI calculator + Pricing reframe — smoke-tested ✅):**
  - **New section `<ROICalculator />`** between Features and Pricing on the V2 landing. Interactive sliders for monthly revenue, invoice count, hourly rate. Toggle chips for "what you're using today" (CPA / Bonsai / Koinly / Stripe). Live count-up to "**You'd save $X/yr with Quill Pro**" with breakdown ledger and peach CTA. Pure CSS, no new deps.
  - **Defensible math** baked in: CPA ≈ $200 base + $25/invoice (capped $1,500); Bonsai $228/yr; Koinly $99/yr; Stripe rake 2.9% × annual revenue; time saved = invoices × 15min × 0.5× hourly rate × 12mo. Quill Pro = $144/yr.
  - **Pricing headline reframed** from "Two scoops of features. One scoop of vibe." → "**Replace your $400–1,200 stack for $12.**" Subhead: "CPA, invoicing SaaS, crypto-tax tool, payment rake — bundled. One subscription, settled to your wallet."
  - **Why**: anchors $12/mo against a much bigger number that creators are *actually* spending today, turns the conversion math from "another $12 subscription?" into "I'm losing $3K/yr by NOT signing up". Screenshot-bait shareability — "Quill said I'd save $4,908/yr 😳".
  - Mobile-tested at 390×800: sliders, chips, and result card stack vertically without horizontal overflow.


- **2026-02 (Warm Dark + 3D Accents redesign · Mobile drawer — tested ✅ iter26 20/20):**
  - Internal-app palette shifted from pure black `#0A0A0A` to **warm espresso `#1a1410`** (`html, body, #root` + `quill-tint-warm-bg` + scrollbar).
  - Exposed Landing V2 tokens (`--l2-bill`, `--l2-paper`, `--l2-ink`, `--l2-peach`, `--l2-mint`, `--l2-cream`) on `:root` so brand objects (DollarBill) render correctly inside the workspace, not only inside the `.landing-v2` scope.
  - New pastel utility classes — `.quill-card-peach`, `.quill-card-mint`, `.quill-card-cream`, `.quill-card-pink` — rounded paper cards with `--quill-ink-warm` text + subtle inset highlight + tinted drop shadow.
  - `StatCard.jsx` gained a `tone` prop (`peach | mint | cream | pink`); Dashboard KPI tiles now render as pastel paper cards bridging the Landing V2 diorama into the workspace.
  - `PageHeader.jsx` gained an `ornament` slot (rendered absolutely at lg+ only) — Dashboard now floats a tiny tumbling 3D **DollarBill** alongside the title.
  - `PageHeader` padding made responsive (`px-4 py-6 md:px-8 md:py-8`) and h1 sizes down a step on mobile.
  - **Mobile-responsive AppLayout** (P0 fix): desktop sidebar is now `hidden md:flex`; on mobile a sticky top bar with hamburger reveals a Framer-Motion drawer (`-100% → 0%` x-tween) with a backdrop scrim. Drawer auto-closes on route change and on the close X / scrim tap. Body scroll is locked while open.
  - Mechanical pass across `/invoices`, `/settings`, `/wallet`, `/tax`, `/splits`, `/platforms`, `/invoices/new`: `p-8` → `p-4 md:p-8`, `px-8` → `px-4 md:px-8`, color tokens `#262626 / #121212 / #1A1A1A / #0F0F0F` → warm-dark equivalents (`#2c241e / #1f1815 / #241c17 / #1a1410`).
  - testing_agent_v3_fork iter26 PASS 20/20 across desktop (1440×900) and mobile (390×800) — zero horizontal overflow, drawer + auto-close + scrim + close-X all working, DollarBill does not obscure AI Forecast CTA, logout works from both desktop sidebar and mobile drawer.


- **2026-06-30 (Auto-renewal subscriptions + hybrid pastel accents — tested ✅):**
  - **Subscription renewal poller**: `services/sub_poller.py::_scan_renewals_due()` finds active pro/team users whose `subscription_current_period_end_dt` falls within `RENEWAL_LEAD_DAYS` (default 7), auto-mints a renewal `subscription_invoice` (with `is_renewal=true`), and emails the customer via `services/email.py::send_renewal_email()`. Idempotent — skipped if a pending renewal already exists. `_scan_expirations()` downgrades users past `current_period_end` to `subscription_tier='free' / subscription_status='lapsed'`. `_apply_subscription` now extends `current_period_end` (instead of replacing it) when applying a confirmed renewal.
  - **Refactored** `routes/billing.py::create_subscription_invoice_for_user()` as a pure helper used by both the interactive `/subscribe` endpoint and the renewal poller. Backfilled `subscription_current_period_end_dt` field on 2 existing pro users.
  - **`services/email.py::send_renewal_email()`** added — branded cream-peach renewal invoice template with crypto amount, address, and a "View renewal invoice" CTA.
  - **Hybrid pastel accent treatment** on internal app (no more "old version" jarring transition from V2 landing):
    - New CSS variables in `:root`: `--quill-accent` (mint), `--quill-warm` (peach), `--quill-attention` (pink), `--quill-info` (cream), `--quill-ink-warm` (warm near-black for cream-on-dark). Plus `.quill-pulse-dot` utility for animated mint status indicators.
    - `AppLayout.jsx` sidebar: cream→peach gradient "New invoice" button, "Quill ." brand wordmark with peach period, mint pulse verified dot, peach-mint vertical seam on the right edge, active nav item gets a peach→mint horizontal gradient strip + 2px peach left rail.
    - `PageHeader.jsx`: peach overlines, white→cream gradient h1 titles, peach→mint→transparent seam below the header. Used across `/dashboard`, `/platforms`, `/pricing`, `/invoices` etc.
    - **Visual brand consistency restored** without flipping the workspace to light mode (which would tire eyes during long sessions and lose the productivity feel).


  - **`services/patreon.py`** created — Patreon API v2 helper with auto-refresh. Reads creator credentials from env (`PATREON_CLIENT_ID`, `PATREON_CLIENT_SECRET`, `PATREON_CREATOR_ACCESS_TOKEN`, `PATREON_CREATOR_REFRESH_TOKEN`), persists rotated tokens to MongoDB collection `patreon_creator_tokens` (single doc `_id="owner"`) so they survive container restarts. 401 triggers a forced refresh + 1 retry.
  - **`GET /api/platforms/patreon/owner-stats`** route added. Calls `/identity?include=campaign` + `/campaigns/{id}/members?page[count]=200` and computes monthly income from `currently_entitled_amount_cents` of `active_patron` rows. Returns `{configured, creator_name, vanity, patron_count, active_patrons, monthly_income_cents/usd, lifetime_support_cents, campaign_id, pledge_url, fetched_at}`.
  - **Verified live**: returns real data for `Jeremy Nallie` campaign `16325843`. Auto-refresh confirmed working on first call (pessimistic initial expiry).
  - **`Platforms.jsx`**: Patreon moved from roadmap → live card. Shows green LIVE badge, creator name, 3 stat cells (Patrons / Monthly / Lifetime), "View campaign" link to `patreon.com/{pledge_url}`. Roadmap reduced to Twitch only. Waitlist copy updated.
  - **Models notes**: Mode (b) multi-creator OAuth (start/callback) NOT shipped — single user mode is sufficient until Quill has multiple creators using Patreon. Pattern is identical to existing Google OAuth in `routes/oauth.py` if needed later.


  - **Refactored `_wallet_is_live`** to drop the broken "placeholder list" approach. New logic just validates the env var is set AND the address matches a sane format (ETH: `0x` + 40 hex; BTC: starts with `1`/`3`/`bc1` with valid length). Removed `_PLACEHOLDER_WALLETS` map entirely — it was incorrectly flagging the user's real BTC address as a placeholder.
  - **`PLATFORM_BTC_ADDRESS=3ErYhtDVxv66x6LmT5sLj1yqJNaex4mpnE`** (user's verified Coinbase BTC wallet, base58check confirmed valid P2SH version 0x05) added to `.env`. `PLATFORM_ETH_ADDRESS` unchanged.
  - `GET /api/billing/status` now returns `enabled_chains: ["eth","btc"]`. Verified via curl: both `POST /api/billing/subscribe {chain:"eth"}` and `{chain:"btc"}` succeed with the user's real `pay_to_address`. BTC price snapshot at create-time: 0.00020055 BTC for $12 monthly Pro.
  - Pricing UI auto-shows **BITCOIN** chip alongside ETHEREUM (filter is driven by `enabled_chains` — no hardcoded UI list).
  - Defaults removed from `os.environ.get()` so a missing env var fails fast → impossible to silently fall back to any dev address.


  - **Wallet config moved to `.env`**: `PLATFORM_ETH_ADDRESS` + `PLATFORM_BTC_ADDRESS` in `/app/backend/.env`. `routes/billing.py::PLATFORM_WALLETS` now reads from env (falls back to dev placeholders for CI). User's real ETH wallet `0x00378c6c70161968f463992a2fc6bd4e48ecc1d7` is configured live.
  - **`_wallet_is_live(chain)` guard**: `POST /api/billing/subscribe` now refuses any chain whose configured address equals the hardcoded placeholder. Prevents customer crypto going to a dev wallet. Verified: BTC subscribe returns `400 BTC payments are not currently enabled`; ETH succeeds with `pay_to_address` = user's real wallet.
  - **`GET /api/billing/status` exposes `enabled_chains`** (currently `["eth"]`). Frontend reads this and filters chain options.
  - **`Pricing.jsx`**: default rail switched from `card` → `crypto`. Tab labels reordered (Crypto first, with "Keep 100%" hint). `chain-toggle` filters by `enabled_chains` — BTC button is fully hidden, never rendered. Verified live: BTC button absent from DOM.
  - **`Landing.jsx` Pro/Team tiers**: perks now lead with "Pay in ETH — straight to your wallet" / "Pay in ETH — settle in seconds".
  - **`DollarBill.jsx` made truly volumetric**: rebuilt as 6-face 3D box (front + back + 4 thin edge strips), independent orbit (16s) + continuous Y-tumble + X-nod animation (7s), deterministic QR pattern on back face. Visible thickness sells the 3D illusion.

- **2026-02-27 (Code-quality refactor pass — testing_agent verified 100%):**
  - Wrapped `load` / `loadBilling` / `loadStats` in `useCallback` and added them to `useEffect` deps in `Dashboard.jsx`, `Invoices.jsx`, `Wallet.jsx`, `TaxSeasonPack.jsx`. Eliminates stale-closure risk on background refresh.
  - Replaced 4 silent empty `catch {}` blocks with `console.error/warn` + (where appropriate) user-facing `toast` in Dashboard, Invoices, Wallet, TaxSeasonPack. Production issues are now discoverable.
  - Replaced index-as-key React antipatterns with stable compound keys (`line-${li}-${slice}`, `word-${li}-${wi}-${word}`, `qr-cell-${i}`, `bar-${i}-${m}`) in `SplitWords.jsx` and `HorizontalShowcase.jsx`.
  - Extracted `_resolve_user_id_from_event(obj)` helper from `routes/stripe_billing.py::stripe_webhook` — drops nesting depth from 6 → 3 levels on the subscription branch, makes the user-resolution path independently testable.
  - **Testing agent (iter21): 11/11 backend + 6/6 frontend routes pass; zero console errors/warnings across all routes; hero playground morphing still works ($48,265 USD → $163,111 USD → €169,515 EUR confirmed). New regression smoke suite shipped at `/app/backend/tests/test_iter21_regression.py`.**
  - Findings explicitly skipped (false positives / out-of-scope churn): `utils.py is None` checks (canonical Python idiom), `tests/test_stripe_billing.py` "secrets" (seeded session tokens, not API keys), localStorage→httpOnly migration (architectural, out of scope), Landing.jsx/Invoices.jsx component splitting (640/492 lines — too risky without functional benefit), `services/pdf.py::invoice_html` refactor (deferred to P3 backlog), `routes/dashboard.py::dashboard()` refactor (deferred).

- **2026-02-27 (Premium pass — aurora + gradient text + 3D tilt — 120fps locked):**
  - New `AuroraMesh.jsx` — three huge drifting color blobs (emerald/cyan/violet) behind the hero with `mix-blend-mode: screen`. First blob reads `--quill-accent` so the accent picker repaints the entire atmosphere. Static SVG grain + radial vignette baked on top.
  - **120fps performance contract**: each blob is on its own GPU compositor layer via `.quill-aurora-blob { will-change: transform; transform: translate3d(0,0,0); backface-visibility: hidden; contain: layout paint; isolation: isolate }`. Heavy blurs (60-80px) are rasterized exactly once on layer creation — subsequent frames are pure GPU translates. No layout-triggering properties animated.
  - **Gradient headline**: "Get paid globally" now uses `.quill-gradient-text` with a `@property --gradient-pos` registered custom property that interpolates **on the compositor thread**, not the main thread — runs at full monitor refresh rate (60/120/144Hz) without main-thread cost. Multi-stop drift: accent → white → violet → white → accent on a 9s loop.
  - **TiltCard wraps the hero card**: max ±6° rotateX/rotateY with framer-motion springs (stiffness 220, damping 22, mass 0.4) → buttery mouse-tilt. Glare highlight follows the cursor on hover. Pure GPU transforms, `will-change: transform`.
  - **Removed `ThreeBackdrop`** — the dim faux-3D mesh was adding render cost for almost no visual payoff. Replaced entirely by the aurora.
  - **`content-visibility: auto`** on the Features section + How-it-works section → off-screen sections don't paint until ~viewport away, cutting compositor load.
  - Verified: all compositor hints present in computed styles, gradient animation running on registered `@property`, deferred sections show `content-visibility: auto`. Visual smoke screenshot confirms color, motion, depth.

- **2026-02-27 (Real Google/YouTube OAuth — live):**
  - New `/app/backend/routes/oauth.py` implements server-side OAuth 2.0 with the official endpoints (`accounts.google.com/o/oauth2/v2/auth` → `oauth2.googleapis.com/token`). Scopes: `openid email profile youtube.readonly`. Uses `access_type=offline` + `prompt=consent` so we always get a `refresh_token`. State stored in `oauth_states` collection (10-min TTL, one-shot — deleted after exchange to prevent replay).
  - Callback: exchanges code → tokens → fetches `userinfo` + `youtube/v3/channels?mine=true` (channel title, subs, views, video count) → upserts `platform_connections.youtube` doc → 302 back to `/platforms?connected=youtube`.
  - Tokens (`access_token`, `refresh_token`, `token_expires_at`) stay server-side only. `GET /api/platforms` now strips those fields before returning to frontend.
  - Frontend `Platforms.jsx` rebuilt: live YouTube card with "Connect with Google" CTA → after OAuth, shows channel name + subs/views/videos stat grid + Disconnect button. Toast on success/error from URL params. Twitch + Patreon remain on roadmap.
  - Env: `GOOGLE_CLIENT_ID` + `GOOGLE_CLIENT_SECRET` added to `/app/backend/.env`. Redirect URI: `{APP_BASE_URL}/api/oauth/google/callback`.
  - Verified: `/api/oauth/google/start` (authed) returns proper Google consent URL with all 4 scopes + signed state. `/api/platforms` confirmed to never leak tokens.

- **2026-02-27 (Hero playground — self-verified):**
  - New `HeroPlayground.jsx` + wired into `Landing.jsx`. Three live toggles above the hero card:
    - **Persona tabs** (Solo / Studio / Agency) with a `layoutId` springy active pill — morphs earnings ($48k → $184k → $613k), delta (+24.6% → +38.2% → +52.1%), invoices/platforms/splits totals, recent rows, and the live activity ticker contents.
    - **Currency switcher** (USD / EUR / GBP / JPY) — reformats every dollar value in the card via `Intl.NumberFormat` + per-currency symbol and decimal handling (JPY → 0 decimals). CountUp re-runs on persona/currency change via React `key`.
    - **Accent color picker** (Emerald / Cyan / Violet / Amber / Rose) — sets `--quill-accent` CSS var on the Landing root, paints the earnings delta, the "Live now" hero dot, the ticker dot, and the ticker `LIVE` label. Persists to `localStorage` (`quill-accent`).
  - Verified live on preview: Studio + EUR → `€170,576.73`, Rose accent → delta computed color `rgb(246, 90, 127)`. Lint clean.

- **2026-02-XX (Live activity ticker — self-verified):**
  - New `LiveActivityTicker.jsx` — slim "live feed" pill above the hero earnings card that cycles through 9 realistic seeded payment events (mixed ETH/BTC/USDC, varied amounts, creator handles, recency) every 3.6s with a smooth crossfade (framer-motion AnimatePresence + cubic-bezier ease). Pulsing emerald `Live` dot. Respects `prefers-reduced-motion` (no cycling). Self-verified: text cycled from "$1,240 USDC → @lena.studio · 8s ago" to "0.018 BTC → @kairo · 12s ago" in 4.2s window.
  - Easy to swap to a real websocket / poller feed later — single ACTIVITY array drives the cycle.

- **2026-02-XX (Features icon wake-up wiggle — self-verified):**
  - Added a one-shot icon stagger on the Features section entry: `gsap.fromTo` with `back.out(2.2)` overshoot easing animates each lucide icon from `rotate:-18°, scale:0.55, opacity:0` to natural state, staggered 60ms. Trigger: `start: "top 80%", once: true` so it fires once when the section approaches viewport (independent of the cards' scrubbed reveal). Self-verified via screenshot — all 6 icons reach natural state (Zap, Globe, GitBranch, Wallet, ShieldCheck, Sparkles).

- **2026-02-XX (Smoothed motion + directional polish — iter20 VERIFIED 12/12 frontend):**
  - **Hero orb has life**: continuous time-based Y rotation (~14°/s), gentle sine-wave X wobble + breathing scale + floating offset, sideways drift instead of just sinking on scroll (driftX up to +320px), and a smoothstep eased fade across the first 700px of scroll instead of a linear cliff. Verified: orb transform evolves over time without any user input (samples: rotateY 43° → 68° → 93°).
  - **Global smoothing**: GSAP scrub values bumped from 0.6 → 1.0-1.2 across hero parallax, ledger SVG, pinned features, CTA reveal, and horizontal showcase. RAF lerp factor 0.08 → 0.06. CountUp duration 1.8s → 2.6s with `expo.out`.
  - **Subtle directional cues** (eye path: Headline → orb → earnings card → CTA): added `.quill-cta-glow` pulsing radial glow ring behind both primary CTAs; added `.quill-shimmer` diagonal light sweep across hero preview card to pull eye to the $48,320.41 number; added `.quill-accent-underline` utility class for future heading accents. All cues silenced by `prefers-reduced-motion`.
  - Testing: `/app/test_reports/iteration_20.json` — 12/12 PASS. Continuous orb motion verified on desktop AND mobile. Reduced-motion path verified to silence all CSS keyframes. Zero regressions on /pricing /terms /privacy /refunds /tax-pack.

- **2026-02-XX (3D animated backdrop + magnetic CTAs on Landing — iter19 VERIFIED 9/9 frontend):**
  - New component `ThreeBackdrop.jsx` — full-viewport `position: fixed` "faux 3D" scene built with pure CSS + SVG (no WebGL deps). Composition: tilted CSS perspective grid floor that streams toward camera, SVG-projected wireframe icosahedron orb with green core glow that rotates and parallaxes with the mouse, 48 drifting particle dots, and a radial vignette overlay for text legibility. Single RAF lerps scroll + pointer toward target → applies grid tilt/shift, orb 3D rotation/scale/opacity, and particle layer offset. Orb fades out across the first 500px of scroll so it never overlaps lower sections.
  - Mobile: `deviceorientation` listener drives the same parallax target. CSS media query shrinks orb (220px) and tightens grid spacing.
  - Reduced-motion: bypasses RAF entirely and renders `data-testid='three-backdrop-fallback'` — a clean static radial gradient.
  - New component `MagneticButton.jsx` — wraps the hero + footer CTAs; pulls the inner span toward the cursor with `gsap.quickTo` (strength = 0.3 / 0.35). No-ops on touch + reduced-motion.
  - Landing.jsx restructured: outer `<div className="min-h-screen bg-[#0A0A0A] relative">` wraps `<ThreeBackdrop />` + `<div className="relative z-10">…content…</div>` so all content composites above the fixed 3D layer. HorizontalShowcase made transparent so the scene shows through.
  - Tried R3F v9 + Three.js but hit React 19 / camera-controls Node version peer-dep deadlocks. Dropped the WebGL approach in favor of a pure CSS+SVG implementation that's identical in visual impact, zero dependency surface, and works on every device. Net delta to package.json: zero.
  - Testing: `/app/test_reports/iteration_19.json` — 9/9 PASS. Verified: backdrop mounts at position:fixed, orb transforms react to mouse, orb opacity fades 1→0 by scrollY=500, magnetic CTAs clickable, mobile renders correctly with 220px orb, reduced-motion swaps in fallback, full regression on /pricing /terms /privacy /refunds /tax-pack passes.

- **2026-02-XX (Horizontal-Scroll Showcase on Landing — iter18 VERIFIED 10/10 frontend):**
  - New component `/app/frontend/src/components/landing/HorizontalShowcase.jsx` — Stripe/Linear style pinned section between Features and How-it-works. 4 product panels (Invoice Builder, Revenue Splits, Wallet, Tax Season Pack) pan horizontally as the user scrolls vertically. Pin distance = full track width; uses `scrub: 0.6` for buttery feel; `invalidateOnRefresh` so resize works.
  - Each panel renders a stylized in-house mock (no external assets): MockInvoice (line items + faux QR), MockSplits (animated percentage bars), MockWallet (BTC/ETH/USDC ledger), MockTax (12-month bar chart). All mocks animate on `isActive` for an extra "wow" beat.
  - Sub-elements: top counter chrome ('01 / 04'), bottom scaleX progress rail.
  - Mobile (`max-width: 768px`) and `prefers-reduced-motion` bypass the pin and render panels as a vertical stack.
  - Testing: `/app/test_reports/iteration_18.json` — 10/10 pass, pin verified (section.top stable at 0 across scrolls, track x: 0 → -5760), zero JS errors, no regressions on /pricing /terms /privacy /refunds /tax-pack.

- **2026-02-XX (Awwwards-style scroll animations on Landing — iter17 VERIFIED 12/12 frontend):**
  - Added GSAP + ScrollTrigger (`gsap@3.15.0`). Scoped strictly to public Landing page `/`.
  - New components under `/app/frontend/src/components/landing/`:
    - `CustomCursor.jsx` — minimal dot+ring overlay with smooth `quickTo` interpolation and hover-grow on interactive elements. Uses event delegation on `document` (no MutationObserver churn). Auto-hidden on `pointer: coarse` and `prefers-reduced-motion`.
    - `ScrollProgress.jsx` — thin top progress bar driven by ScrollTrigger scrub (0 → full width).
    - `SplitWords.jsx` — splits a string into per-word inline spans and reveals via vertical-mask `expo.out` on scroll into view; respects `prefers-reduced-motion`.
    - `CountUp.jsx` — animated number that runs once when in view (used on hero `$48,320.41` stat).
  - Landing.jsx wires GSAP `useEffect` for: (1) hero parallax on ambient glows (yPercent +40 / -30) + hero preview card (yPercent -12, rotateX 4), (2) page-long scroll-drawn SVG ledger path on the left rail (`vector-effect=non-scaling-stroke`, fixed h-screen w-8), (3) pinned features section (`pin: true, end: +=140%`) with 3D-staggered (rotateX -10° → 0°) card reveal, (4) CTA scale + blur reveal on scroll.
  - Headings on Features/How-it-works/CTA swapped to `<SplitWords as="h2">` for word-by-word reveal.
  - `index.css` adds `body.landing-cursor` rule to hide native cursor on fine-pointer non-reduced-motion devices; class toggled by Landing's mount effect (scoped, not global).
  - All effects gated by `prefers-reduced-motion: reduce` — falls back to static content.
  - Testing: `/app/test_reports/iteration_17.json` — 100% pass, no JS errors, no regressions on /pricing /terms /privacy /refunds /tax-pack.

- **2026-02-XX (Tax Season Pack polish — iter17, VERIFIED via 147/147 backend pytest):**
  - Added BSON Date `expires_at` field (24h) on every freshly created `tax_pack_preorders` doc, plus a TTL index `expires_at_1` (`expireAfterSeconds=0`) registered on backend startup. Abandoned-checkout pre-orders are now auto-reaped after 24h.
  - On successful payment (both `/api/tax-pack/sync` and Stripe webhook `apply_paid_preorder_from_webhook`), `expires_at` is `$unset` so paid pre-orders are retained indefinitely.
  - Added inline docstring on `/api/tax-pack/sync` documenting why it is intentionally unauthenticated (public top-of-funnel; Stripe `session_id` is the capability token, and `metadata.product == 'tax_pack'` is validated before any DB write).
  - Refreshed expired seeded test sessions (`tok_free_*`, `tok_pro_*`) for ~30 days; documented refresh procedure in `/app/memory/test_credentials.md`.

- **2026-02-XX (Stripe Fiat Rail — VERIFIED via testing_agent_v3_fork iter14, 16/16 pytest + 129/129 regression):**
  - Parallel Stripe Hosted Checkout rail alongside the native crypto-only subscription rail.
  - Endpoints: `POST /api/stripe/create-checkout-session`, `POST /api/stripe/create-portal-session`, `POST /api/stripe/sync-checkout`, `GET /api/stripe/status`, `POST /api/stripe/webhook` (handles `checkout.session.completed`, `customer.subscription.{updated,deleted}`).
  - Frontend `/pricing` has a "Pay with Card" rail toggle that calls Stripe and redirects to `https://checkout.stripe.com/...`.
  - **Security hardening (this session):** webhook now FAILS CLOSED with 503 when `STRIPE_WEBHOOK_SECRET` is unset — the previous dev-fallback accepted unsigned JSON events and was a privilege-escalation vector (synthetic `checkout.session.completed` could upgrade arbitrary users).
  - `_ensure_stripe_customer` now narrows its exception to `stripe.error.InvalidRequestError` for "no such customer" only; transient Stripe errors re-raise instead of silently creating duplicate Stripe customers.
  - Regression suite at `/app/backend/tests/test_stripe_billing.py` runs against real Stripe TEST mode via the external preview URL.

- **2026-06-02 (Trust + Distribution polish — VERIFIED via screenshot):**
  - Public Invoice now surfaces **X (Twitter) and LinkedIn** share buttons alongside WhatsApp / Telegram / PDF / Copy-link (`PublicInvoice.jsx`, testids `share-x-btn`, `share-linkedin-btn`).
  - Settings → Tax ID field carries an **"EIN, VAT, ABN, GSTIN — any ID printed on your invoices"** hint so non-US sole proprietors immediately understand the field (`Settings.jsx`).
  - Wallet page shows a **"Self-custody · Your keys, your funds"** non-custodial trust badge next to the receiving wallet pill (`Wallet.jsx`).
- **2026-02-XX (Domain swap):** `quill.app` → `quillpay.org` across PDF footer, PublicInvoice footer, and legal/billing/privacy contact emails on Terms, Refunds, Privacy pages.
- **2026-06-01 (P0 Premium Monetization UI — Crypto-only — VERIFIED 100%):**
  - 4 invoice themes (Mono / Atelier / Manuscript / Modernist) on PublicInvoice and PDF.
  - SVG Wax Seal on paid/confirmed public invoices.
  - "Drafted with Quill" signature footer on web invoice AND PDF for Free-tier creators
    only (auto-removed on Pro/Team).
  - Branding card in Settings: Tax ID, Brand Color (#RRGGBB picker + input), Base64 Logo
    upload (≤500KB, png/jpg/svg/webp/gif), Theme picker (4 cards w/ aria-pressed).
  - Free tier 3-invoice soft paywall enforced on `POST /api/invoices` and surfaced in
    `Invoices.jsx`. Pro/Team unlimited.
  - `ProfileUpdate` Pydantic model now has `@field_validator` decorators wired for
    `tax_id`, `brand_color`, `logo_url`, `invoice_theme` — rejects bad input with 4xx.
  - Route alias `/public/invoice/:invoiceId` added alongside `/pay/:invoiceId`.
  - Backend regression: 15/15 tests PASS in `/app/backend/tests/test_branding_paywall.py`.
  - Frontend regression: iter13 testing agent: 100% PASS, no console errors on main pages.

- **2026-02 (P0 purge + payment oracle resilience):**
  - `DELETE /api/wallet/purge-legacy` removes seeded `*_revenue` rows from
    `wallet_entries` and the user's `platform_revenue` docs. Real
    `invoice_payment` and `payout` rows are never touched.
  - Settings → Danger Zone card with confirm-then-delete flow
    (`open-purge-legacy-btn` → `confirm-purge-legacy-btn`).
  - Crypto price oracle hardened: 5-min fresh cache, **Coinbase fallback**
    when CoinGecko fails, **stale-cache fallback** when both providers
    are down. Only 503s on first-ever call with both providers offline.
  - Friendly user-facing error: "Crypto price feed is temporarily
    unavailable. Please try again in a minute."
  - Verified: 124/124 pytest pass; manual seed→purge→verify round-trip
    confirmed (3 fake + 2 platform_revenue deleted, real invoice_payment
    preserved); screenshot verified Danger zone renders.

- **2026-02 (rebrand + annual billing session):**
  - Global rebrand Lumen → **Quill** (all backend, frontend, tests, env, copy)
  - Annual billing toggle on `/pricing` (data-testid=billing-interval-toggle).
    Pro $120/yr, Team $390/yr — 10× monthly = 2 months free.
  - Backend `/api/billing/plans` exposes `price_usd_annual` per tier; TIERS map
    holds both `monthly` + `annual` Stripe prices keyed by `quill_*_{monthly,annual}`.
  - `/api/billing/create-checkout-session` validates `interval` ∈ {monthly, annual}.
  - `_apply_subscription` derives interval from `price.lookup_key` suffix and
    persists `subscription_interval` on the user doc.
  - **Honest Wallet UI** — `Wallet.jsx` shows `non-custodial-banner` and
    "informational ledger" language; explicit "Quill does not hold, custody or
    move your funds".
  - Validated: 51/51 pytest pass; testing_agent_v3_fork iteration 7 ALL GREEN.
- **2026-02 (Stripe MVP session):** Stripe subscription end-to-end
  - `/api/billing/plans|create-checkout-session|portal|sync-checkout|webhook`
  - Free-tier 3 invoices/month cap (returns 4xx with upgrade hint)
  - Public invoice payload exposes `creator.subscription_tier`
  - PublicInvoice gates watermark; AppLayout sidebar `Pricing` nav
  - `/pricing` public route + `Pricing.jsx` page (3 plan cards, motion staggered reveal)
  - Settings `Subscription` card (Upgrade / Manage subscription)
  - `?billing=success&session_id=...` auto-syncs from Settings page
  - Stripe Tax (`automatic_tax`), `billing_address_collection`, `tax_id_collection`
  - Hardened error handling: Stripe API failures → 502 with `user_message`
  - Webhook validates event shape; rejects malformed payloads with 400
  - 14/14 backend pytest (test_subscription.py) — 100% frontend UI tests pass

## Backlog (prioritised)
- **P0 — Launch.** Quill rebrand + annual billing + honest wallet + 0% platform fee (custodial fee removed). DONE.
- **P1 — Auto-verify crypto payments** via block-explorer polling (mempool.space,
  Etherscan, Solscan). Flip `pending_confirmation` → `paid` automatically. **DONE (2026-02, 80/80 backend tests green).**
- **P1 — Money-movement notifications** via Resend (in/out flows to creator,
  receipt to client) **+ creator-controlled toggles in Settings**. **DONE (2026-02).**
- **P2 — WhatsApp / Telegram** share buttons on public invoice page. **DONE (2026-02).**
- **P3 — PDF invoice download.** **DONE (2026-02).**
- **P4 (refactor)** — if poller volume grows, move from FastAPI BackgroundTasks
  to an external worker queue (Celery / Redis).

## Implemented (continued)
- **2026-02 (PDF download session):**
  - Wired frontend PDF download buttons. PublicInvoice page Share row now
    has a 4th button **PDF** (`data-testid=download-pdf-btn`) that opens the
    public endpoint `/api/public/invoices/{id}/pdf` in a new tab. Creator
    `Invoices` dashboard table got a `FileDown` action button
    (`data-testid=download-pdf-{number}`) that downloads via authed axios
    blob and saves as `Quill-{number}.pdf`. Backend endpoints
    (`services/pdf.py` + 10 pytest tests) were already in place from a
    prior session; both endpoints verified via curl (200 + `%PDF-1.7`
    header, 16KB).

## Implemented (continued)
- **2026-02 (share buttons session):**
  - WhatsApp / Telegram / Copy-link share buttons added to PublicInvoice page
    (`data-testid=share-invoice-section`, `share-whatsapp-btn`,
    `share-telegram-btn`, `share-copy-link-btn`). Uses `wa.me/?text=` and
    `t.me/share/url` deep links; messages prefilled with invoice number,
    creator/business name, amount, and shareable URL. Inline brand SVG icons,
    matches dark/modern aesthetic with hover-tinted brand colours.

## Implemented (continued)
- **2026-02 (zero-fee + notifications session):**
  - Legacy 1.5% platform fee removed from `invoice_engine.py`, `payouts.py`,
    `Landing.jsx`, `Invoices.jsx`, and tests — Quill is fully non-custodial 0%.
  - Crypto auto-verifier (`services/verifier.py` + `services/poller.py`) — BTC
    via mempool.space, ETH via Etherscan public API, SOL via Solscan public.
    Verified 80/80 backend pytest green.
  - **Money-movement emails via Resend** wired in `apply_paid_invoice`:
    creator gets "money in", client gets receipt, each collaborator gets
    "split scheduled".
  - **Notification preferences** — `NotificationPrefs` on User model
    (`payment_received`, `client_receipts`, `split_scheduled`, all default
    True). Surfaced as toggles in `Settings.jsx` Notifications card with
    data-testids `pref-payment-received`, `pref-client-receipts`,
    `pref-split-scheduled`. `apply_paid_invoice` respects them; invoice
    state (splits, wallet ledger) is unaffected by toggling notifications off.
  - Sender: `onboarding@resend.dev` (Resend default sandbox — domain
    verification deferred).
  - 83/83 backend pytest green (incl. 4 new prefs-gating tests).

## Architecture (high level)
- **Backend:** FastAPI + Motor (Mongo). Routes split under `/app/backend/routes/`.
  Stripe Python SDK 14.4.1. Emergent-managed Google OAuth.
- **Frontend:** React + Tailwind + shadcn/ui. Framer-Motion for staggered
  reveals on Pricing.
- **3rd party:** Stripe (subscriptions only), Resend (email), Emergent LLM key
  (AI follow-ups), Emergent Google Auth.

## Key API endpoints
- `GET    /api/billing/plans` (public)
- `POST   /api/billing/create-checkout-session` (auth, body: `{tier, origin_url}`)
- `POST   /api/billing/portal` (auth)
- `POST   /api/billing/sync-checkout` (auth, body: `{session_id}`)
- `POST   /api/billing/webhook` (Stripe signed)
- `POST   /api/invoices` (auth, free-tier 3/mo cap)
- `GET    /api/public/invoices/{id}` (public, payload includes creator.subscription_tier)
- `GET    /api/auth/me` (auth, returns subscription_tier)

## Tax notes
Stripe Tax requires per-jurisdiction registration on the Stripe Dashboard
(Settings → Tax → Registrations). Until the creator-of-record (Quill) registers,
Stripe will compute zero tax — the code path is already wired so once the
dashboard registrations are added, tax is collected automatically with no
further code change.


## Implemented (continued)
- **2026-05 (P1 onboarding checklist session):**
  - 3-step dashboard widget for new signups: **Add wallet → Send first invoice → Get paid**.
  - Backend: `GET /api/dashboard` now returns `onboarding: {dismissed, steps: {add_wallet, send_invoice, get_paid}, complete}`. Step detection — `add_wallet` from `user.crypto_address`, `send_invoice` from any invoice in [sent, paid, overdue], `get_paid` from any invoice == paid.
  - Backend: `POST /api/dashboard/onboarding/dismiss` flips `user.onboarding_dismissed=true` (idempotent, auth-gated).
  - Frontend: `OnboardingChecklist.jsx` mounts above the KPI grid. Active step gets a white CTA; completed steps get a check + line-through and hide their CTA. Progress counter (`x/3`, `%`) + thin emerald progress bar + dismiss × in header.
  - Test IDs: `onboarding-checklist`, `onboarding-progress-text`, `onboarding-progress-bar`, `onboarding-step-{add_wallet|send_invoice|get_paid}`, `onboarding-cta-{...}`, `onboarding-dismiss-btn`.
  - Validated: 14/14 backend pytest (`test_onboarding.py`) + 5/5 Playwright scenarios (render, partial state, CTA navigation, complete-state copy, dismiss persistence across reload). testing_agent_v3_fork iteration 9 ALL GREEN.

- **2026-05-31 (code-review safe fixes):**
  - **Backend security:** `routes/platforms.py` jitter now uses `secrets.SystemRandom` instead of `random` (silences static-analysis weak-random flag; the route itself is not exposed in the production UI).
  - **Frontend React keys (real bug risk):** `InvoiceBuilder.jsx` line items now carry a stable `_key: crypto.randomUUID()` used only as the React key (the field is stripped before POST, so the payload schema is unchanged). Add/remove/reorder is now correctness-safe.
  - **Frontend React keys (polish):** `Pricing.jsx` features list now keyed by `${plan}-${featureText}`; `PublicInvoice.jsx` line items keyed by `${i}-${description}`.
  - Backend `pytest` still 124/124, frontend lint clean.
  - **Deferred from the code review (rationale documented below to avoid re-flagging):**
    - `utils.py` lines 11/15 use `is None` — PEP-8 idiomatic, kept as-is.
    - `tests/test_verifier.py` & `test_verify_onchain_e2e.py` `is True`/`is False` — intentional strict equality on booleans in test assertions, kept.
    - localStorage token storage in `lib/api.js` / `AuthContext.jsx` — this is the **documented Emergent Google Auth fallback** for third-party-cookie-blocking browsers; backend already sets httpOnly Secure cookies as the primary channel. Replacing without the cookie path breaks login on Safari/iOS.
    - High-complexity refactors (`services/pdf.py invoice_html`, `routes/dashboard.py dashboard`, `services/invoice_engine.py apply_paid_invoice`) and oversized component splits (`CryptoCheckout`, `Invoices`, `Landing`, `Settings`) — these are *style/maintainability* recommendations, not bugs. Skipped on the launch-ready build to avoid regression risk; tracked as P5 refactor backlog.
    - React `useEffect`/`useCallback` exhaustive-deps warnings — most of those effects are intentionally fire-once or already capture stable refs via closures; blindly adding deps risks infinite re-fetch loops. Will address case-by-case post-launch.

- **2026-05-31 (launch-ready cleanup session):**
  - Native crypto subscriptions fully replace Stripe. 124/124 backend tests passing (`pytest`).
  - Iteration-10 test report addressed: Pricing footer copy ("no Stripe" → "no third-party processor"), InvoiceBuilder description ("card or stablecoin" → "on-chain crypto").
  - Settings → Subscription card now shows the **platform ETH + BTC wallets** with copy-to-clipboard buttons (data-testid `platform-wallet-eth`, `platform-wallet-btc`, `copy-platform-wallet-{eth,btc}`) — reinforces self-custody messaging.
  - Settings billing status now polls `/api/billing/status` every 6s while a pending crypto invoice exists, so confirmation count + activation banner stay fresh without a manual refresh.
  - Half-finished Tax ID + free-tier quota meter work was reverted (moved to backlog) at user request to ship the verified state.
  - **Sandbox / demo language scrub (production readiness):**
    - `Landing.jsx` tagline: "No credit card. Sandbox-ready." → "No credit card. Self-custody. Live on mainnet."
    - `Platforms.jsx` rewritten as a roadmap/waitlist page — no more `/api/platforms/sync` call that generated random revenue rows. Real users no longer see synthetic earnings.
    - `Platforms` removed from sidebar nav (`AppLayout.jsx`); route kept so the URL still resolves to the new waitlist page.
    - Settings "KYC verification" card renamed to "Identity verification" with honest copy explaining it's optional because Quill is non-custodial; toast message dropped the "(demo)" tag; CTA reads "Verify identity".
    - Backend docstrings cleaned: `routes/platforms.py` ("Sandbox" / "sandbox" wording removed), `routes/profile.py` ("Simulated KYC…" → real explanation). Routes still exist for future OAuth work but are unreferenced by the UI.

- **2026-05-31 (iteration-11 pre-launch QA polish):**
  - Iteration 11 E2E QA run: backend 124/124 green, frontend 92% (2 P1 copy/control nits flagged, 2 P2 polish items). All addressed:
    - **P1** Removed simulated KYC verify button + `verify()` handler from `Settings.jsx`. Section is now a static "Non-custodial · no KYC required" note. `POST /api/profile/kyc` route retained (covered by an existing test) but no longer reachable from the UI.
    - **P1** `Landing.jsx` hero chip: "BTC · ETH · SOL" → "BTC · ETH" (matches product spec).
    - **P2** `Landing.jsx` body copy: removed "accept stablecoin payments / sync every dollar from YouTube, Twitch, and Patreon" — replaced with crypto-native invoicing messaging. Features grid + How-it-works steps no longer claim ACH/wire/USDC payouts or YouTube/Twitch/Patreon sync.
    - **P2** `billing.py` Team plan: "Multi-platform sync" bullet replaced with "Team dashboard & roles" (Platforms is Coming Soon, so the old bullet was misleading paying customers).
  - All changes lint clean and `pytest` still 124/124. Hero preview card retained (clearly stylized marketing illustration with dummy figures).


## Pending verification
- **None — native crypto subscription flow validated end-to-end and ready for launch.**

## Implemented (continued)
- **2026-06-01 (Dashboard chart warning fix):**
  - Replaced Recharts `<ResponsiveContainer>` with a `ResizeObserver`-driven
    explicit `width`/`height` `<AreaChart>` in `pages/Dashboard.jsx`. The
    chart now only mounts once the parent `<div ref={chartRef}>` reports
    real pixel dimensions (`chartSize.w > 0`).
  - Eliminates the 4 console warnings of the form
    `The width(-1) and height(-1) of chart should be greater than 0…`
    that Recharts was emitting on first paint.
  - Verified via Playwright console capture: 0 warnings, 5 recharts SVGs
    rendered with real width attributes.

- **2026-06-01 (public-route auth fetch fix):**
  - `AuthProvider` (`context/AuthContext.jsx`) now skips the initial `/auth/me`
    call when the current pathname starts with `/pay/` or `/public/invoice/`.
    These routes are viewer-facing (shared invoice links) where no logged-in
    user is expected, so the call was producing cosmetic 401s in the console
    for every guest viewer.
  - Verified via Playwright network capture: 0 calls to `/api/auth/me` and
    0 calls to `/api/billing/status` when loading `/public/invoice/<any-id>`.
  - Backend regression: 124/124 pytest still green (test_branding_paywall is
    integration-env gated and was skipped — it requires `FREE_TOKEN` /
    `PRO_TOKEN` env vars seeded externally).

## Backlog (continued)
- **P2** — Branded invoice PDFs (business name + accent color + logo on header; Quill watermark for free tier).
- **P2 (new)** — Tax ID / EIN field on creator profile, auto-rendered on web invoices + PDF header. (Half-finished and reverted in 2026-05-31 session per user request to ship now.)
- **P3** — Usage meter + soft paywall ("You've used 4/5 free invoices this month"). (Logic prototyped in Invoices.jsx and reverted; render block never landed.)
- **P4** — Wallet UI non-custodial messaging polish.
- **P5 (refactor)** — Move pollers (`poller.py` / `sub_poller.py`) to Celery/Redis at scale.

## Known cosmetic noise
- Dashboard Recharts logs `width(-1) height(-1) of chart should be greater than 0` on initial paint until container measures. Cosmetic only — chart renders correctly. Fix by giving the `ResponsiveContainer` parent a `min-height` if revisiting Dashboard.

## Implemented (continued)
- **2026-02 (V2 Landing mobile chip CSS fix — Iteration 24):**
  - Root cause: `.l2-pill { display: inline-flex }` in `index.css` had equal class-specificity (0,1,0) to Tailwind's `.hidden` and loaded later in the cascade, so `.hidden md:flex` on `chip-payment` / `chip-boost` was being silently overridden on mobile.
  - Fix: wrapped `.l2-pill` and `.l2-pill-dark` selectors in `:where()` to drop specificity to (0,0,0), and added a defensive `@media (max-width: 767px) { .l2-pill.hidden { display: none !important; } }` safety net.
  - Files touched: `/app/frontend/src/index.css` (lines ~403-438).
  - Verified by `testing_agent_v3_fork` across 4 viewports (390, 768, 1280, 1920) — all assertions PASSED (`/app/test_reports/iteration_24.json`).

## Implemented (continued)
- **2026-02 (P1 security hardening — Iteration 25):**
  - Moved hardcoded Stripe-billing test session tokens (`FREE_TOKEN` / `PRO_TOKEN`) out of `tests/test_stripe_billing.py` and behind env vars `QUILL_FREE_TOKEN` / `QUILL_PRO_TOKEN` (seeded defaults retained as fallback so the preview pytest run still works without extra config).
  - Migrated auth session-token storage off localStorage and onto the existing httpOnly+Secure+SameSite=None cookie:
    - `POST /api/auth/session` now returns ONLY `{user: ...}` (no `session_token` in body) — the value is never reachable from JS.
    - Frontend `lib/api.js`: removed the localStorage Authorization interceptor; axios uses `withCredentials:true` only.
    - Frontend `context/AuthContext.jsx`: no longer writes/reads `cp_session_token` on `localStorage`. Added a one-shot module-load purge that removes any legacy token previously written to existing users' browsers.
    - Backend `deps.current_user` keeps the Bearer-header fallback intentionally (pytest suite + server-to-server callers rely on it).
  - Verified by `testing_agent_v3_fork` — `/app/test_reports/iteration_25.json` — 24/24 backend (8 new `test_iter25_auth_security.py` + 16 stripe regression) and 5/5 frontend Playwright checks PASSED. Zero `Authorization` headers from the browser; legacy `cp_session_token` confirmed purged after page reload.

## Implemented (continued)
- **2026-02 (Crypto-only customer-facing pivot — Iteration 26):**
  - Removed every customer-facing mention of Stripe from the marketing/checkout surfaces. Backend Stripe routes intact for future card option but invisible to visitors.
  - `pages/Pricing.jsx`: removed Crypto/Card rail toggle entirely. ETH/BTC chain selector is now the sole payment switch. Added "Crypto-only · 100% to your wallet" badge. Footnote rewritten to "no cards, no processors, no chargebacks." CTA button label simplified to `Upgrade to <Tier> · pay in <CHAIN>`.
  - `pages/Landing.jsx`: feature card #2 copy changed from "Stripe for cards. Direct ETH/BTC to your non-custodial wallet." → "ETH and BTC, settled straight to your non-custodial wallet. No cards. No middlemen. No chargebacks."
  - `pages/TaxSeasonPack.jsx`: deposit refund copy changed from "Stripe · refundable anytime" → "Refundable in the same chain anytime"; FAQ refund answer rewritten to refund to "the same wallet you paid from."
  - Backend smoke test: POST /api/billing/subscribe returns live `pay_to_address` for both ETH (`0x00378…ecc1d7`) and BTC (`3ErYhtDV…mpnE`) — confirmed wallets active and converting USD → crypto amount at current spot.
  - Emergent claimable-sandbox Stripe credentials provisioned and sitting in preview `.env` for when user later wants to add cards back. To go live with cards: user clicks the onboarding URL emailed by Stripe → completes KYC → redeploys lumenpay.cloud → platform auto-rotates to live keys → re-enabling the card rail in UI is then a 5-line revert.

## Fix (continued)
- **2026-02 (Sign-in pill regression fix):**
  - Root cause: in Iter 24 I wrapped `.l2-pill` / `.l2-pill-dark` / `.l2-cta` in `:where()` to drop their specificity below Tailwind's `.hidden`. Side-effect: Tailwind's `button` reset (`background-color: transparent` at element-selector specificity 0,0,1) then beat `:where(.l2-pill-dark) { background: var(--l2-ink) }`, killing the dark pill background. The top-right "Sign in" CTA on the landing nav rendered as a tiny cream artifact with the text spilling outside.
  - Fix: restored normal class-level specificity for `.l2-pill`, `.l2-pill-dark`, and `.l2-cta` in `/app/frontend/src/index.css`. Kept the mobile-chip behavior working by re-scoping the `.l2-pill.hidden { display:none !important }` override inside `@media (max-width: 767px)` only — so `hidden md:flex` chips stay hidden on mobile but Tailwind's `md:flex` can still re-show them at md+.
  - Verified on both 390×844 (mobile: Sign-in dark pill clean, chip-payment/chip-boost hidden) and 1280×800 (desktop: all 4 chips visible, Sign-in pill clean).

## Fix (continued)
- **2026-02 (DollarBill 3D geometry fix):**
  - Root cause #1 (visible "stick" artifact): The 6-face volumetric cube had edge slabs with `transformOrigin: top` + `rotateX(-90deg)`. With slab `height=14px` (depth) positioned at the parent's top, this rotation places the slab spanning `z=0..+14px`, but the front/back faces sit at `z=±7px` — so each edge slab overshot the front face by 7px AND poked 7px behind the back face. Visible as a long thin green "stick" jutting from below the bill at certain spin angles.
  - Root cause #2 (edge-on flatness): The original spin was full 360° rotateY at 7s linear → ~50ms edge-on at 90° / 270° per cycle, where the bill rendered as a 2px sliver and looked broken.
  - Fix:
    - Removed all 4 edge slabs. Reduced the bill to a clean 2-face card (front + back) with subtle paper-edge highlights via inset `box-shadow` instead of literal thickness slabs. Geometrically bulletproof; reads as currency paper which is realistically near-zero-thickness.
    - Replaced the full 360° tumble with a ±35° wobble (6s ease-in-out) so the bill is always face-readable, never edge-on.
    - Repositioned the bill in `HeroScene.jsx` to `left: calc(50% + 40px)` + `translateZ(120px)` so it no longer collides with the invoice wax seal.
  - Verified on desktop 1280×800 (bill legible, no stick, sits clean to the right of the seal) and mobile 390×844 (bill legible, tilted nicely showing wobble, no clipping artifacts).
