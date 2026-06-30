import React from "react";

/**
 * Page-level header used across the signed-in app.
 *
 * Hybrid pastel accent treatment:
 *   - overline tinted with --quill-warm (peach)
 *   - title uses a subtle warm-cream tint via gradient text
 *   - bottom border carries a tiny mint-to-peach seam at the left edge
 */
const PageHeader = ({ overline, title, description, actions, testId }) => (
  <div
    className="px-8 py-8 flex items-end justify-between gap-6 flex-wrap relative"
    data-testid={testId}
    style={{ borderBottom: "1px solid #1f1d1a" }}
  >
    {/* warm seam — peach to mint to transparent */}
    <div
      aria-hidden
      className="absolute bottom-0 left-0 h-px pointer-events-none"
      style={{
        width: "min(420px, 60%)",
        background:
          "linear-gradient(90deg, hsl(var(--quill-warm) / 0.7) 0%, hsl(var(--quill-accent) / 0.45) 50%, transparent 100%)",
      }}
    />
    <div>
      {overline && (
        <div
          className="text-[10px] uppercase tracking-[0.22em] mb-2"
          style={{ color: "hsl(var(--quill-warm))" }}
        >
          {overline}
        </div>
      )}
      <h1
        className="font-display text-3xl md:text-4xl tracking-tighter"
        style={{
          background:
            "linear-gradient(180deg, #FFFFFF 0%, hsl(var(--quill-info)) 100%)",
          WebkitBackgroundClip: "text",
          WebkitTextFillColor: "transparent",
          backgroundClip: "text",
        }}
      >
        {title}
      </h1>
      {description && (
        <p className="text-zinc-400 text-sm mt-2 max-w-xl">{description}</p>
      )}
    </div>
    {actions && <div className="flex items-center gap-2">{actions}</div>}
  </div>
);

export default PageHeader;
