import { useEffect, useState } from "react";
import { parentApi } from "../api";

const toCsv = (arr) => (arr || []).join(", ");
const fromCsv = (str) =>
  str
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

export default function PolicyEditor({ policyData, onPolicySaved }) {
  const [form, setForm] = useState({
    blocked_keywords: "",
    preferred_topics: "",
    blocked_channels: "",
    allowed_channels: "",
    blocked_categories: "",
    blocked_videos: "",
    approved_videos: "",
    child_age_limit: 8,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    if (!policyData?.policy) return;
    const p = policyData.policy;
    setForm({
      blocked_keywords: toCsv(p.blocked_keywords),
      preferred_topics: toCsv(p.preferred_topics),
      blocked_channels: toCsv(p.blocked_channels),
      allowed_channels: toCsv(p.allowed_channels),
      blocked_categories: toCsv(p.blocked_categories),
      blocked_videos: toCsv(p.blocked_videos),
      approved_videos: toCsv(p.approved_videos),
      child_age_limit: p.child_age_limit ?? 8,
    });
  }, [policyData]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSavedMsg("");
    try {
      const payload = {
        blocked_keywords: fromCsv(form.blocked_keywords),
        preferred_topics: fromCsv(form.preferred_topics),
        blocked_channels: fromCsv(form.blocked_channels),
        allowed_channels: fromCsv(form.allowed_channels),
        blocked_categories: fromCsv(form.blocked_categories),
        blocked_videos: fromCsv(form.blocked_videos),
        approved_videos: fromCsv(form.approved_videos),
        child_age_limit: Number(form.child_age_limit) || 8,
      };
      const updated = await parentApi.updatePolicy(payload);
      const refreshed = await parentApi.refreshFeed();
      setSavedMsg(
        `Saved policy v${updated.version} and updated Kiddo's Corner (${refreshed.allowed_count} allowed, ${refreshed.blocked_count} blocked).`
      );
      onPolicySaved(updated);
    } catch (err) {
      setError(err.message || "Failed to save policy");
    } finally {
      setSaving(false);
    }
  };

  const renderField = (key, label, hint) => (
    <div>
      <label className="block text-sm font-bold text-slate-700">{label}</label>
      <input
        type="text"
        value={form[key]}
        onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
        placeholder={hint}
        className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
      />
    </div>
  );

  return (
    <section className="rounded-2xl bg-white/95 p-6 shadow-lg backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-display text-xl uppercase tracking-wider text-slate-900">
            Policy Rules
          </h2>
          <p className="text-xs text-slate-500">
            Comma-separated values. Every save creates a new immutable policy version.
          </p>
        </div>
        {policyData && (
          <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-bold text-indigo-700">
            Current: v{policyData.version}
          </span>
        )}
      </div>

      <form onSubmit={handleSubmit} className="mt-4 grid gap-4 sm:grid-cols-2">
        {renderField("blocked_keywords", "Blocked Keywords", "prank, scary, gore")}
        {renderField("preferred_topics", "Preferred Topics", "science, space, math, animals")}
        {renderField("blocked_channels", "Blocked Channel IDs", "UC_PRANK_BRO")}
        {renderField("allowed_channels", "Allowed Channel IDs", "UC_KIDS_SCIENCE")}
        {renderField("blocked_categories", "Blocked Category IDs", "20")}
        <div>
          <label className="block text-sm font-bold text-slate-700">
            Child Age Limit
          </label>
          <input
            type="number"
            min={1}
            max={17}
            value={form.child_age_limit}
            onChange={(e) =>
              setForm((f) => ({ ...f, child_age_limit: e.target.value }))
            }
            className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        {renderField("blocked_videos", "Blocked Video IDs", "DEMO_BLOCK_01")}
        {renderField("approved_videos", "Approved Video IDs", "DEMO_ASK_01")}

        <div className="sm:col-span-2 flex flex-wrap items-center gap-3 pt-2">
          <button
            type="submit"
            disabled={saving}
            className="rounded-xl bg-[#5B3DF5] px-5 py-2.5 font-display text-sm uppercase tracking-wider text-white shadow hover:bg-[#4929E4] disabled:opacity-60"
          >
            {saving ? "Saving..." : "Save New Policy Version"}
          </button>
          {savedMsg && (
            <span className="text-sm font-semibold text-emerald-700">{savedMsg}</span>
          )}
          {error && (
            <span className="text-sm font-semibold text-rose-700">{error}</span>
          )}
        </div>
      </form>
    </section>
  );
}
