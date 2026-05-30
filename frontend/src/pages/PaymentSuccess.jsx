import React, { useEffect, useRef, useState } from "react";
import { useParams, useSearchParams, Link } from "react-router-dom";
import { api } from "@/lib/api";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";

const PaymentSuccess = () => {
  const { invoiceId } = useParams();
  const [search] = useSearchParams();
  const sessionId = search.get("session_id");
  const [status, setStatus] = useState("polling");
  const attempts = useRef(0);

  useEffect(() => {
    if (!sessionId) {
      setStatus("error");
      return;
    }
    let cancel = false;
    const poll = async () => {
      if (cancel) return;
      attempts.current += 1;
      try {
        const r = await api.get(`/payments/status/${sessionId}`);
        if (r.data.payment_status === "paid") { setStatus("paid"); return; }
        if (r.data.status === "expired") { setStatus("expired"); return; }
      } catch {}
      if (attempts.current >= 10) { setStatus("timeout"); return; }
      setTimeout(poll, 2000);
    };
    poll();
    return () => { cancel = true; };
  }, [sessionId]);

  const view = {
    polling: { icon: Loader2, color: "text-zinc-400", spin: true, t: "Confirming payment…", d: "Don't close this tab." },
    paid: { icon: CheckCircle2, color: "text-emerald-400", t: "Payment received", d: "Thanks! The creator has been notified." },
    expired: { icon: XCircle, color: "text-rose-400", t: "Session expired", d: "Please try again." },
    timeout: { icon: Loader2, color: "text-amber-400", t: "Still processing", d: "Your payment may take a moment to settle." },
    error: { icon: XCircle, color: "text-rose-400", t: "Something went wrong", d: "Missing session id." },
  }[status];

  const Icon = view.icon;

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white flex items-center justify-center" data-testid="payment-success-page">
      <div className="text-center max-w-md px-6">
        <Icon size={48} strokeWidth={1.25} className={`${view.color} mx-auto ${view.spin ? "animate-spin" : ""}`} />
        <div className="font-display text-3xl tracking-tighter mt-6" data-testid="payment-status-title">{view.t}</div>
        <div className="text-zinc-400 text-sm mt-3">{view.d}</div>
        <Link
          to={`/pay/${invoiceId}`}
          data-testid="back-to-invoice-link"
          className="mt-8 inline-block text-xs uppercase tracking-[0.22em] text-zinc-400 hover:text-white"
        >
          Back to invoice
        </Link>
      </div>
    </div>
  );
};

export default PaymentSuccess;
