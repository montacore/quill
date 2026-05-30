import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";

const AuthCallback = () => {
  const { exchangeSession } = useAuth();
  const navigate = useNavigate();
  const ran = useRef(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (ran.current) return;
    ran.current = true;
    const hash = window.location.hash || "";
    const params = new URLSearchParams(hash.startsWith("#") ? hash.slice(1) : hash);
    const sessionId = params.get("session_id");
    if (!sessionId) {
      setError("Missing session_id");
      return;
    }
    (async () => {
      try {
        await exchangeSession(sessionId);
        navigate("/dashboard", { replace: true });
      } catch (e) {
        setError(e?.response?.data?.detail || "Login failed");
      }
    })();
  }, [exchangeSession, navigate]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#0A0A0A] text-white" data-testid="auth-callback">
      <div className="text-center">
        <div className="text-[10px] uppercase tracking-[0.28em] text-zinc-500">CreatorPay</div>
        <div className="font-display text-2xl mt-3 tracking-tight">
          {error ? "Sign-in failed" : "Signing you in…"}
        </div>
        {error && <div className="text-rose-400 text-sm mt-4" data-testid="auth-error">{error}</div>}
      </div>
    </div>
  );
};

export default AuthCallback;
