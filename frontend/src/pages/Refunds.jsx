import React from "react";
import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";

const Section = ({ n, title, children }) => (
  <section className="mb-10" data-testid={`refunds-section-${n}`}>
    <h2 className="text-sm uppercase tracking-[0.2em] text-zinc-500 mb-3">
      {String(n).padStart(2, "0")} — {title}
    </h2>
    <div className="text-zinc-300 text-sm leading-relaxed space-y-3">{children}</div>
  </section>
);

const Refunds = () => {
  return (
    <div className="min-h-screen bg-[#0A0A0A] text-zinc-100" data-testid="refunds-page">
      <div className="max-w-3xl mx-auto px-6 py-16">
        <Link
          to="/"
          data-testid="refunds-back-link"
          className="inline-flex items-center gap-2 text-xs uppercase tracking-[0.2em] text-zinc-500 hover:text-white transition-colors mb-12"
        >
          <ArrowLeft className="w-3 h-3" /> Back
        </Link>

        <header className="mb-14">
          <div className="text-xs uppercase tracking-[0.3em] text-zinc-500 mb-3">Legal</div>
          <h1 className="text-4xl sm:text-5xl font-medium tracking-tight">Refund Policy</h1>
          <div className="mt-4 text-xs text-zinc-500 font-mono">Last updated: February 14, 2026</div>
        </header>

        <Section n={1} title="Scope">
          <p>
            This Refund Policy applies only to Quill SaaS subscriptions (Pro and Team) billed by
            Quill through our third-party payments provider. It does <span className="text-white">not</span>{" "}
            apply to crypto payments sent between creators and their clients — those are on-chain,
            irreversible, and outside Quill&apos;s control. Quill is non-custodial and never holds
            client funds.
          </p>
        </Section>

        <Section n={2} title="14-day money-back guarantee">
          <p>
            If you upgrade to Pro or Team and decide it isn&apos;t for you, email{" "}
            <a
              href="mailto:billing@quillpay.org"
              data-testid="refunds-contact-email"
              className="text-white underline underline-offset-4 decoration-zinc-700 hover:decoration-white"
            >
              billing@quillpay.org
            </a>{" "}
            within <span className="text-white">14 days</span> of your initial purchase and we
            will refund the full subscription fee, no questions asked. The refund applies once
            per customer.
          </p>
        </Section>

        <Section n={3} title="Renewals">
          <p>
            Subscriptions auto-renew at the start of each new billing period. Renewal charges are
            non-refundable. To avoid a renewal, cancel your subscription in Settings → Subscription
            before the renewal date. Cancellation takes effect at the end of the current billing
            period — you keep access until then.
          </p>
        </Section>

        <Section n={4} title="Annual plans">
          <p>
            Annual plans are eligible for a full refund under the 14-day guarantee. After 14 days,
            annual fees are non-refundable; however, you can downgrade or cancel at any time and
            you will retain access through the paid-for period.
          </p>
        </Section>

        <Section n={5} title="Taxes & fees">
          <p>
            Where a refund is issued, applicable sales tax / VAT / GST will be refunded together
            with the subscription fee in accordance with the rules of your jurisdiction and our
            payments provider. Payment processor or currency-conversion fees charged by your bank
            are outside our control and may not be recoverable.
          </p>
        </Section>

        <Section n={6} title="Exceptions">
          <p>We do not issue refunds for:</p>
          <ul className="list-disc pl-5 space-y-1">
            <li>Accounts terminated for violation of our <Link to="/terms" className="text-white underline underline-offset-4 decoration-zinc-700 hover:decoration-white">Terms of Service</Link>.</li>
            <li>Loss of crypto funds, mistyped wallet addresses, failed on-chain transactions, or any other event involving funds outside Quill&apos;s systems.</li>
            <li>Downtime or outages of third-party services (block explorers, email delivery, authentication, billing provider).</li>
            <li>Renewals beyond the 14-day window described above.</li>
          </ul>
        </Section>

        <Section n={7} title="Chargebacks">
          <p>
            Please contact us before filing a chargeback — we resolve nearly every billing issue
            within 1–2 business days. Filing a chargeback without first contacting us may result
            in your account being suspended pending resolution.
          </p>
        </Section>

        <Section n={8} title="How to request a refund">
          <p>
            Email{" "}
            <a
              href="mailto:billing@quillpay.org"
              className="text-white underline underline-offset-4 decoration-zinc-700 hover:decoration-white"
            >
              billing@quillpay.org
            </a>{" "}
            from the email associated with your Quill account with the subject line{" "}
            <span className="font-mono text-white">&quot;Refund request — &lt;your email&gt;&quot;</span>.
            Approved refunds are issued to the original payment method within 5–10 business days,
            depending on your bank or card issuer.
          </p>
        </Section>

        <Section n={9} title="Statutory rights">
          <p>
            Nothing in this policy limits any non-waivable rights you may have under the consumer
            protection laws of your jurisdiction (including, where applicable, EU/UK withdrawal
            rights).
          </p>
        </Section>

        <Section n={10} title="Changes">
          <p>
            We may update this Policy. The version in effect at the time of your purchase governs
            that purchase. The &quot;Last updated&quot; date above shows the latest revision.
          </p>
        </Section>

        <div className="mt-16 pt-8 border-t border-zinc-900 flex items-center justify-between text-xs text-zinc-500">
          <div className="flex items-center gap-5">
            <Link to="/terms" data-testid="refunds-to-terms-link" className="hover:text-white transition-colors">Terms</Link>
            <Link to="/privacy" data-testid="refunds-to-privacy-link" className="hover:text-white transition-colors">Privacy</Link>
          </div>
          <div className="font-mono">© 2026 Quill</div>
        </div>
      </div>
    </div>
  );
};

export default Refunds;
