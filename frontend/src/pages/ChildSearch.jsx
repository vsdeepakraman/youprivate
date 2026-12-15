import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { childApi, clearToken, getToken, savePlayToken } from "../api";
import ChildNav from "../components/ChildNav";
import VideoCard from "../components/VideoCard";

const QUICK_TOPICS = ["science", "space", "math", "animals"];

export default function ChildSearch() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [openingId, setOpeningId] = useState(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!getToken("child")) {
      navigate("/");
    }
  }, [navigate]);

  const runSearch = async (text) => {
    setLoading(true);
    setNotice("");
    try {
      const res = await childApi.search(text);
      setResults(res.results || []);
      setSearched(true);
      if ((res.results || []).length === 0) {
        setNotice(res.message || "No videos found.");
      }
    } catch (err) {
      if (err.status === 403 && err.message === "SCREEN_TIME_EXPIRED") {
        clearToken("child");
        navigate("/child/locked", { replace: true });
        return;
      }
      setNotice("Could not search right now.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    runSearch(query);
  };

  const handleSelectVideo = async (video) => {
    setOpeningId(video.video_id);
    setNotice("");
    try {
      const res = await childApi.requestPlayToken(video.video_id);
      if (res.allowed && res.play_token) {
        savePlayToken(video.video_id, res.play_token);
        navigate(`/child/watch/${encodeURIComponent(video.video_id)}`, {
          state: { playToken: res.play_token, video: res.video || video },
        });
      } else {
        setNotice(res.message || "Not available");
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
      <h1 className="font-display text-4xl uppercase tracking-wider text-white drop-shadow-sm">
        Find Videos
      </h1>
      <p className="font-sans text-sm font-medium text-white/90">
        Every search result is checked against your family rules first
      </p>

      <form onSubmit={handleSubmit} className="mt-5 flex flex-col gap-3 sm:flex-row">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search science, space, math..."
          className="flex-1 rounded-xl border-2 border-white/80 bg-white px-5 py-3.5 font-sans text-base font-medium shadow focus:border-[#5B3DF5] focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="rounded-xl bg-[#5B3DF5] px-8 py-3.5 font-display text-base uppercase tracking-wider text-white shadow-lg hover:bg-[#4929E4] disabled:opacity-60"
        >
          {loading ? "Searching..." : "Search"}
        </button>
      </form>

      <div className="mt-4 flex flex-wrap gap-2.5">
        {QUICK_TOPICS.map((topic) => (
          <button
            key={topic}
            type="button"
            onClick={() => {
              setQuery(topic);
              runSearch(topic);
            }}
            className="rounded-full bg-white/95 px-5 py-2 font-sans text-sm font-bold capitalize text-[#5B3DF5] shadow hover:bg-white"
          >
            {topic}
          </button>
        ))}
      </div>

      {notice && (
        <div className="mt-6 rounded-2xl bg-white/95 px-5 py-4 font-sans text-base font-bold text-slate-800 shadow">
          {notice}
        </div>
      )}

      {results.length > 0 && (
        <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {results.map((video) => (
            <VideoCard
              key={video.video_id}
              video={video}
              busy={openingId === video.video_id}
              onSelect={handleSelectVideo}
            />
          ))}
        </div>
      )}

      {!searched && results.length === 0 && (
        <p className="mt-8 font-sans text-sm font-semibold text-white/90">
          Tap a topic or type what you want to learn about.
        </p>
      )}
    </ChildNav>
  );
}
