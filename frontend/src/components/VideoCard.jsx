export default function VideoCard({ video, onSelect, busy = false }) {
  return (
    <button
      type="button"
      disabled={busy}
      onClick={() => onSelect(video)}
      className="group flex flex-col overflow-hidden rounded-2xl border-2 border-white/80 bg-white/95 text-left shadow-lg transition hover:-translate-y-0.5 hover:border-[#5B3DF5] hover:shadow-xl active:scale-[0.99] disabled:opacity-60"
    >
      <div className="relative aspect-video w-full bg-slate-200">
        {video.thumbnail_url ? (
          <img
            src={video.thumbnail_url}
            alt={video.title}
            className="h-full w-full object-cover"
            onError={(e) => {
              e.currentTarget.style.display = "none";
            }}
          />
        ) : null}
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-slate-900/10 group-hover:bg-slate-900/20">
          <span className="flex h-14 w-14 items-center justify-center rounded-full bg-[#5B3DF5]/95 text-xl font-bold text-white shadow-lg">
            ▶
          </span>
        </div>
      </div>
      <div className="flex flex-1 flex-col justify-between gap-2 p-4">
        <h3 className="line-clamp-2 font-sans text-base font-bold tracking-normal text-slate-900">
          {video.title}
        </h3>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-sans text-xs font-semibold text-slate-500">
            {video.channel_title || "Approved Channel"}
          </span>
          {video.tags?.length > 0 && (
            <span className="rounded-full bg-indigo-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-[#5B3DF5]">
              {video.tags[0]}
            </span>
          )}
        </div>
      </div>
    </button>
  );
}
