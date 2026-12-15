import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  clearToken,
  getToken,
  parentApi,
  setScreentimeExpiresAt,
  setToken,
} from "../api";
import AegisShell from "../components/AegisShell";
import ApprovalsQueue from "../components/ApprovalsQueue";
import DecisionsReplay from "../components/DecisionsReplay";
import IntentBox from "../components/IntentBox";
import PolicyEditor from "../components/PolicyEditor";
import SharedList from "../components/SharedList";

const DURATION_PRESETS = [
  { label: "1 min (Demo)", value: 1 },
  { label: "10 min", value: 10 },
  { label: "15 min", value: 15 },
  { label: "30 min", value: 30 },
  { label: "45 min", value: 45 },
  { label: "60 min", value: 60 },
];

export default function ParentDashboard() {
  const navigate = useNavigate();
  const [tab, setTab] = useState("rules");
  const [policyData, setPolicyData] = useState(null);
  const [loadingPolicy, setLoadingPolicy] = useState(true);
  const [refreshingFeed, setRefreshingFeed] = useState(false);
  const [banner, setBanner] = useState("");
  const [error, setError] = useState("");
  const [refreshSignal, setRefreshSignal] = useState(0);

  const [screentimeStatus, setScreentimeStatus] = useState(null);
  const [pendingCount, setPendingCount] = useState(0);
  const [showHandoverModal, setShowHandoverModal] = useState(false);
  const [handoverMinutes, setHandoverMinutes] = useState(15);
  const [handoverBusy, setHandoverBusy] = useState(false);
  const [handoverError, setHandoverError] = useState("");

  const loadDashboardData = useCallback(async () => {
    setLoadingPolicy(true);
    setError("");
    try {
      const [pol, st, pending] = await Promise.all([
        parentApi.getPolicy(),
        parentApi.getScreentime(),
        parentApi.listApprovals("pending"),
      ]);
      setPolicyData(pol);
      setScreentimeStatus(st);
      setPendingCount((pending || []).length);
    } catch (err) {
      if (err.status === 401 || err.status === 403) {
        clearToken("parent");
        navigate("/parent/login");
        return;
      }
      setError(err.message || "Could not load policy");
    } finally {
      setLoadingPolicy(false);
    }
  }, [navigate]);

  useEffect(() => {
    if (!getToken("parent")) {
      navigate("/parent/login");
      return;
    }
    loadDashboardData();
  }, [loadDashboardData, navigate]);

  const handleRefreshFeed = async () => {
    setRefreshingFeed(true);
    setBanner("");
    setError("");
    try {
      const res = await parentApi.refreshFeed();
      setBanner(
        `Feed refreshed against policy v${res.policy_version}: ${res.allowed_count} allowed, ${res.blocked_count} blocked, ${res.asked_count} awaiting approval.`
      );
      setRefreshSignal((n) => n + 1);
      parentApi
        .listApprovals("pending")
        .then((items) => setPendingCount((items || []).length))
        .catch(() => {});
    } catch (err) {
      setError(err.message || "Feed refresh failed");
    } finally {
      setRefreshingFeed(false);
    }
  };

  const handlePolicySaved = (updated) => {
    setPolicyData(updated);
    setRefreshSignal((n) => n + 1);
    parentApi
      .listApprovals("pending")
      .then((items) => setPendingCount((items || []).length))
      .catch(() => {});
  };

  const handleUnlockChild = async () => {
    setError("");
    try {
      const st = await parentApi.unlockChild();
      setScreentimeStatus(st);
      setScreentimeExpiresAt(null);
      setBanner("Screen-time lock cleared.");
    } catch (err) {
      setError(err.message || "Failed to clear screen-time lock");
    }
  };

  const handleStartHandover = async (e) => {
    e.preventDefault();
    const mins = Number(handoverMinutes);
    if (!Number.isFinite(mins) || mins <= 0 || mins > 240) {
      setHandoverError("Please enter between 0.5 and 240 minutes.");
      return;
    }
    setHandoverBusy(true);
    setHandoverError("");
    try {
      const res = await parentApi.handover(mins);
      clearToken("parent");
      setToken("child", res.access_token);
      setScreentimeExpiresAt(res.expires_at);
      navigate("/child", { replace: true });
    } catch (err) {
      setHandoverError(err.message || "Could not start Kiddo's Corner");
    } finally {
      setHandoverBusy(false);
    }
  };

  const tabs = [
    { id: "rules", label: "Rules & Intent" },
    {
      id: "approvals",
      label:
        pendingCount > 0 ? `Approvals Queue (${pendingCount})` : "Approvals Queue",
    },
    { id: "replay", label: "Decisions Replay" },
    { id: "shared", label: "Shared With You" },
  ];

  const navRight = (
    <>
      <span className="rounded-md bg-black/15 px-3 py-1.5 text-xs font-bold uppercase tracking-wider text-white">
        {policyData ? `Policy v${policyData.version}` : "Loading..."}
      </span>
      <button
        type="button"
        onClick={() => {
          setHandoverError("");
          setShowHandoverModal(true);
        }}
        className="rounded-md bg-white px-4 py-2 font-display text-xs uppercase tracking-wider text-[#5B3DF5] shadow-md transition hover:bg-slate-50"
      >
        📱 Hand Over Phone
      </button>
      <button
        type="button"
        disabled={refreshingFeed}
        onClick={handleRefreshFeed}
        className="rounded-md bg-[#5B3DF5] px-4 py-2 font-display text-xs uppercase tracking-wider text-white shadow-md transition hover:bg-[#4929E4] disabled:opacity-60"
      >
        {refreshingFeed ? "Refreshing..." : "Refresh Feed"}
      </button>
      <button
        type="button"
        onClick={() => {
          clearToken("parent");
          navigate("/parent/login");
        }}
        className="rounded-md border border-white/60 px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-white/10"
      >
        Sign Out
      </button>
    </>
  );

  const subHeader = (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="font-display text-2xl uppercase tracking-wider text-white">
        Parent Dashboard
      </h1>
      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`rounded-md px-4 py-2 text-xs font-bold uppercase tracking-wider transition ${
              tab === t.id
                ? "bg-[#5B3DF5] text-white shadow"
                : "bg-white/85 text-slate-800 hover:bg-white"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>
    </div>
  );

  return (
    <AegisShell subtitle="PARENT CONTROLS" navRight={navRight} subHeader={subHeader}>
      <div className="space-y-6">
        {screentimeStatus?.locked && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white/95 px-5 py-4 shadow-lg">
            <div className="text-sm font-bold text-slate-900">
              ⏳ Kiddo&apos;s previous screen time ended and the child view is currently locked.
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setShowHandoverModal(true)}
                className="rounded-xl bg-[#5B3DF5] px-4 py-2 font-display text-xs uppercase tracking-wider text-white hover:bg-[#4929E4]"
              >
                Set New Time &amp; Hand Over
              </button>
              <button
                type="button"
                onClick={handleUnlockChild}
                className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-bold text-slate-800 hover:bg-slate-50"
              >
                Clear Lock
              </button>
            </div>
          </div>
        )}

        {banner && (
          <div className="rounded-2xl bg-emerald-900/90 px-5 py-3 text-sm font-semibold text-white shadow">
            {banner}
          </div>
        )}
        {error && (
          <div className="rounded-2xl bg-rose-900/90 px-5 py-3 text-sm font-semibold text-white shadow">
            {error}
          </div>
        )}

        {tab === "rules" && (
          <div className="space-y-6">
            <IntentBox onPolicySaved={handlePolicySaved} />
            {loadingPolicy ? (
              <div className="h-64 animate-pulse rounded-2xl bg-white/80" />
            ) : (
              <PolicyEditor
                policyData={policyData}
                onPolicySaved={handlePolicySaved}
              />
            )}
          </div>
        )}

        {tab === "approvals" && (
          <ApprovalsQueue
            refreshSignal={refreshSignal}
            onPolicyChanged={() => {
              loadDashboardData();
              setRefreshSignal((n) => n + 1);
            }}
          />
        )}

        {tab === "replay" && <DecisionsReplay refreshSignal={refreshSignal} />}

        {tab === "shared" && <SharedList refreshSignal={refreshSignal} />}
      </div>

      {showHandoverModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/65 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl">
            <h2 className="font-display text-2xl uppercase tracking-wider text-slate-900">
              Hand Over Phone to Kiddo
            </h2>
            <p className="mt-1 font-sans text-sm text-slate-600">
              Last-minute reminder: set how long Kiddo can watch before the app
              locks and asks them to hand the phone back to you.
            </p>

            <form onSubmit={handleStartHandover} className="mt-5 space-y-4">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-600">
                  Allowed Screen Time
                </label>
                <div className="mt-2 grid grid-cols-3 gap-2">
                  {DURATION_PRESETS.map((preset) => (
                    <button
                      key={preset.value}
                      type="button"
                      onClick={() => setHandoverMinutes(preset.value)}
                      className={`rounded-xl border px-3 py-2 text-xs font-bold transition ${
                        Number(handoverMinutes) === preset.value
                          ? "border-[#5B3DF5] bg-indigo-50 text-[#5B3DF5]"
                          : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-600">
                  Or custom minutes (e.g. 0.5 for 30s test)
                </label>
                <input
                  type="number"
                  step="0.5"
                  min="0.5"
                  max="240"
                  value={handoverMinutes}
                  onChange={(e) => setHandoverMinutes(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm font-bold focus:border-[#5B3DF5] focus:outline-none"
                />
              </div>

              <div className="space-y-1 rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950">
                <div className="font-extrabold">Last-Minute Safety Checklist:</div>
                <div>• Active rules (Policy v{policyData?.version || 1}) will be enforced.</div>
                <div>• Parent Dashboard will sign out before switching to Kiddo&apos;s Corner.</div>
                <div>• After {handoverMinutes} min, Kiddo is locked out until Parent unlocks.</div>
              </div>

              {handoverError && (
                <div className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-bold text-rose-700">
                  {handoverError}
                </div>
              )}

              <div className="flex gap-3 pt-1">
                <button
                  type="button"
                  onClick={() => setShowHandoverModal(false)}
                  className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-bold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={handoverBusy}
                  className="flex-1 rounded-xl bg-[#5B3DF5] px-4 py-2.5 font-display text-sm uppercase tracking-wider text-white hover:bg-[#4929E4] disabled:opacity-60"
                >
                  {handoverBusy ? "Starting..." : "Start Kiddos Corner"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AegisShell>
  );
}
