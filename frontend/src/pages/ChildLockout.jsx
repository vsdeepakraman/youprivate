import { useNavigate } from "react-router-dom";
import AegisShell from "../components/AegisShell";

export default function ChildLockout() {
  const navigate = useNavigate();

  return (
    <AegisShell subtitle="SCREEN TIME LOCKED">
      <div className="mx-auto max-w-lg py-6">
        <div className="rounded-2xl bg-white/95 p-10 text-center shadow-2xl backdrop-blur">
          <div className="mx-auto mb-5 flex h-20 w-20 items-center justify-center rounded-full bg-[#F5A609] text-4xl shadow-lg">
            ⏳
          </div>
          <h1 className="font-display text-4xl uppercase tracking-wider text-slate-900">
            Screen Time&apos;s Up!
          </h1>
          <p className="mt-3 font-sans text-base font-medium text-slate-600">
            Great job watching! Please hand the phone back to your parent or Mom
            now.
          </p>

          <div className="mt-6 rounded-xl border border-indigo-100 bg-indigo-50 p-4 font-sans text-xs font-semibold text-indigo-900">
            Kiddo&apos;s Corner is locked until a parent signs in with their
            password.
          </div>

          <button
            type="button"
            onClick={() => navigate("/parent/login?locked=1")}
            className="mt-7 w-full rounded-xl bg-[#5B3DF5] px-6 py-4 font-display text-lg uppercase tracking-wider text-white shadow-lg transition hover:bg-[#4929E4]"
          >
            Parent / Mom Unlock
          </button>
        </div>
      </div>
    </AegisShell>
  );
}
