import React from "react";

const PageHeader = ({ overline, title, description, actions, testId }) => (
  <div className="border-b border-[#262626] px-8 py-8 flex items-end justify-between gap-6 flex-wrap" data-testid={testId}>
    <div>
      {overline && (
        <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-2">{overline}</div>
      )}
      <h1 className="font-display text-3xl md:text-4xl tracking-tighter">{title}</h1>
      {description && <p className="text-zinc-400 text-sm mt-2 max-w-xl">{description}</p>}
    </div>
    {actions && <div className="flex items-center gap-2">{actions}</div>}
  </div>
);

export default PageHeader;
