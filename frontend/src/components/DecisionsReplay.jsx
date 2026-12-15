import { useCallback, useEffect, useState } from "react";
import { parentApi } from "../api";

const OUTCOME_LABELS = {
  ALLOW: {
    text: "Allowed",
    badge: "bg-emerald-100 text-emerald-800",
  },
  BLOCK: {
    text: "Blocked",
    badge: "bg-rose-100 text-rose-800",
  },
  ASK_PARENT: {
    text: "Needs Your Decision",
    badge: "bg-amber-100 text-amber-900",
  },
};

const STAGE_LABELS = {
  feed: "Home Shelf",
  search: "Kid Search",
  play: "Tried to Play",
};

function humanizeDecisionReason(d) {
  const rule = d.rule_fired || "";
  const raw = (d.reason || "").trim();

  if (rule === "rule_0_blocked_video") return "You previously blocked this video.";
  if (rule === "rule_1_not_embeddable") return "Cannot play safely inside the app.";
  if (rule === "rule_2_blocked_channel") return "From a channel on your blocked list.";
  if (rule === "rule_3_blocked_keyword") return raw;
  if (rule === "rule_4_blocked_category") return "In a category you chose to block.";
  if (rule === "rule_5_age_restricted") return "Marked 18+ / age-restricted by YouTube.";
  if (rule === "rule_6_approved_video") return "Approved directly by you.";
  if (rule === "rule_6_allowed_channel") return "From a channel you trust.";
  if (rule === "rule_7_missing_metadata") {
    return "YouTube didn't include complete kids/age details—paused for your check.";
  }
  if (rule === "rule_8_preferred_topic_kids") {
    return raw.replace(/and madeForKids is true/i, "(Kids channel)");
  }
  if (
    raw.includes("AI check unavailable") ||
    raw.includes("Gray-area metadata") ||
    raw.includes("requires parent review")
  ) {
    return "Not marked 'Made for Kids'—waiting for your review.";
  }
  return raw.replace(/^AI assessment \(metadata only\):\s*/i, "");
}

export default function DecisionsReplay({ refreshSignal }) {
  // Default to ASK_PARENT so parents see topics needing their decision instead of every auto-approved item
  const [outcomeFilter, setOutcomeFilter] = useState("ASK_PARENT");
  const [decisions, setDecisions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [selectedRow, setSelectedRow] = useState(null);
  const [snapshotCache, setSnapshotCache] = useState({});
  const [snapshotLoading, setSnapshotLoading] = useState(false);

  const loadDecisions = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await parentApi.listDecisions(outcomeFilter);
      setDecisions(data);
    } catch (err) {
      setError(err.message || "Failed to load activity");
    } finally {
      setLoading(false);
    }
  }, [outcomeFilter]);

  useEffect(() => {
    loadDecisions();
  }, [loadDecisions, refreshSignal]);

  const handleSelectRow = async (row) => {
    setSelectedRow(row);
    const v = row.policy_version;
    if (snapshotCache[v]) return;
    setSnapshotLoading(true);
    try {
      const snap = await parentApi.getPolicyVersion(v);
      setSnapshotCache((prev) => ({ ...prev, [v]: snap }));
    } catch {
      // handled in UI if missing
    } finally {
      setSnapshotLoading(false);
    }
  };

  const activeSnapshot = selectedRow
    ? snapshotCache[selectedRow.policy_version]
    : null;

  const filterChips = [
    { value: "ASK_PARENT", label: "Needs Your Decision" },
    { value: "BLOCK", label: "Blocked" },
    { value: "ALLOW", label: "Allowed" },
    { value: "", label: "All Activity" },
  ];

  return (
    <section className="rounded-2xl bg-white/95 p-6 shadow-lg backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-2xl uppercase tracking-wider text-slate-900">
            Activity &amp; Decisions
          </h2>
          <p className="text-sm text-slate-600">
            See what needed your review or was blocked, and tap any item to see the family rules active at that time.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {filterChips.map((chip) => (
            <button
              key={chip.value || "ALL"}
              type="button"
              onClick={() => setOutcomeFilter(chip.value)}
              className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                outcomeFilter === chip.value
                  ? "bg-[#5B3DF5] text-white shadow"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {chip.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700">
          {error}
        </div>
      )}

      <div className="mt-5 grid gap-6 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          {loading ? (
            <div className="h-48 animate-pulse rounded-2xl bg-slate-100" />
          ) : decisions.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center text-sm font-medium text-slate-500">
              Nothing in this view right now.
            </div>
          ) : (
            decisions.map((d) => {
              const isSelected = selectedRow?.id === d.id;
              const badge = OUTCOME_LABELS[d.outcome] || {
                text: d.outcome,
                badge: "bg-slate-100 text-slate-800",
              };
              const isQuery = d.video_id.startsWith("query:");
              const title = isQuery
                ? `Searched "${d.video_id.slice(6)}"`
                : d.video?.title || d.video_id;

              return (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => handleSelectRow(d)}
                  className={`flex w-full items-start justify-between gap-4 rounded-2xl border p-4 text-left transition ${
                    isSelected
                      ? "border-[#5B3DF5] bg-indigo-50/70 shadow-sm"
                      : "border-slate-200 bg-white hover:border-indigo-200 hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-start gap-3">
                    {d.video?.thumbnail_url && (
                      <img
                        src={d.video.thumbnail_url}
                        alt={title}
                        className="h-14 w-24 shrink-0 rounded-lg bg-slate-100 object-cover"
                      />
                    )}
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-extrabold text-slate-900">
                          {title}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${badge.badge}`}
                        >
                          {badge.text}
                        </span>
                      </div>
                      {d.video?.channel_title && (
                        <div className="text-xs font-semibold text-slate-500">
                          {d.video.channel_title}
                        </div>
                      )}
                      <p className="text-xs text-slate-700">
                        {humanizeDecisionReason(d)}
                      </p>
                    </div>
                  </div>

                  <div className="shrink-0 text-right text-[11px] font-semibold text-slate-500">
                    <div>{STAGE_LABELS[d.stage] || d.stage}</div>
                    <div className="mt-0.5">
                      {new Date(d.timestamp).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </div>
                  </div>
                </button>
              );
            })
          )}
        </div>

        <aside className="h-fit rounded-2xl border border-slate-200 bg-slate-50 p-5">
          <h3 className="font-display text-lg uppercase tracking-wider text-slate-900">
            Rules Used Then
          </h3>
          {!selectedRow ? (
            <p className="mt-2 text-xs text-slate-500">
              Tap any item on the left to see which topics, blocked words, and channels were active when that decision happened.
            </p>
          ) : snapshotLoading && !activeSnapshot ? (
            <p className="mt-2 text-xs text-slate-500">Loading rules...</p>
          ) : activeSnapshot ? (
            <div className="mt-3 space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 font-bold text-[#5B3DF5]">
                  Rule Set #{activeSnapshot.version}
                </span>
                <span className="text-slate-500">
                  {new Date(activeSnapshot.created_at).toLocaleDateString()}
                </span>
              </div>

              <div className="rounded-xl bg-white p-3 shadow-sm">
                <div className="font-bold text-slate-800">Why this happened</div>
                <div className="mt-1 text-slate-600">
                  {humanizeDecisionReason(selectedRow)}
                </div>
              </div>

              <div className="space-y-2 rounded-xl bg-white p-3 shadow-sm">
                <div>
                  <span className="font-bold text-slate-700">Preferred Topics: </span>
                  <span className="text-slate-600">
                    {activeSnapshot.policy.preferred_topics?.length
                      ? activeSnapshot.policy.preferred_topics.join(", ")
                      : "None"}
                  </span>
                </div>
                <div>
                  <span className="font-bold text-slate-700">Blocked Words: </span>
                  <span className="text-slate-600">
                    {activeSnapshot.policy.blocked_keywords?.length
                      ? activeSnapshot.policy.blocked_keywords.join(", ")
                      : "None"}
                  </span>
                </div>
                <div>
                  <span className="font-bold text-slate-700">Trusted Channels: </span>
                  <span className="text-slate-600">
                    {activeSnapshot.policy.allowed_channels?.length || 0} channel(s)
                  </span>
                </div>
                <div>
                  <span className="font-bold text-slate-700">Blocked Channels: </span>
                  <span className="text-slate-600">
                    {activeSnapshot.policy.blocked_channels?.length || 0} channel(s)
                  </span>
                </div>
                <div>
                  <span className="font-bold text-slate-700">Child Age Limit: </span>
                  <span className="text-slate-600">
                    {activeSnapshot.policy.child_age_limit} years
                  </span>
                </div>
              </div>
            </div>
          ) : (
            <p className="mt-2 text-xs text-rose-600">
              Rule Set #{selectedRow.policy_version} unavailable.
            </p>
          )}
        </aside>
      </div>
    </section>
  );
}
