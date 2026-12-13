import { useEffect, useRef, useState } from "react";
import api from "@/services/api";
import type { PartySearchItem } from "@/types";
import { Check, ChevronDown, Search, X } from "lucide-react";

interface PartyMultiSelectProps {
  value: number[];
  onChange: (ids: number[]) => void;
}

export default function PartyMultiSelect({ value, onChange }: PartyMultiSelectProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PartySearchItem[]>([]);
  const [chosen, setChosen] = useState<Record<number, PartySearchItem>>({});
  const wrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onClickOutside = (e: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      try {
        const res = await api.get("/parties/search", { params: { q: query || undefined, limit: 20 } });
        if (!cancelled) setResults(res.data);
      } catch {
        if (!cancelled) setResults([]);
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, open]);

  const toggle = (party: PartySearchItem) => {
    setChosen((prev) => ({ ...prev, [party.id]: party }));
    onChange(value.includes(party.id) ? value.filter((id) => id !== party.id) : [...value, party.id]);
  };

  const remove = (id: number) => onChange(value.filter((v) => v !== id));

  return (
    <div className="relative" ref={wrapperRef}>
      <button
        type="button"
        className="input flex items-center justify-between gap-2 text-left min-w-[220px]"
        onClick={() => setOpen((v) => !v)}
      >
        <span className="flex flex-wrap items-center gap-1 min-h-[20px]">
          {value.length === 0 && <span className="text-slate-500 text-sm">All parties</span>}
          {value.map((id) => (
            <span key={id} className="inline-flex items-center gap-1 bg-slate-100 text-slate-700 rounded px-1.5 py-0.5 text-xs">
              {chosen[id]?.name || `Party #${id}`}
              <span
                role="button"
                tabIndex={0}
                className="text-slate-400 hover:text-slate-700"
                onClick={(e) => {
                  e.stopPropagation();
                  remove(id);
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter") remove(id);
                }}
              >
                <X className="w-3 h-3" />
              </span>
            </span>
          ))}
        </span>
        <ChevronDown className="w-4 h-4 text-slate-400 shrink-0" />
      </button>

      {open && (
        <div className="absolute z-30 mt-1 w-72 bg-white border border-slate-200 rounded-md shadow-lg overflow-hidden">
          <div className="relative border-b border-slate-100">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              autoFocus
              className="w-full pl-9 pr-3 py-2 text-sm outline-none"
              placeholder="Search parties..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <ul className="max-h-64 overflow-y-auto">
            {results.length === 0 && <li className="px-3 py-2 text-xs text-slate-400">No parties found.</li>}
            {results.map((party) => {
              const checked = value.includes(party.id);
              return (
                <li key={party.id}>
                  <button
                    type="button"
                    className="w-full text-left px-3 py-2 text-sm hover:bg-slate-50 flex items-center gap-2"
                    onClick={() => toggle(party)}
                  >
                    <span
                      className={
                        "w-4 h-4 rounded border flex items-center justify-center " +
                        (checked ? "bg-accent border-accent text-white" : "border-slate-300")
                      }
                    >
                      {checked && <Check className="w-3 h-3" />}
                    </span>
                    <span className="flex-1">
                      <span className="block font-medium text-slate-800">{party.name}</span>
                      <span className="block text-xs text-slate-500">
                        {[party.city, party.gstin].filter(Boolean).join(" • ")}
                      </span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
          {value.length > 0 && (
            <button type="button" className="w-full border-t border-slate-100 px-3 py-2 text-xs text-slate-500 hover:bg-slate-50" onClick={() => onChange([])}>
              Clear party filter
            </button>
          )}
        </div>
      )}
    </div>
  );
}
