import React from "react";
import { Outlet, NavLink, useNavigate, useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  LayoutDashboard,
  FileText,
  GitBranch,
  Wallet,
  Plug,
  Calculator,
  Settings,
  Sparkles,
  LogOut,
  Plus,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const NAV = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, tid: "nav-dashboard" },
  { to: "/invoices", label: "Invoices", icon: FileText, tid: "nav-invoices" },
  { to: "/splits", label: "Splits", icon: GitBranch, tid: "nav-splits" },
  { to: "/wallet", label: "Wallet", icon: Wallet, tid: "nav-wallet" },
  { to: "/platforms", label: "Platforms", icon: Plug, tid: "nav-platforms" },
  { to: "/tax", label: "Tax", icon: Calculator, tid: "nav-tax" },
  { to: "/pricing", label: "Pricing", icon: Sparkles, tid: "nav-pricing" },
  { to: "/settings", label: "Settings", icon: Settings, tid: "nav-settings" },
];

const AppLayout = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white flex">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 border-r border-[#262626] flex flex-col bg-[#0A0A0A]">
        <div className="h-16 flex items-center px-6 border-b border-[#262626]">
          <NavLink to="/dashboard" className="font-display text-lg tracking-tight" data-testid="brand-link">
            Lumen<span className="text-zinc-500">.</span>
          </NavLink>
        </div>

        <div className="px-3 py-4">
          <button
            onClick={() => navigate("/invoices/new")}
            data-testid="sidebar-new-invoice-btn"
            className="w-full flex items-center justify-center gap-2 bg-white text-black text-sm font-medium py-2.5 rounded-md hover:bg-zinc-200 transition-colors"
          >
            <Plus size={14} strokeWidth={2.5} />
            New invoice
          </button>
        </div>

        <nav className="flex-1 px-2 space-y-0.5">
          {NAV.map(({ to, label, icon: Icon, tid }) => (
            <NavLink
              key={to}
              to={to}
              data-testid={tid}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 text-sm rounded-md transition-colors ${
                  isActive
                    ? "bg-[#1A1A1A] text-white"
                    : "text-zinc-400 hover:text-white hover:bg-[#141414]"
                }`
              }
            >
              <Icon size={16} strokeWidth={1.5} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-[#262626] p-3">
          <div className="flex items-center gap-3 px-2 py-2">
            {user?.picture ? (
              <img src={user.picture} alt="" className="w-8 h-8 rounded-full" />
            ) : (
              <div className="w-8 h-8 rounded-full bg-[#1A1A1A] flex items-center justify-center text-xs">
                {user?.name?.[0]?.toUpperCase() || "U"}
              </div>
            )}
            <div className="flex-1 min-w-0">
              <div className="text-sm truncate" data-testid="user-name">{user?.name}</div>
              <div className="text-[10px] text-zinc-500 uppercase tracking-[0.18em] truncate">
                {user?.kyc_status === "verified" ? "Verified" : "Pending KYC"}
              </div>
            </div>
            <button
              onClick={logout}
              data-testid="logout-btn"
              className="text-zinc-400 hover:text-white p-1.5 rounded-md hover:bg-[#1A1A1A]"
              title="Sign out"
            >
              <LogOut size={14} strokeWidth={1.5} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 min-w-0 overflow-x-hidden">
        <AnimatePresence mode="wait">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.28, ease: [0.22, 0.61, 0.36, 1] }}
          >
            <Outlet />
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  );
};

export default AppLayout;
