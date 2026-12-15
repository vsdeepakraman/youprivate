import { useCallback, useEffect, useState } from "react";
import { parentApi } from "../api";

function humanizeApprovalReason(item) {
  const rule = item.rule_fired || "";
  const raw = (item.reason || "").trim();

  if (rule === "rule_7_missing_metadata") {
    return "YouTube didn't provide complete kids/age details for this video. Please take a quick look before allowing it.";
  }
  if (
    raw.includes("AI check unavailable") ||
    raw.includes("Gray-area metadata") ||
    raw.includes("requires parent review")
  ) {
    return "This video isn't marked as 'Made for Kids' on YouTube, so we paused it for your OK.";
  }
  if (raw.includes("AI returned ALLOW")) {
    return "This video needs your personal review before Kiddo can watch it.";
  }
  return raw.replace(/^AI assessment \(metadata only\):\s*/i, "");
}

export default function ApprovalsQueue({ onPolicyChanged, refreshSignal }) {
  const [statusFilter, setStatusFilter] = useState("pending");
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await parentApi.listApprovals(statusFilter);
      setItems(data);
    } catch (err) {
      setError(err.message || "Failed to load requests");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  const handleDecide = async (id, decision) => {
    setBusyId(id);
    setError("");
    try {
      await parentApi.decideApproval(id, decision);
      await load();
      if (onPolicyChanged) onPolicyChanged();
    } catch (err) {
      setError(err.message || "Failed to save your choice");
    } finally {
      setBusyId(null);
    }
  };

  const tabLabels = {
    pending: "Needs Review",
    approved: "Allowed",
    blocked: "Blocked",
    all: "All",
  };

  return (
    <section className="rounded-2xl bg-white/95 p-6 shadow-lg backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-2xl uppercase tracking-wider text-slate-900">
            Videos Waiting For Your OK
          </h2>
          <p className="text-sm text-slate-600">
            Only videos that need a parent&apos;s decision appear here. Allow a video to add it to Kiddo&apos;s shelf, or block it permanently.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {["pending", "approved", "blocked", "all"].map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`rounded-xl px-3.5 py-2 text-xs font-bold ${
                statusFilter === st
                  ? "bg-[#5B3DF5] text-white shadow"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {tabLabels[st]}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="mt-4 space-y-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-24 animate-pulse rounded-2xl bg-slate-100" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="mt-6 rounded-2xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center">
          <p className="text-base font-bold text-slate-700">
            All caught up!
          </p>
          <p className="mt-1 text-sm text-slate-500">
            There are no videos in &ldquo;{tabLabels[statusFilter]}&rdquo; right now.
          </p>
        </div>
      ) : (
        <div className="mt-5 grid gap-4">
          {items.map((item) => {
            const tags = item.video?.tags?.slice(0, 3) || [];
            return (
              <div
                key={item.id}
                className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center"
              >
                <div className="flex items-start gap-4">
                  {item.video?.thumbnail_url ? (
                    <img
                      src={item.video.thumbnail_url}
                      alt={item.video.title || item.video_id}
                      className="h-20 w-32 shrink-0 rounded-xl bg-slate-100 object-cover"
                    />
                  ) : (
                    <div className="flex h-20 w-32 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-2xl">
                      🎬
                    </div>
                  )}

                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-base font-extrabold text-slate-900">
                        {item.video?.title || "Untitled Video"}
                      </span>
                      {item.status !== "pending" && (
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                            item.status === "approved"
                              ? "bg-emerald-100 text-emerald-800"
                              : "bg-rose-100 text-rose-800"
                          }`}
                        >
                          {item.status === "approved" ? "Allowed" : "Blocked"}
                        </span>
                      )}
                    </div>

                    <div className="text-xs font-semibold text-slate-500">
                      Channel: {item.video?.channel_title || "Unknown Creator"}
                    </div>

                    <p className="text-sm text-slate-700">
                      {humanizeApprovalReason(item)}
                    </p>

                    {tags.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-0.5">
                        {tags.map((t) => (
                          <span
                            key={t}
                            className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-[#5B3DF5]"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                <div className="flex shrink-0 gap-2 sm:flex-col">
                  <button
                    type="button"
                    disabled={busyId === item.id || item.status === "approved"}
                    onClick={() => handleDecide(item.id, "approved")}
                    className="rounded-xl bg-emerald-600 px-5 py-2.5 text-xs font-extrabold uppercase tracking-wider text-white shadow-sm hover:bg-emerald-700 disabled:opacity-40"
                  >
                    Allow Video
                  </button>
                  <button
                    type="button"
                    disabled={busyId === item.id || item.status === "blocked"}
                    onClick={() => handleDecide(item.id, "blocked")}
                    className="rounded-xl bg-rose-600 px-5 py-2.5 text-xs font-extrabold uppercase tracking-wider text-white shadow-sm hover:bg-rose-700 disabled:opacity-40"
                  >
                    Block Video
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
