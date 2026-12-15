import { Link } from "react-router-dom";

export function AegisLogo({ subtitle = "GUARD" }) {
  return (
    <Link to="/" className="flex items-center gap-3 group">
      <svg
        width="38"
        height="38"
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="transition-transform group-hover:scale-105"
      >
        <polygon points="20,3 37,20 20,37 3,20" stroke="white" strokeWidth="2.5" />
        <polygon points="20,9 31,20 20,31 9,20" stroke="white" strokeWidth="2" />
        <polygon points="20,14 26,20 20,26 14,20" fill="white" />
      </svg>
      <div className="leading-none">
        <div className="font-display text-lg tracking-[0.18em] text-white">
          AEGIS
        </div>
        <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-white/85">
          {subtitle}
        </div>
      </div>
    </Link>
  );
}

export default function AegisShell({
  subtitle = "GUARD",
  navRight = null,
  subHeader = null,
  children,
}) {
  return (
    <main className="flex min-h-screen items-start justify-center bg-gradient-to-br from-[#5B3DF5] via-[#4F35EA] to-[#4328D6] p-3 sm:p-6 lg:p-8">
      <div className="relative w-full max-w-6xl overflow-hidden rounded-2xl bg-[#F5A609] shadow-[0_30px_70px_rgba(18,8,60,0.45)]">
        {/* Diagonal coral-pink geometric split matching landing page */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              "linear-gradient(155deg, #FF7FB6 0%, #FF8E8E 55%, #FA9D46 100%)",
            clipPath: "polygon(52% 0, 100% 0, 100% 100%, 73% 100%)",
          }}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-30"
          style={{
            background:
              "linear-gradient(125deg, #FBBF24 0%, #E08E00 60%, transparent 60%)",
          }}
        />

        {/* Subtle decorative geometric shapes in background corners */}
        <svg
          aria-hidden="true"
          viewBox="0 0 120 120"
          className="pointer-events-none absolute -bottom-4 -left-4 h-28 w-28 opacity-25"
        >
          <polyline
            points="10,95 38,68 60,86 92,52"
            fill="none"
            stroke="#5B3DF5"
            strokeWidth="12"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>

        <header className="relative z-10 flex flex-wrap items-center justify-between gap-4 border-b border-white/20 px-6 py-5 sm:px-10">
          <AegisLogo subtitle={subtitle} />
          {navRight && (
            <div className="flex flex-wrap items-center gap-3">{navRight}</div>
          )}
        </header>

        {subHeader && (
          <div className="relative z-10 border-b border-white/20 bg-black/5 px-6 py-3 sm:px-10">
            {subHeader}
          </div>
        )}

        <div className="relative z-10 px-6 py-8 sm:px-10 sm:py-10">
          {children}
        </div>
      </div>
    </main>
  );
}
