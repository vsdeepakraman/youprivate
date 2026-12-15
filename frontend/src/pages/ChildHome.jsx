import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { childApi, clearToken, getToken, savePlayToken } from "../api";
import ChildNav from "../components/ChildNav";
import VideoCard from "../components/VideoCard";

export default function ChildHome() {
  const navigate = useNavigate();
  const [videos, setVideos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [openingId, setOpeningId] = useState(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const loadFeed = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const items = await childApi.getFeed();
      setVideos(items);
    } catch (err) {
      if (err.status === 403 && err.message === "SCREEN_TIME_EXPIRED") {
        clearToken("child");
        navigate("/child/locked", { replace: true });
        return;
      }
      if (err.status === 401 || err.status === 403) {
        navigate("/");
        return;
      }
      setError("Could not load your videos right now.");
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    if (!getToken("child")) {
      navigate("/");
      return;
    }
    loadFeed();
    const onFocus = () => loadFeed();
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [loadFeed, navigate]);

  const handleSelectVideo = async (video) => {
    setOpeningId(video.video_id);
    setNotice("");
    setError("");
    try {
      const res = await childApi.requestPlayToken(video.video_id);
      if (res.allowed && res.play_token) {
        savePlayToken(video.video_id, res.play_token);
        navigate(`/child/watch/${encodeURIComponent(video.video_id)}`, {
          state: { playToken: res.play_token, video: res.video || video },
        });
      } else {
        setNotice(res.message || "Not available");
        loadFeed();
      }
    } catch (err) {
      if (err.status === 403 && err.message === "SCREEN_TIME_EXPIRED") {
        clearToken("child");
        navigate("/child/locked", { replace: true });
        return;
      }
      setNotice("Not available");
    } finally {
      setOpeningId(null);
    }
  };

  return (
    <ChildNav>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-4xl uppercase tracking-wider text-white drop-shadow-sm">
            Your Videos
          </h1>
          <p className="font-sans text-sm font-medium text-white/90">
            Parent-approved videos ready to watch
          </p>
        </div>
        <button
          type="button"
          onClick={loadFeed}
          className="rounded-md bg-white px-5 py-2.5 font-display text-sm uppercase tracking-wider text-[#5B3DF5] shadow hover:bg-slate-50"
        >
          Refresh
        </button>
      </div>

      {notice && (
        <div className="mb-6 rounded-2xl bg-white/95 px-5 py-4 text-base font-bold text-amber-900 shadow">
          {notice}
        </div>
      )}

      {error && (
        <div className="mb-6 rounded-2xl bg-rose-900/90 px-5 py-4 text-base font-bold text-white shadow">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-64 animate-pulse rounded-2xl bg-white/60"
            />
          ))}
        </div>
      ) : videos.length === 0 ? (
        <div className="rounded-2xl bg-white/95 p-12 text-center shadow-xl">
          <p className="font-display text-2xl uppercase tracking-wider text-slate-800">
            No videos on your shelf yet!
          </p>
          <p className="mt-2 font-sans text-sm text-slate-600">
            Ask your parent to refresh your approved videos, or try Search.
          </p>
        </div>
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {videos.map((video) => (
            <VideoCard
              key={video.video_id}
              video={video}
              busy={openingId === video.video_id}
              onSelect={handleSelectVideo}
            />
          ))}
        </div>
      )}
    </ChildNav>
  );
}
