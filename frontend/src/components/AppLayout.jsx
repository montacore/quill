import React, { useState, useEffect } from "react";
import { Outlet, NavLink, useNavigate, useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  LayoutDashboard,
  FileText,
  GitBranch,
  Wallet,
  Calculator,
  Settings,
  Sparkles,
  LogOut,
  Plus,
  Menu,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const NAV = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, tid: "nav-dashboard" },
  { to: "/invoices", label: "Invoices", icon: FileText, tid: "nav-invoices" },
  { to: "/splits", label: "Splits", icon: GitBranch, tid: "nav-splits" },
  { to: "/wallet", label: "Wallet", icon: Wallet, tid: "nav-wallet" },
  { to: "/tax", label: "Tax", icon: Calculator, tid: "nav-tax" },
  { to: "/pricing", label: "Pricing", icon: Sparkles, tid: "nav-pricing" },
  { to: "/settings", label: "Settings", icon: Settings, tid: "nav-settings" },
];

const SidebarContent = ({ user, logout, navigate, onNavigate }) => (
  <>
    <div className="h-16 flex items-center px-6 border-b border-[#2c241e]">
      <NavLink
        to="/dashboard"
        onClick={onNavigate}
        className="font-display text-lg tracking-tight flex items-center gap-1.5"
        data-testid="brand-link"
      >
        Quill<span style={{ color: "hsl(var(--quill-warm))" }}>.</span>
      </NavLink>
    </div>

    <div className="px-3 py-4">
      <button
        onClick={() => {
          navigate("/invoices/new");
          onNavigate?.();
        }}
        data-testid="sidebar-new-invoice-btn"
        className="w-full flex items-center justify-center gap-2 text-sm font-medium py-2.5 rounded-md transition-all hover:brightness-95"
        style={{
          background: "linear-gradient(180deg, hsl(var(--quill-info)) 0%, hsl(var(--quill-warm)) 100%)",
          color: "hsl(var(--quill-ink-warm))",
        }}
      >
        <Plus size={14} strokeWidth={2.5} />
        New invoice
      </button>
    </div>

    <nav className="flex-1 px-2 space-y-0.5 overflow-y-auto">
      {NAV.map(({ to, label, icon: Icon, tid }) => (
        <NavLink
          key={to}
          to={to}
          onClick={onNavigate}
          data-testid={tid}
          className={({ isActive }) =>
            `relative flex items-center gap-3 px-3 py-2.5 text-sm rounded-md transition-colors ${
              isActive
                ? "text-white"
                : "text-zinc-400 hover:text-white hover:bg-[#241c17]"
            }`
          }
          style={({ isActive }) =>
            isActive
              ? {
                  background:
                    "linear-gradient(90deg, hsl(var(--quill-warm) / 0.14) 0%, hsl(var(--quill-accent) / 0.06) 100%)",
                  boxShadow: "inset 2px 0 0 hsl(var(--quill-warm))",
                }
              : undefined
          }
        >
          <Icon size={16} strokeWidth={1.5} />
          {label}
        </NavLink>
      ))}
    </nav>

    <div className="border-t border-[#2c241e] p-3">
      <div className="flex items-center gap-3 px-2 py-2">
        {user?.picture ? (
          <img src={user.picture} alt="" className="w-8 h-8 rounded-full" />
        ) : (
          <div className="w-8 h-8 rounded-full bg-[#241c17] flex items-center justify-center text-xs">
            {user?.name?.[0]?.toUpperCase() || "U"}
          </div>
        )}
        <div className="flex-1 min-w-0">
          <div className="text-sm truncate" data-testid="user-name">{user?.name}</div>
          <div
            className="text-[10px] uppercase tracking-[0.18em] truncate flex items-center gap-1.5"
            style={{
              color:
                user?.kyc_status === "verified"
                  ? "hsl(var(--quill-accent))"
                  : "hsl(var(--quill-warm))",
            }}
          >
            {user?.kyc_status === "verified" ? (
              <>
                <span className="quill-pulse-dot" />
                Verified
              </>
            ) : (
              "Pending KYC"
            )}
          </div>
        </div>
        <button
          onClick={logout}
          data-testid="logout-btn"
          className="text-zinc-400 hover:text-white p-1.5 rounded-md hover:bg-[#241c17]"
          title="Sign out"
        >
          <LogOut size={14} strokeWidth={1.5} />
        </button>
      </div>
    </div>
  </>
);

const AppLayout = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  // Close drawer on route change
  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  // Lock body scroll when drawer open
  useEffect(() => {
    if (mobileOpen) {
      document.body.style.overflow = "hidden";
    } else {
      document.body.style.overflow = "";
    }
    return () => { document.body.style.overflow = ""; };
  }, [mobileOpen]);

  return (
    <div className="min-h-screen quill-tint-warm-bg text-white md:flex">
      {/* ── Mobile top bar ──────────────────────────────────────── */}
      <header
        className="md:hidden sticky top-0 z-30 h-14 flex items-center justify-between px-4 border-b border-[#2c241e] backdrop-blur-md"
        style={{ background: "rgba(26, 20, 16, 0.85)" }}
        data-testid="mobile-topbar"
      >
        <NavLink to="/dashboard" className="font-display text-base tracking-tight">
          Quill<span style={{ color: "hsl(var(--quill-warm))" }}>.</span>
        </NavLink>
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          aria-label="Open menu"
          data-testid="mobile-menu-open"
          className="p-2 -mr-2 text-zinc-300 hover:text-white"
        >
          <Menu size={20} strokeWidth={1.75} />
        </button>
      </header>

      {/* ── Desktop sidebar (≥ md) ──────────────────────────────── */}
      <aside
        className="hidden md:flex w-60 shrink-0 border-r border-[#2c241e] flex-col backdrop-blur-sm relative"
        style={{ background: "rgba(20, 15, 12, 0.85)" }}
        data-testid="desktop-sidebar"
      >
        <div
          aria-hidden
          className="absolute inset-y-0 right-0 w-px pointer-events-none"
          style={{
            background:
              "linear-gradient(180deg, hsl(var(--quill-warm) / 0.5) 0%, hsl(var(--quill-accent) / 0.4) 50%, transparent 100%)",
          }}
        />
        <SidebarContent user={user} logout={logout} navigate={navigate} />
      </aside>

      {/* ── Mobile drawer ───────────────────────────────────────── */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              key="scrim"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              onClick={() => setMobileOpen(false)}
              className="md:hidden fixed inset-0 z-40 bg-black/60 backdrop-blur-sm"
              data-testid="mobile-drawer-scrim"
            />
            <motion.aside
              key="drawer"
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "tween", duration: 0.28, ease: [0.22, 0.61, 0.36, 1] }}
              className="md:hidden fixed inset-y-0 left-0 z-50 w-72 max-w-[85vw] flex flex-col border-r border-[#2c241e]"
              style={{ background: "rgba(20, 15, 12, 0.98)" }}
              data-testid="mobile-drawer"
            >
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close menu"
                data-testid="mobile-menu-close"
                className="absolute top-3 right-3 p-2 text-zinc-400 hover:text-white z-10"
              >
                <X size={18} strokeWidth={1.75} />
              </button>
              <SidebarContent
                user={user}
                logout={logout}
                navigate={navigate}
                onNavigate={() => setMobileOpen(false)}
              />
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* ── Main ─────────────────────────────────────────────────── */}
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
