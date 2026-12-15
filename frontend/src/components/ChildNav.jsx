import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  childApi,
  clearToken,
  getScreentimeExpiresAt,
  setScreentimeExpiresAt,
} from "../api";
import AegisShell from "./AegisShell";

function formatRemaining(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export default function ChildNav({ children }) {
  const location = useLocation();
  const navigate = useNavigate();
  const [expiresAt, setExpiresAt] = useState(() => getScreentimeExpiresAt());
  const [remaining, setRemaining] = useState(() => {
    const exp = getScreentimeExpiresAt();
    return exp ? Math.max(0, Math.floor(exp - Date.now() / 1000)) : null;
  });

  useEffect(() => {
    let cancelled = false;
    childApi
      .getScreentime()
      .then((st) => {
        if (cancelled) return;
        if (st.locked) {
          clearToken("child");
          navigate("/child/locked", { replace: true });
          return;
        }
        if (st.active && st.expires_at) {
          setScreentimeExpiresAt(st.expires_at);
          setExpiresAt(st.expires_at);
          setRemaining(Math.max(0, Math.floor(st.expires_at - Date.now() / 1000)));
        } else {
          setScreentimeExpiresAt(null);
          setExpiresAt(null);
          setRemaining(null);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.status === 403 && err.message === "SCREEN_TIME_EXPIRED") {
          clearToken("child");
          navigate("/child/locked", { replace: true });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [navigate, location.pathname]);

  useEffect(() => {
    if (!expiresAt) return;
    const tick = () => {
      const left = Math.floor(expiresAt - Date.now() / 1000);
      if (left <= 0) {
        setRemaining(0);
        clearToken("child");
        navigate("/child/locked", { replace: true });
      } else {
        setRemaining(left);
      }
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [expiresAt, navigate]);

  const handleSwitchProfile = () => {
    clearToken("child");
    navigate("/");
  };

  const navBtn = (to, label) => {
    const active = location.pathname === to;
    return (
      <Link
        to={to}
        className={`inline-flex items-center justify-center rounded-md px-5 py-2.5 font-display text-sm uppercase tracking-wider transition ${
          active
            ? "bg-[#5B3DF5] text-white shadow-md"
            : "bg-white/95 text-slate-900 hover:bg-white shadow"
        }`}
      >
        {label}
      </Link>
    );
  };

  const navRight = (
    <nav className="flex flex-wrap items-center gap-3">
      {remaining !== null && (
        <span
          className={`rounded-md px-4 py-2 text-xs font-extrabold uppercase tracking-wider shadow ${
            remaining <= 60
              ? "animate-pulse bg-rose-600 text-white"
              : "bg-white text-[#5B3DF5]"
          }`}
        >
          ⏱ {formatRemaining(remaining)}
        </span>
      )}
      {navBtn("/child", "Home")}
      {navBtn("/child/search", "Search")}
      <button
        type="button"
        onClick={handleSwitchProfile}
        className="rounded-md border border-white/60 px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-white/10"
      >
        Switch Profile
      </button>
    </nav>
  );

  return (
    <AegisShell subtitle="KIDDOS CORNER" navRight={navRight}>
      {children}
    </AegisShell>
  );
}
