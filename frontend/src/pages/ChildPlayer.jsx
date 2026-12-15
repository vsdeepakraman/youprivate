import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { childApi, clearToken, getPlayToken, getToken, savePlayToken } from "../api";
import ChildNav from "../components/ChildNav";
import VideoCard from "../components/VideoCard";

let ytApiPromise = null;

function loadYouTubeIframeApi() {
  if (window.YT && window.YT.Player) {
    return Promise.resolve(window.YT);
  }
  if (ytApiPromise) {
    return ytApiPromise;
  }
  ytApiPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector(
      'script[src="https://www.youtube.com/iframe_api"]'
    );
    const timeoutId = setTimeout(() => {
      reject(new Error("YouTube IFrame API load timed out"));
    }, 6000);

    const prevCallback = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = () => {
      clearTimeout(timeoutId);
      if (typeof prevCallback === "function") prevCallback();
      resolve(window.YT);
    };

    if (!existing) {
      const script = document.createElement("script");
      script.src = "https://www.youtube.com/iframe_api";
      script.async = true;
      script.onerror = () => {
        clearTimeout(timeoutId);
        reject(new Error("Could not load YouTube IFrame API"));
      };
      document.head.appendChild(script);
    }
  });
  return ytApiPromise;
}

export default function ChildPlayer() {
  const { videoId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();

  const playerHostRef = useRef(null);
  const playerInstanceRef = useRef(null);

  const [verifyState, setVerifyState] = useState("checking");
  const [video, setVideo] = useState(location.state?.video || null);
  const [upNext, setUpNext] = useState([]);
  const [ended, setEnded] = useState(false);
  const [playerError, setPlayerError] = useState(false);
  const [sharedMsg, setSharedMsg] = useState("");
  const [shareBusy, setShareBusy] = useState(false);
  const [upNextNotice, setUpNextNotice] = useState("");

  useEffect(() => {
    if (!getToken("child")) {
      navigate("/");
      return;
    }

    let cancelled = false;
    const token = location.state?.playToken || getPlayToken(videoId);

    setVerifyState("checking");
    setEnded(false);
    setPlayerError(false);
    setSharedMsg("");
    setUpNextNotice("");

    if (!token) {
      setVerifyState("denied");
      return;
    }

    childApi
      .verifyPlayToken(videoId, token)
      .then((res) => {
        if (cancelled) return;
        setVideo(res.video || { video_id: videoId, title: "Approved Video" });
        setVerifyState("valid");
      })
      .catch((err) => {
        if (!cancelled) {
          if (err.status === 403 && err.message === "SCREEN_TIME_EXPIRED") {
            clearToken("child");
            navigate("/child/locked", { replace: true });
            return;
          }
          setVerifyState("denied");
        }
      });

    childApi
      .upNext(videoId)
      .then((items) => {
        if (!cancelled) setUpNext(items || []);
      })
      .catch(() => {
        if (!cancelled) setUpNext([]);
      });

    return () => {
      cancelled = true;
    };
  }, [videoId, location.state, navigate]);

  useEffect(() => {
    if (verifyState !== "valid" || !playerHostRef.current) {
      return;
    }

    let destroyed = false;
    playerHostRef.current.innerHTML = "";
    const mountEl = document.createElement("div");
    mountEl.className = "h-full w-full";
    playerHostRef.current.appendChild(mountEl);

    loadYouTubeIframeApi()
      .then((YT) => {
        if (destroyed || !mountEl) return;
        playerInstanceRef.current = new YT.Player(mountEl, {
          host: "https://www.youtube-nocookie.com",
          videoId,
          width: "100%",
          height: "100%",
          playerVars: {
            rel: 0,
            fs: 0,
            iv_load_policy: 3,
            modestbranding: 1,
            playsinline: 1,
            origin: window.location.origin,
          },
          events: {
            onStateChange: (event) => {
              if (event.data === YT.PlayerState.ENDED) {
                setEnded(true);
              } else if (event.data === YT.PlayerState.PLAYING) {
                setEnded(false);
              }
            },
            onError: () => {
              setPlayerError(true);
            },
          },
        });
      })
      .catch(() => {
        if (!destroyed) setPlayerError(true);
      });

    return () => {
      destroyed = true;
      if (playerInstanceRef.current?.destroy) {
        try {
          playerInstanceRef.current.destroy();
        } catch {
          // ignore cleanup error
        }
      }
      playerInstanceRef.current = null;
    };
  }, [verifyState, videoId]);

  const handleShare = async () => {
    setShareBusy(true);
    try {
      const res = await childApi.shareVideo(videoId);
      setSharedMsg(res.message || "Shared with Mom!");
    } catch {
      setSharedMsg("Could not share right now.");
    } finally {
      setShareBusy(false);
    }
  };

  const handleReplay = () => {
    setEnded(false);
    if (playerInstanceRef.current?.seekTo && playerInstanceRef.current?.playVideo) {
      playerInstanceRef.current.seekTo(0, true);
      playerInstanceRef.current.playVideo();
    }
  };

  const handleSelectUpNext = async (item) => {
    setUpNextNotice("");
    try {
      const res = await childApi.requestPlayToken(item.video_id);
      if (res.allowed && res.play_token) {
        savePlayToken(item.video_id, res.play_token);
        navigate(`/child/watch/${encodeURIComponent(item.video_id)}`, {
          state: { playToken: res.play_token, video: res.video || item },
        });
      } else {
        setUpNextNotice(res.message || "Not available");
      }
    } catch {
      setUpNextNotice("Not available");
    }
  };

  if (verifyState === "checking") {
    return (
      <ChildNav>
        <div className="rounded-2xl bg-white/95 p-12 text-center shadow-xl">
          <p className="font-display text-2xl uppercase tracking-wider text-slate-800">
            Checking video pass...
          </p>
        </div>
      </ChildNav>
    );
  }

  if (verifyState === "denied") {
    return (
      <ChildNav>
        <div className="mx-auto max-w-xl rounded-2xl bg-white/95 p-10 text-center shadow-2xl">
          <h1 className="font-display text-3xl uppercase tracking-wider text-slate-900">
            Not Available
          </h1>
          <p className="mt-2 font-sans text-base text-slate-600">
            Please pick an approved video from your shelf.
          </p>
          <button
            type="button"
            onClick={() => navigate("/child")}
            className="mt-6 rounded-xl bg-[#5B3DF5] px-8 py-3.5 font-display text-base uppercase tracking-wider text-white shadow hover:bg-[#4929E4]"
          >
            Back to Videos
          </button>
        </div>
      </ChildNav>
    );
  }

  return (
    <ChildNav>
      <div className="grid gap-8 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <div className="relative aspect-video w-full overflow-hidden rounded-2xl bg-slate-900 shadow-2xl">
            {!playerError && (
              <div ref={playerHostRef} className="h-full w-full" />
            )}

            {playerError && (
              <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-slate-900 p-6 text-center text-white">
                <p className="font-display text-3xl uppercase tracking-wider">
                  Video Unavailable
                </p>
                <p className="mt-2 max-w-md font-sans text-sm text-slate-300">
                  This video couldn&apos;t play right now. Try picking another
                  video from your shelf!
                </p>
                <button
                  type="button"
                  onClick={() => navigate("/child")}
                  className="mt-6 rounded-xl bg-[#5B3DF5] px-7 py-3 font-display text-base uppercase tracking-wider text-white hover:bg-[#4929E4]"
                >
                  Back to Videos
                </button>
              </div>
            )}

            {ended && !playerError && (
              <div className="absolute inset-0 z-30 flex flex-col items-center justify-center bg-slate-950/95 p-6 text-center text-white">
                <p className="font-display text-4xl uppercase tracking-wider">
                  All Done!
                </p>
                <p className="mt-2 font-sans text-base text-slate-300">
                  Want to watch again or pick another safe video?
                </p>
                <div className="mt-6 flex flex-wrap justify-center gap-4">
                  <button
                    type="button"
                    onClick={handleReplay}
                    className="rounded-xl bg-[#5B3DF5] px-7 py-3 font-display text-base uppercase tracking-wider text-white hover:bg-[#4929E4]"
                  >
                    Watch Again
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/child")}
                    className="rounded-xl bg-white px-7 py-3 font-display text-base uppercase tracking-wider text-slate-900 hover:bg-slate-100"
                  >
                    Back to Shelf
                  </button>
                </div>
              </div>
            )}
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-white/95 p-5 shadow-lg">
            <div>
              <h1 className="font-sans text-xl font-extrabold tracking-normal text-slate-900">
                {video?.title || "Approved Video"}
              </h1>
              <p className="mt-1 font-sans text-sm font-semibold text-slate-500">
                {video?.channel_title || "Approved Channel"}
              </p>
            </div>

            <button
              type="button"
              disabled={shareBusy || sharedMsg === "Shared with Mom!"}
              onClick={handleShare}
              className="rounded-xl bg-[#5B3DF5] px-6 py-3 font-display text-sm uppercase tracking-wider text-white shadow hover:bg-[#4929E4] disabled:bg-emerald-600"
            >
              {sharedMsg || (shareBusy ? "Sharing..." : "Share with Mom")}
            </button>
          </div>
        </div>

        <aside>
          <h2 className="font-display text-2xl uppercase tracking-wider text-white drop-shadow-sm">
            Up Next
          </h2>
          {upNextNotice && (
            <div className="mt-3 rounded-xl bg-white/95 px-4 py-3 text-sm font-bold text-amber-900 shadow">
              {upNextNotice}
            </div>
          )}
          <div className="mt-4 grid gap-4">
            {upNext.length === 0 ? (
              <div className="rounded-2xl bg-white/95 p-5 font-sans text-sm font-medium text-slate-600 shadow">
                No more videos in Up Next right now.
              </div>
            ) : (
              upNext.map((item) => (
                <VideoCard
                  key={item.video_id}
                  video={item}
                  onSelect={handleSelectUpNext}
                />
              ))
            )}
          </div>
        </aside>
      </div>
    </ChildNav>
  );
}
