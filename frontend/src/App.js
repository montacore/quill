import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";

import { AuthProvider, useAuth } from "@/context/AuthContext";
import Landing from "@/pages/Landing";
import AuthCallback from "@/pages/AuthCallback";
import Dashboard from "@/pages/Dashboard";
import Invoices from "@/pages/Invoices";
import InvoiceBuilder from "@/pages/InvoiceBuilder";
import PublicInvoice from "@/pages/PublicInvoice";
import Splits from "@/pages/Splits";
import Wallet from "@/pages/Wallet";
import Platforms from "@/pages/Platforms";
import Tax from "@/pages/Tax";
import Settings from "@/pages/Settings";
import Pricing from "@/pages/Pricing";
import CryptoCheckout from "@/pages/CryptoCheckout";
import Terms from "@/pages/Terms";
import Privacy from "@/pages/Privacy";
import Refunds from "@/pages/Refunds";
import TaxSeasonPack from "@/pages/TaxSeasonPack";
import AppLayout from "@/components/AppLayout";
import ErrorBoundary from "@/components/ErrorBoundary";

const Protected = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#0A0A0A] text-zinc-400">
        <div className="text-xs uppercase tracking-[0.2em]">Loading</div>
      </div>
    );
  }
  if (!user) return <Navigate to="/" replace />;
  return children;
};

function App() {
  return (
    <div className="App">
      <ErrorBoundary>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/auth/profile" element={<AuthCallback />} />
            <Route path="/pay/:invoiceId" element={<PublicInvoice />} />
            <Route path="/public/invoice/:invoiceId" element={<PublicInvoice />} />
            <Route path="/pricing" element={<Pricing />} />
            <Route path="/terms" element={<Terms />} />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/refunds" element={<Refunds />} />
            <Route path="/tax-pack" element={<TaxSeasonPack />} />

            <Route element={<Protected><AppLayout /></Protected>}>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/invoices" element={<Invoices />} />
              <Route path="/invoices/new" element={<InvoiceBuilder />} />
              <Route path="/splits" element={<Splits />} />
              <Route path="/wallet" element={<Wallet />} />
              <Route path="/platforms" element={<Platforms />} />
              <Route path="/tax" element={<Tax />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/checkout/:subInvoiceId" element={<CryptoCheckout />} />
            </Route>
          </Routes>
        </BrowserRouter>
        <Toaster theme="dark" position="top-right" />
      </AuthProvider>
      </ErrorBoundary>
    </div>
  );
}

export default App;
