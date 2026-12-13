import type { Period } from "@/types";

const OPTIONS: { value: Period; label: string; title?: string }[] = [
  { value: "today", label: "Today" },
  { value: "week", label: "Week", title: "Weeks start on Monday" },
  { value: "month", label: "Month" },
  { value: "fy", label: "FY", title: "Indian financial year, 1 April to now" },
  { value: "custom", label: "Custom" },
];

interface PeriodSelectorProps {
  period: Period;
  setPeriod: (period: Period) => void;
  from: string;
  setFrom: (value: string) => void;
  to: string;
  setTo: (value: string) => void;
}

export default function PeriodSelector({ period, setPeriod, from, setFrom, to, setTo }: PeriodSelectorProps) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="inline-flex rounded-md border border-slate-200 overflow-hidden bg-white">
        {OPTIONS.map((option) => (
          <button
            key={option.value}
            type="button"
            title={option.title}
            onClick={() => setPeriod(option.value)}
            className={
              "px-3 py-1.5 text-sm font-medium transition " +
              (period === option.value ? "bg-accent text-white" : "text-slate-600 hover:bg-slate-50")
            }
          >
            {option.label}
          </button>
        ))}
      </div>
      {period === "week" && <span className="text-xs text-slate-400">Weeks start Monday</span>}
      {period === "custom" && (
        <div className="flex items-center gap-2 text-sm">
          <input type="date" className="input py-1.5 w-auto" value={from} onChange={(e) => setFrom(e.target.value)} />
          <span className="text-slate-400">to</span>
          <input type="date" className="input py-1.5 w-auto" value={to} onChange={(e) => setTo(e.target.value)} />
        </div>
      )}
    </div>
  );
}
