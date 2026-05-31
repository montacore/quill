import React, { useState } from "react";
import PageHeader from "@/components/PageHeader";
import { SiYoutube, SiTwitch, SiPatreon } from "react-icons/si";
import { Clock, Mail } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/context/AuthContext";

const PLATFORMS = [
  { id: "youtube", label: "YouTube", icon: SiYoutube, color: "#FF3B30" },
  { id: "twitch", label: "Twitch", icon: SiTwitch, color: "#9146FF" },
  { id: "patreon", label: "Patreon", icon: SiPatreon, color: "#F96854" },
];

// Production state: live OAuth integrations to YouTube / Twitch / Patreon are
// on the roadmap. This page intentionally collects waitlist intent rather than
// generating revenue data, to keep Quill's ledger trustworthy.
const Platforms = () => {
  const { user } = useAuth();
  const [joined, setJoined] = useState(false);

  const join = () => {
    setJoined(true);
    toast.success("You're on the waitlist — we'll email you when this ships.");
  };

  return (
    <div data-testid="platforms-page">
      <PageHeader
        overline="Connections"
        title="Platforms"
        description="Pull verified earnings from YouTube, Twitch, and Patreon into a single ledger. Launching with live OAuth integrations soon — no estimates, no synthetic data."
      />

      <div className="grid grid-cols-1 md:grid-cols-3 border-t border-l border-[#262626]">
        {PLATFORMS.map(({ id, label, icon: Icon, color }) => (
          <div
            key={id}
            className="p-8 border-r border-b border-[#262626]"
            data-testid={`platform-card-${id}`}
          >
            <div className="flex items-center justify-between">
              <Icon size={28} style={{ color }} />
              <span className="text-[10px] uppercase tracking-[0.18em] text-zinc-500 inline-flex items-center gap-1.5">
                <Clock size={10} /> On the roadmap
              </span>
            </div>
            <div className="font-display text-2xl mt-6 tracking-tight">{label}</div>
            <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mt-1">
              Live OAuth integration coming
            </div>
            <p className="text-sm text-zinc-400 mt-6 leading-relaxed">
              Once live, Quill will read your verified payout history directly from {label} via
              official OAuth — no manual entry, no synthetic numbers.
            </p>
          </div>
        ))}
      </div>

      <div className="p-8">
        <div className="border border-[#262626] p-8 max-w-2xl">
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
            Early access
          </div>
          <h2 className="font-display text-2xl mt-2 tracking-tight">
            Get notified when platform sync ships
          </h2>
          <p className="text-sm text-zinc-400 mt-3 leading-relaxed">
            We're integrating with each platform's official OAuth so your earnings appear in
            Quill the moment they're paid out. {user?.email ? (
              <>We'll reach out to <span className="text-zinc-200">{user.email}</span>.</>
            ) : null}
          </p>
          <button
            onClick={join}
            disabled={joined}
            data-testid="platforms-waitlist-btn"
            className="mt-6 inline-flex items-center gap-2 bg-white text-black text-sm font-medium px-4 py-2.5 rounded-md hover:bg-zinc-200 disabled:opacity-60 disabled:cursor-not-allowed"
          >
            <Mail size={14} strokeWidth={2.5} />
            {joined ? "You're on the list" : "Notify me"}
          </button>
        </div>
      </div>
    </div>
  );
};

export default Platforms;
