import { useCallback, useEffect, useState } from "react";
import { parentApi } from "../api";

export default function SharedList({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await parentApi.listShared();
      setItems(data);
    } catch (err) {
      setError(err.message || "Failed to load shared videos");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  return (
    <section className="rounded-2xl bg-white/95 p-6 shadow-lg backdrop-blur">
      <h2 className="font-display text-xl uppercase tracking-wider text-slate-900">
        Shared With You
      </h2>
      <p className="text-xs text-slate-500">
        Videos your child tapped &ldquo;Share with Mom&rdquo; on.
      </p>

      {error && (
        <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="mt-4 h-24 animate-pulse rounded-xl bg-slate-100" />
      ) : items.length === 0 ? (
        <p className="mt-6 text-sm font-medium text-slate-500">
          No shared videos yet.
        </p>
      ) : (
        <ul className="mt-4 divide-y divide-slate-100">
          {items.map((item) => (
            <li key={item.id} className="flex items-center justify-between py-3 text-sm">
              <div>
                <div className="font-bold text-slate-900">
                  {item.video?.title || item.video_id}
                </div>
                <div className="text-xs text-slate-500">
                  {item.video?.channel_title || "Approved Channel"} ·{" "}
                  <span className="font-mono">{item.video_id}</span>
                </div>
              </div>
              <span className="text-xs text-slate-500">
                {new Date(item.created_at).toLocaleString()}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
