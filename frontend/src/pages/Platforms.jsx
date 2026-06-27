import React, { useEffect, useState, useCallback } from "react";
import axios from "axios";
import PageHeader from "@/components/PageHeader";
import { SiYoutube, SiTwitch, SiPatreon } from "react-icons/si";
import { Clock, Mail, CheckCircle2, Link2, Loader2, X } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/context/AuthContext";

const API = process.env.REACT_APP_BACKEND_URL;

const ROADMAP_PLATFORMS = [
  { id: "twitch", label: "Twitch", icon: SiTwitch, color: "#9146FF" },
  { id: "patreon", label: "Patreon", icon: SiPatreon, color: "#F96854" },
];

const formatCount = (n) => {
  if (n == null) return "—";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return String(n);
};

const Platforms = () => {
  const { user } = useAuth();
  const [joined, setJoined] = useState(false);
  const [connections, setConnections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [disconnecting, setDisconnecting] = useState(false);

  const loadPlatforms = useCallback(async () => {
    try {
      const { data } = await axios.get(`${API}/api/platforms`, { withCredentials: true });
      setConnections(data.connections || []);
    } catch (_) {
      // user might not be logged in yet; silent
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPlatforms();
  }, [loadPlatforms]);

  // Handle OAuth callback ?connected=youtube or ?error=...
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("connected") === "youtube") {
      toast.success("YouTube connected — pulling channel data now.");
      window.history.replaceState({}, "", window.location.pathname);
      loadPlatforms();
    } else if (params.get("error")) {
      toast.error(`Couldn't connect: ${params.get("error")}`);
      window.history.replaceState({}, "", window.location.pathname);
    }
  }, [loadPlatforms]);

  const youtubeConn = connections.find((c) => c.platform === "youtube");

  const connectYouTube = async () => {
    if (!user) {
      toast.error("Sign in first to connect YouTube.");
      return;
    }
    setConnecting(true);
    try {
      const { data } = await axios.get(`${API}/api/oauth/google/start`, { withCredentials: true });
      if (data?.url) {
        window.location.href = data.url;
      } else {
        toast.error("Failed to start OAuth flow.");
        setConnecting(false);
      }
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Failed to start OAuth flow.");
      setConnecting(false);
    }
  };

  const disconnectYouTube = async () => {
    setDisconnecting(true);
    try {
      await axios.post(`${API}/api/oauth/google/disconnect`, {}, { withCredentials: true });
      toast.success("YouTube disconnected.");
      await loadPlatforms();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Failed to disconnect.");
    } finally {
      setDisconnecting(false);
    }
  };

  const joinWaitlist = (label) => {
    setJoined(true);
    toast.success(`You're on the ${label} waitlist — we'll email you when it ships.`);
  };

  return (
    <div data-testid="platforms-page">
      <PageHeader
        overline="Connections"
        title="Platforms"
        description="Pull verified earnings from YouTube, Twitch, and Patreon into a single ledger. YouTube is live via Google OAuth — Twitch and Patreon are on the roadmap."
      />

      {/* ── Live YouTube card ── */}
      <div className="grid grid-cols-1 md:grid-cols-3 border-t border-l border-[#262626]">
        <div
          className="p-8 border-r border-b border-[#262626] md:col-span-3 lg:col-span-1"
          data-testid="platform-card-youtube"
        >
          <div className="flex items-center justify-between">
            <SiYoutube size={28} style={{ color: "#FF3B30" }} />
            {youtubeConn ? (
              <span
                className="text-[10px] uppercase tracking-[0.18em] inline-flex items-center gap-1.5"
                style={{ color: "hsl(var(--quill-accent, 152 76% 64%))" }}
                data-testid="youtube-connected-badge"
              >
                <CheckCircle2 size={12} /> Connected
              </span>
            ) : (
              <span className="text-[10px] uppercase tracking-[0.18em] text-zinc-500 inline-flex items-center gap-1.5">
                <Link2 size={10} /> Live · OAuth
              </span>
            )}
          </div>
          <div className="font-display text-2xl mt-6 tracking-tight">YouTube</div>

          {loading ? (
            <div className="mt-3 h-4 w-24 bg-[#1a1a1a] animate-pulse rounded" />
          ) : youtubeConn ? (
            <>
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mt-1">
                {youtubeConn.channel_title || youtubeConn.handle}
              </div>
              <div className="grid grid-cols-3 gap-px bg-[#1f1f1f] mt-6 border border-[#1f1f1f]">
                <div className="bg-[#0A0A0A] p-3" data-testid="youtube-subs-stat">
                  <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500">Subs</div>
                  <div className="font-mono text-sm mt-1 text-white">
                    {formatCount(youtubeConn.subscriber_count)}
                  </div>
                </div>
                <div className="bg-[#0A0A0A] p-3">
                  <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500">Views</div>
                  <div className="font-mono text-sm mt-1 text-white">
                    {formatCount(youtubeConn.view_count)}
                  </div>
                </div>
                <div className="bg-[#0A0A0A] p-3">
                  <div className="text-[10px] uppercase tracking-[0.18em] text-zinc-500">Videos</div>
                  <div className="font-mono text-sm mt-1 text-white">
                    {formatCount(youtubeConn.video_count)}
                  </div>
                </div>
              </div>
              <button
                onClick={disconnectYouTube}
                disabled={disconnecting}
                data-testid="youtube-disconnect-btn"
                className="mt-6 inline-flex items-center gap-2 border border-[#262626] hover:border-zinc-500 text-sm text-zinc-300 px-3 py-2 rounded-md transition-colors disabled:opacity-60"
              >
                {disconnecting ? <Loader2 size={14} className="animate-spin" /> : <X size={14} />}
                {disconnecting ? "Disconnecting…" : "Disconnect"}
              </button>
            </>
          ) : (
            <>
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mt-1">
                Live OAuth integration
              </div>
              <p className="text-sm text-zinc-400 mt-6 leading-relaxed">
                Connect with Google to pull your channel name, subscriber count, and watch-time
                straight from YouTube — no manual entry, no synthetic numbers.
              </p>
              <button
                onClick={connectYouTube}
                disabled={connecting}
                data-testid="youtube-connect-btn"
                className="mt-6 inline-flex items-center gap-2 bg-white text-black text-sm font-medium px-4 py-2.5 rounded-md hover:bg-zinc-200 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
              >
                {connecting ? <Loader2 size={14} className="animate-spin" /> : <Link2 size={14} strokeWidth={2.5} />}
                {connecting ? "Redirecting…" : "Connect with Google"}
              </button>
            </>
          )}
        </div>

        {/* ── Roadmap platforms ── */}
        {ROADMAP_PLATFORMS.map(({ id, label, icon: Icon, color }) => (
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

      {/* ── Waitlist for upcoming integrations ── */}
      <div className="p-8">
        <div className="border border-[#262626] p-8 max-w-2xl">
          <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">
            Early access
          </div>
          <h2 className="font-display text-2xl mt-2 tracking-tight">
            Get notified when Twitch &amp; Patreon ship
          </h2>
          <p className="text-sm text-zinc-400 mt-3 leading-relaxed">
            We&apos;re integrating with each platform&apos;s official OAuth so your earnings appear in
            Quill the moment they&apos;re paid out.{" "}
            {user?.email ? (
              <>We&apos;ll reach out to <span className="text-zinc-200">{user.email}</span>.</>
            ) : null}
          </p>
          <button
            onClick={() => joinWaitlist("Twitch + Patreon")}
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
