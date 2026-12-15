import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { authApi, setScreentimeExpiresAt, setToken } from "../api";
import AegisShell from "../components/AegisShell";

export default function ProfileSelect() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleChildEnter = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await authApi.childSession();
      setToken("child", res.access_token);
      setScreentimeExpiresAt(null);
      navigate("/child");
    } catch (err) {
      if (err.status === 403 && err.message === "SCREEN_TIME_EXPIRED") {
        navigate("/child/locked");
        return;
      }
      setError(err.message || "Could not start Kiddo's Corner");
    } finally {
      setLoading(false);
    }
  };

  const navRight = (
    <nav className="flex flex-wrap items-center gap-5 text-[11px] font-bold uppercase tracking-[0.18em] text-white/95 sm:gap-7">
      <a href="#hero" className="hover:text-white">
        Home
      </a>
      <a href="#features" className="hover:text-white">
        Rules
      </a>
      <button
        type="button"
        onClick={handleChildEnter}
        className="uppercase hover:text-white"
      >
        Kiddos Corner
      </button>
      <button
        type="button"
        onClick={() => navigate("/parent/login")}
        className="rounded-md bg-[#5B3DF5] px-4 py-2 font-bold text-white shadow-md transition hover:bg-[#4929E4]"
      >
        Parent Login
      </button>
    </nav>
  );

  return (
    <AegisShell subtitle="GUARD" navRight={navRight}>
      <section
        id="hero"
        className="grid items-center gap-10 py-4 lg:grid-cols-12"
      >
        <div className="lg:col-span-6">
          <h1 className="font-display text-5xl uppercase leading-[0.98] tracking-[0.06em] text-white drop-shadow-sm sm:text-6xl">
            AEGIS
            <span className="mt-2 block text-3xl tracking-[0.08em] sm:text-4xl">
              KIDS YOUTUBE
            </span>
          </h1>

          <p className="mt-5 max-w-md font-sans text-sm font-medium leading-relaxed text-white/95 sm:text-base">
            An explainable safety agent that guards what your child watches on
            YouTube under rules you set—with parent approvals, screen-time
            handover lock, and full decision replay.
          </p>

          {error && (
            <div className="mt-4 max-w-md rounded-lg bg-rose-900/80 px-4 py-2.5 text-xs font-bold text-white">
              {error}
            </div>
          )}

          <div className="mt-7">
            <button
              type="button"
              onClick={() => navigate("/parent/login")}
              className="rounded-md bg-[#5B3DF5] px-8 py-3.5 font-display text-base uppercase tracking-[0.14em] text-white shadow-lg transition hover:bg-[#4929E4]"
            >
              Start Demo →
            </button>
          </div>

          <div
            id="features"
            className="mt-8 flex flex-wrap items-center gap-5 font-sans text-xs font-bold text-white/95"
          >
            <span className="inline-flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-full border border-white/70 text-[11px]">
                ✓
              </span>
              Parent Rules
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-full border border-white/70 text-[11px]">
                ⏱
              </span>
              Screen-Time Lock
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-full border border-white/70 text-[11px]">
                ▶
              </span>
              Safe Player
            </span>
          </div>
        </div>

        {/* Right 3D Geometric Shapes Artwork */}
        <div className="relative flex min-h-[260px] items-center justify-center sm:min-h-[320px] lg:col-span-6">
          <svg
            viewBox="0 0 460 360"
            className="h-full w-full max-w-md drop-shadow-[0_20px_28px_rgba(40,12,95,0.32)]"
            xmlns="http://www.w3.org/2000/svg"
            aria-hidden="true"
          >
            <defs>
              <linearGradient id="cubeTop" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#7C4DFF" />
                <stop offset="100%" stopColor="#5B3DF5" />
              </linearGradient>
              <linearGradient id="cubeLeft" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#4B2FE8" />
                <stop offset="100%" stopColor="#351CB8" />
              </linearGradient>
              <linearGradient id="cubeRight" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#6B4DFF" />
                <stop offset="100%" stopColor="#4628D8" />
              </linearGradient>
              <radialGradient id="orbGrad" cx="35%" cy="30%" r="65%">
                <stop offset="0%" stopColor="#A78BFA" />
                <stop offset="55%" stopColor="#5B3DF5" />
                <stop offset="100%" stopColor="#2E1065" />
              </radialGradient>
              <linearGradient id="zigGrad" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#FF9770" />
                <stop offset="100%" stopColor="#6D28D9" />
              </linearGradient>
            </defs>

            <polyline
              points="38,76 62,56 80,74 104,52 124,70"
              fill="none"
              stroke="#6D28D9"
              strokeWidth="12"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <polyline
              points="38,70 62,50 80,68 104,46 124,64"
              fill="none"
              stroke="#FB923C"
              strokeWidth="8"
              strokeLinecap="round"
              strokeLinejoin="round"
            />

            <circle cx="215" cy="72" r="24" fill="url(#orbGrad)" />

            <g transform="translate(290, 20) scale(0.45)">
              <polygon points="60,0 120,30 60,60 0,30" fill="url(#cubeTop)" />
              <polygon points="0,30 60,60 60,125 0,95" fill="url(#cubeLeft)" />
              <polygon points="60,60 120,30 120,95 60,125" fill="url(#cubeRight)" />
            </g>

            <g transform="translate(115, 110) scale(1.45)">
              <polygon points="60,0 125,28 60,60 0,30" fill="url(#cubeTop)" />
              <polygon points="0,30 60,60 60,130 0,98" fill="url(#cubeLeft)" />
              <polygon points="60,60 125,28 125,98 60,130" fill="url(#cubeRight)" />
            </g>

            <g transform="translate(332, 138) scale(0.85)">
              <polygon points="55,0 110,25 55,52 0,26" fill="url(#cubeTop)" />
              <polygon points="0,26 55,52 55,112 0,84" fill="url(#cubeLeft)" />
              <polygon points="55,52 110,25 110,84 55,112" fill="url(#cubeRight)" />
            </g>

            <g transform="translate(34, 212) scale(0.62)">
              <polygon points="55,0 110,25 55,52 0,26" fill="url(#cubeTop)" />
              <polygon points="0,26 55,52 55,112 0,84" fill="url(#cubeLeft)" />
              <polygon points="55,52 110,25 110,84 55,112" fill="url(#cubeRight)" />
            </g>

            <circle cx="348" cy="256" r="18" fill="url(#orbGrad)" />

            <polyline
              points="232,340 278,284 316,320 364,262 414,300"
              fill="none"
              stroke="#4C1D95"
              strokeWidth="22"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <polyline
              points="232,332 278,276 316,312 364,254 414,292"
              fill="none"
              stroke="url(#zigGrad)"
              strokeWidth="14"
              strokeLinecap="round"
              strokeLinejoin="round"
            />

            <polyline
              points="10,336 48,306 72,326 112,292"
              fill="none"
              stroke="#5B3DF5"
              strokeWidth="12"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <polyline
              points="10,330 48,300 72,320 112,286"
              fill="none"
              stroke="#FBBF24"
              strokeWidth="7"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </div>
      </section>
    </AegisShell>
  );
}
