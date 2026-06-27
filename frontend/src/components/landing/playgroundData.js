/**
 * Hero Playground data — currency, persona, accent definitions used by
 * the interactive toggles on the Landing page.
 */

export const CURRENCIES = [
  { code: "USD", symbol: "$", rate: 1.0,    locale: "en-US" },
  { code: "EUR", symbol: "€", rate: 0.926,  locale: "de-DE" },
  { code: "GBP", symbol: "£", rate: 0.789,  locale: "en-GB" },
  { code: "JPY", symbol: "¥", rate: 152.4,  locale: "ja-JP" },
];

export const PERSONAS = [
  {
    id: "solo",
    label: "Solo Creator",
    earnings: 48320.41,
    delta: "+24.6%",
    invoices: { count: 12, total: 12400 },
    platforms: { count: 4, total: 31920 },
    splits: { count: 0, total: 0 },
    recent: [
      { title: "YouTube AdSense",  sub: "Settled",   amt: 9432.10,  sign: "+" },
      { title: "Acme Co. — USDC",  sub: "Paid",      amt: 2500.0,   sign: "+" },
      { title: "USDC payout",      sub: "Processing", amt: 5000.0,  sign: "−" },
    ],
    ticker: [
      { amt: "0.042 ETH",   to: "@nikolai.eth",   ago: "2s",  chain: "ETH"  },
      { amt: "$1,240 USDC", to: "@lena.studio",   ago: "8s",  chain: "USDC" },
      { amt: "0.018 BTC",   to: "@kairo",         ago: "12s", chain: "BTC"  },
      { amt: "$420 USDC",   to: "@theo.makes",    ago: "21s", chain: "USDC" },
      { amt: "0.31 ETH",    to: "@valentina.eth", ago: "34s", chain: "ETH"  },
    ],
  },
  {
    id: "studio",
    label: "Studio",
    earnings: 184_290.18,
    delta: "+38.2%",
    invoices: { count: 47, total: 84320 },
    platforms: { count: 7, total: 78400 },
    splits: { count: 32, total: 21570 },
    recent: [
      { title: "Brand deal — Nike",  sub: "Settled",    amt: 42000.0, sign: "+" },
      { title: "Patreon payout",      sub: "Paid",       amt: 18420.0, sign: "+" },
      { title: "Splits → Editors",    sub: "Processing", amt: 12380.0, sign: "−" },
    ],
    ticker: [
      { amt: "$42,000 USDC", to: "@nike.brand",     ago: "4s",  chain: "USDC" },
      { amt: "1.84 ETH",     to: "@aurora.films",   ago: "11s", chain: "ETH"  },
      { amt: "0.12 BTC",     to: "@studio.ovni",    ago: "18s", chain: "BTC"  },
      { amt: "$8,420 USDC",  to: "@lena.editor",    ago: "27s", chain: "USDC" },
      { amt: "0.74 ETH",     to: "@kai.producer",   ago: "42s", chain: "ETH"  },
    ],
  },
  {
    id: "agency",
    label: "Agency",
    earnings: 612_840.92,
    delta: "+52.1%",
    invoices: { count: 184, total: 312400 },
    platforms: { count: 12, total: 218600 },
    splits: { count: 96, total: 81840 },
    recent: [
      { title: "Multi-client retainer", sub: "Settled",    amt: 184200.0, sign: "+" },
      { title: "YouTube + TikTok ads",   sub: "Paid",       amt: 92800.0,  sign: "+" },
      { title: "Splits → 8 collabs",     sub: "Processing", amt: 54200.0,  sign: "−" },
    ],
    ticker: [
      { amt: "$184,200 USDC", to: "@hbo.agency",      ago: "3s",  chain: "USDC" },
      { amt: "12.4 ETH",      to: "@apple.brand",     ago: "9s",  chain: "ETH"  },
      { amt: "1.82 BTC",      to: "@sony.music",      ago: "15s", chain: "BTC"  },
      { amt: "$48,200 USDC",  to: "@team.partners",   ago: "22s", chain: "USDC" },
      { amt: "5.6 ETH",       to: "@network.creators", ago: "38s", chain: "ETH"  },
    ],
  },
];

// Accent palette — HSL so we can stitch into CSS variables
export const ACCENTS = [
  { id: "emerald", label: "Emerald", hsl: "152 76% 64%" },
  { id: "cyan",    label: "Cyan",    hsl: "190 90% 60%" },
  { id: "violet",  label: "Violet",  hsl: "262 83% 70%" },
  { id: "amber",   label: "Amber",   hsl: "38 95% 60%"  },
  { id: "rose",    label: "Rose",    hsl: "346 90% 66%" },
];

// Format a USD-denominated value into the user's chosen currency.
export function formatMoney(usd, currency) {
  const value = usd * currency.rate;
  const decimals = currency.code === "JPY" ? 0 : 2;
  // Use Intl for thousands separators; strip currency code to apply our own symbol
  const intl = new Intl.NumberFormat(currency.locale, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
  return `${currency.symbol}${intl}`;
}
