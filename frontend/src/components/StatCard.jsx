import React from "react";

const StatCard = ({ label, value, sub, accent, testId }) => (
  <div className="p-6 border-r border-b border-[#262626]" data-testid={testId}>
    <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">{label}</div>
    <div
      className={`mt-3 font-mono text-2xl md:text-3xl tracking-tight ${
        accent === "success" ? "text-emerald-400" : accent === "warning" ? "text-amber-400" : "text-white"
      }`}
    >
      {value}
    </div>
    {sub && <div className="text-xs text-zinc-500 mt-2">{sub}</div>}
  </div>
);

export default StatCard;
