import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { authApi, setToken } from "../api";
import AegisShell from "../components/AegisShell";

export default function ParentLogin() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const isLockedRedirect = searchParams.get("locked") === "1";

  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await authApi.parentLogin(password);
      setToken("parent", res.access_token);
      navigate("/parent");
    } catch (err) {
      setError(err.message || "Invalid parent password");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AegisShell
      subtitle="PARENT LOGIN"
      navRight={
        <Link
          to="/"
          className="rounded-md bg-white/95 px-4 py-2 text-xs font-extrabold uppercase tracking-wider text-slate-800 shadow hover:bg-white"
        >
          ← Back Home
        </Link>
      }
    >
      <div className="mx-auto max-w-md py-4">
        <div className="rounded-2xl bg-white/95 p-8 shadow-2xl backdrop-blur">
          <h1 className="font-display text-3xl uppercase tracking-wider text-slate-900">
            Parent Login
          </h1>
          <p className="mt-1 font-sans text-sm font-medium text-slate-600">
            Sign in with your parent password to manage rules, approvals, or hand
            over the device. (Demo password/PIN:{" "}
            <span className="font-bold text-slate-900">1234</span>)
          </p>

          {isLockedRedirect && (
            <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs font-bold text-amber-950">
              Kiddo&apos;s screen time ended. Sign in to unlock or set a new time
              limit.
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-700">
                Parent Password
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter parent password"
                required
                autoFocus
                className="mt-1.5 w-full rounded-xl border border-slate-300 px-4 py-3 font-sans text-base focus:border-[#5B3DF5] focus:outline-none"
              />
            </div>

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-bold text-rose-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-[#5B3DF5] px-4 py-3 font-display text-base uppercase tracking-wider text-white shadow-md transition hover:bg-[#4929E4] disabled:opacity-60"
            >
              {loading ? "Signing In..." : "Unlock Parent Dashboard"}
            </button>
          </form>
        </div>
      </div>
    </AegisShell>
  );
}
