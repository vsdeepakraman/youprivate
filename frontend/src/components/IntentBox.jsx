import { useState } from "react";
import { parentApi } from "../api";

const PROMPT_EXAMPLES = [
  "only space",
  "allow dinosaurs and robotics",
  "block zoo",
  "only math and science",
];

export default function IntentBox({ onPolicySaved }) {
  const [text, setText] = useState("");
  const [parsing, setParsing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [preview, setPreview] = useState(null);
  const [selections, setSelections] = useState({});
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const handleParse = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setParsing(true);
    setError("");
    setSuccessMsg("");
    try {
      const res = await parentApi.parseIntent(text);
      setPreview(res);
      setSelections({});
    } catch (err) {
      setError(err.message || "Could not parse rules");
    } finally {
      setParsing(false);
    }
  };

  const unresolvedAmbiguous = (preview?.channel_resolutions || []).some(
    (r) => r.status === "ambiguous" && !selections[r.query]
  );

  const handleConfirm = async () => {
    if (!preview) return;
    setConfirming(true);
    setError("");
    try {
      const channelTargets = {};
      for (const item of preview.channel_resolutions || []) {
        channelTargets[item.query] = item.target_list;
      }
      const saved = await parentApi.confirmIntent({
        proposed_policy: preview.proposed_policy,
        channel_selections: selections,
        channel_targets: channelTargets,
      });
      const refreshed = await parentApi.refreshFeed();
      setPreview(null);
      setText("");
      setSuccessMsg(
        `Saved policy v${saved.version} and updated Kiddo's Corner (${refreshed.allowed_count} allowed, ${refreshed.blocked_count} blocked, ${refreshed.asked_count} awaiting approval).`
      );
      onPolicySaved(saved);
    } catch (err) {
      setError(err.message || "Failed to confirm rules");
    } finally {
      setConfirming(false);
    }
  };

  return (
    <section className="rounded-2xl bg-white/95 p-6 shadow-lg backdrop-blur">
      <h2 className="font-display text-xl uppercase tracking-wider text-slate-900">
        Plain-Language Rule Assistant
      </h2>
      <p className="text-xs text-slate-500">
        Describe rule changes in plain English. Nothing is saved until you review the diff and confirm.
      </p>

      <form onSubmit={handleParse} className="mt-4 space-y-3">
        <div className="flex flex-wrap gap-2">
          {PROMPT_EXAMPLES.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => setText(ex)}
              className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-bold text-[#5B3DF5] hover:bg-indigo-100"
            >
              {ex}
            </button>
          ))}
        </div>
        <textarea
          rows={3}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder='e.g. only space | allow dinosaurs and robotics | block zoo; set age limit to 7'
          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        />
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={parsing || !text.trim()}
            className="rounded-xl bg-[#5B3DF5] px-4 py-2 font-display text-sm uppercase tracking-wider text-white shadow hover:bg-[#4929E4] disabled:opacity-60"
          >
            {parsing ? "Parsing..." : "Preview Changes"}
          </button>
          {successMsg && (
            <span className="text-sm font-semibold text-emerald-700">{successMsg}</span>
          )}
          {error && (
            <span className="text-sm font-semibold text-rose-700">{error}</span>
          )}
        </div>
      </form>

      {preview && (
        <div className="mt-5 space-y-4 rounded-2xl border-2 border-indigo-200 bg-indigo-50/50 p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-extrabold text-slate-900">
              Confirmation Card (Not Saved Yet)
            </h3>
            <button
              type="button"
              onClick={() => setPreview(null)}
              className="text-xs font-bold text-slate-500 hover:text-slate-800"
            >
              Discard
            </button>
          </div>

          {preview.conflicts?.length > 0 && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-bold text-amber-900">
              {preview.conflicts.map((c, idx) => (
                <div key={idx}>⚠ {c}</div>
              ))}
            </div>
          )}

          {preview.channel_resolutions?.length > 0 && (
            <div className="space-y-3">
              <div className="text-xs font-bold uppercase tracking-wide text-slate-600">
                Channel Resolution
              </div>
              {preview.channel_resolutions.map((res) => (
                <div
                  key={`${res.target_list}:${res.query}`}
                  className="rounded-xl border border-slate-200 bg-white p-3 text-sm"
                >
                  <div className="font-bold text-slate-800">
                    &ldquo;{res.query}&rdquo; → {res.target_list} ({res.status})
                  </div>
                  {res.status === "resolved" && res.candidates[0] && (
                    <div className="mt-1 text-xs text-emerald-700">
                      Matched: {res.candidates[0].title} ({res.candidates[0].channel_id})
                    </div>
                  )}
                  {res.status === "ambiguous" && (
                    <div className="mt-2 space-y-1.5">
                      <div className="text-xs font-semibold text-amber-700">
                        Multiple channels matched. Select the exact channel:
                      </div>
                      {res.candidates.map((cand) => (
                        <label
                          key={cand.channel_id}
                          className="flex cursor-pointer items-start gap-2 rounded-lg border border-slate-200 p-2 hover:bg-slate-50"
                        >
                          <input
                            type="radio"
                            name={`chan_${res.query}`}
                            value={cand.channel_id}
                            checked={selections[res.query] === cand.channel_id}
                            onChange={() =>
                              setSelections((s) => ({
                                ...s,
                                [res.query]: cand.channel_id,
                              }))
                            }
                          />
                          <div className="text-xs">
                            <div className="font-bold text-slate-900">
                              {cand.title} ({cand.channel_id})
                            </div>
                            <div className="text-slate-500">{cand.description}</div>
                          </div>
                        </label>
                      ))}
                    </div>
                  )}
                  {res.status === "unresolved" && (
                    <div className="mt-1 text-xs font-semibold text-rose-700">
                      No matching channel found. We never guess—please refine the name or add the channel ID manually above.
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          <div>
            <div className="text-xs font-bold uppercase tracking-wide text-slate-600">
              Proposed Diff
            </div>
            {preview.diff?.length === 0 ? (
              <p className="mt-1 text-xs text-slate-600">
                No direct rule diff yet (select ambiguous channel or refine prompt).
              </p>
            ) : (
              <div className="mt-2 space-y-2">
                {preview.diff.map((d) => (
                  <div
                    key={d.field}
                    className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
                  >
                    <span className="font-bold text-slate-800">{d.field}: </span>
                    {d.old_value !== null && d.new_value !== null && (
                      <span>
                        {d.old_value} → <strong>{d.new_value}</strong>
                      </span>
                    )}
                    {d.added?.map((a) => (
                      <span
                        key={`add_${a}`}
                        className="ml-1 inline-block rounded bg-emerald-100 px-2 py-0.5 font-semibold text-emerald-800"
                      >
                        + {a}
                      </span>
                    ))}
                    {d.removed?.map((r) => (
                      <span
                        key={`rm_${r}`}
                        className="ml-1 inline-block rounded bg-rose-100 px-2 py-0.5 font-semibold text-rose-800"
                      >
                        - {r}
                      </span>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={confirming || unresolvedAmbiguous}
              onClick={handleConfirm}
              className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {confirming ? "Saving..." : "Confirm & Save Policy"}
            </button>
            {unresolvedAmbiguous && (
              <span className="text-xs font-semibold text-amber-800">
                Select an option for each ambiguous channel before confirming.
              </span>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
