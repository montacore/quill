import React, { useEffect, useState } from "react";
import { api, fmtMoney, fmtDate } from "@/lib/api";
import PageHeader from "@/components/PageHeader";
import { SiYoutube, SiTwitch, SiPatreon } from "react-icons/si";
import { RefreshCw, Plug, X } from "lucide-react";
import { toast } from "sonner";

const PLATFORMS = [
  { id: "youtube", label: "YouTube", icon: SiYoutube, color: "#FF3B30" },
  { id: "twitch", label: "Twitch", icon: SiTwitch, color: "#9146FF" },
  { id: "patreon", label: "Patreon", icon: SiPatreon, color: "#F96854" },
];

const Platforms = () => {
  const [data, setData] = useState({ connections: [], revenue: [] });
  const [busy, setBusy] = useState(false);
  const [handles, setHandles] = useState({});

  const load = async () => {
    const r = await api.get("/platforms");
    setData(r.data);
  };
  useEffect(() => { load(); }, []);

  const connected = (id) => data.connections.find((c) => c.platform === id);

  const connect = async (id) => {
    try {
      await api.post("/platforms/connect", { platform: id, handle: handles[id] || null });
      toast.success(`${id} connected`);
      load();
    } catch (e) { toast.error("Failed"); }
  };

  const disconnect = async (id) => {
    if (!window.confirm(`Disconnect ${id}? This will clear synced revenue.`)) return;
    await api.post("/platforms/disconnect", { platform: id });
    toast.success("Disconnected");
    load();
  };

  const sync = async () => {
    setBusy(true);
    try {
      const r = await api.post("/platforms/sync");
      toast.success(`Synced ${r.data.synced} new periods`);
      load();
    } catch { toast.error("Sync failed"); }
    finally { setBusy(false); }
  };

  // group revenue by platform
  const byPlat = data.revenue.reduce((acc, r) => {
    acc[r.platform] = (acc[r.platform] || 0) + Number(r.amount);
    return acc;
  }, {});

  return (
    <div data-testid="platforms-page">
      <PageHeader
        overline="Connections"
        title="Platforms"
        description="Sync your earnings from YouTube, Twitch, and Patreon into one ledger. Sandbox data is generated for demo accounts."
        actions={
          <button onClick={sync} disabled={busy} data-testid="sync-all-btn"
            className="inline-flex items-center gap-2 bg-white text-black text-sm font-medium px-4 py-2 rounded-md hover:bg-zinc-200 disabled:opacity-50">
            {busy ? <RefreshCw size={14} className="animate-spin" /> : <RefreshCw size={14} strokeWidth={2.5} />}
            Sync all
          </button>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-3 border-t border-l border-[#262626]">
        {PLATFORMS.map(({ id, label, icon: Icon, color }) => {
          const c = connected(id);
          return (
            <div key={id} className="p-8 border-r border-b border-[#262626]" data-testid={`platform-card-${id}`}>
              <div className="flex items-center justify-between">
                <Icon size={28} style={{ color }} />
                <span className={`text-[10px] uppercase tracking-[0.18em] ${c ? "text-emerald-400" : "text-zinc-500"}`}>
                  {c ? "Connected" : "Not connected"}
                </span>
              </div>
              <div className="font-display text-2xl mt-6 tracking-tight">{label}</div>
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mt-1">
                {c ? `Last sync ${fmtDate(c.last_synced_at)}` : "Connect to start syncing"}
              </div>
              <div className="font-mono text-xl mt-6">{fmtMoney(byPlat[id] || 0)}</div>
              <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500">Lifetime synced</div>

              <div className="mt-6">
                {c ? (
                  <button onClick={() => disconnect(id)} data-testid={`disconnect-${id}`}
                    className="w-full inline-flex items-center justify-center gap-2 border border-[#262626] hover:border-rose-500/50 text-zinc-400 hover:text-rose-400 text-sm py-2.5 rounded-md">
                    <X size={14} /> Disconnect
                  </button>
                ) : (
                  <>
                    <input
                      value={handles[id] || ""}
                      onChange={(e) => setHandles({ ...handles, [id]: e.target.value })}
                      placeholder="Channel / handle"
                      data-testid={`handle-input-${id}`}
                      className="w-full bg-[#0A0A0A] border border-[#262626] px-3 py-2 text-sm mb-2 focus:outline-none focus:border-white"
                    />
                    <button onClick={() => connect(id)} data-testid={`connect-${id}`}
                      className="w-full bg-white text-black text-sm font-medium py-2.5 rounded-md hover:bg-zinc-200 inline-flex items-center justify-center gap-2">
                      <Plug size={14} strokeWidth={2.5} /> Connect
                    </button>
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Recent revenue rows */}
      <div className="p-8">
        <div className="text-[10px] uppercase tracking-[0.22em] text-zinc-500 mb-4">Synced revenue</div>
        <div className="border border-[#262626]">
          {data.revenue.length === 0 ? (
            <div className="p-10 text-center text-zinc-500 text-sm" data-testid="revenue-empty">
              No revenue yet. Connect a platform and hit "Sync all".
            </div>
          ) : (
            <table className="w-full">
              <thead>
                <tr className="text-left text-[10px] uppercase tracking-[0.18em] text-zinc-500 border-b border-[#262626]">
                  <th className="p-4 font-normal">Period</th>
                  <th className="p-4 font-normal">Platform</th>
                  <th className="p-4 font-normal text-right">Amount</th>
                </tr>
              </thead>
              <tbody>
                {data.revenue.slice().reverse().map((r, i) => (
                  <tr key={i} className="border-b border-[#262626] last:border-b-0">
                    <td className="p-4 font-mono text-sm">{r.period}</td>
                    <td className="p-4 text-sm capitalize">{r.platform}</td>
                    <td className="p-4 text-right font-mono text-sm">{fmtMoney(r.amount, r.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};

export default Platforms;
