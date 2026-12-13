import { useEffect, useRef, useState } from "react";
import { useFormContext } from "react-hook-form";
import api from "@/services/api";
import type { Party, PartySearchItem } from "@/types";
import { formatPartyAddress } from "@/lib/parties";
import { Plus, Search, X, Link2 } from "lucide-react";
import PartyForm from "@/components/PartyForm";

interface PartyComboboxProps {
  prefix: "consignor" | "consignee";
  label: string;
}

export default function PartyCombobox({ prefix, label }: PartyComboboxProps) {
  const { watch, setValue, register, formState } = useFormContext();
  const nameField = register(`${prefix}_name`);
  const nameValue: string = watch(`${prefix}_name`) || "";
  const gstinValue: string = watch(`${prefix}_gstin`) || "";
  const partyId: number | null = watch(`${prefix}_party_id`) ?? null;

  const [query, setQuery] = useState(nameValue);
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState<PartySearchItem[]>([]);
  const [gstinMatches, setGstinMatches] = useState<PartySearchItem[]>([]);
  const [active, setActive] = useState(-1);
  const [showCreate, setShowCreate] = useState(false);
  const [loading, setLoading] = useState(false);
  const wrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setQuery(nameValue);
  }, [nameValue]);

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
      setLoading(true);
      try {
        const res = await api.get("/parties/search", {
          params: { q: query || undefined, role: prefix, limit: 10 },
        });
        if (!cancelled) {
          setResults(res.data);
          setActive(res.data.length ? 0 : -1);
        }
      } catch {
        if (!cancelled) setResults([]);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, open, prefix]);

  useEffect(() => {
    const value = (gstinValue || "").trim().toUpperCase();
    if (value.length !== 15) {
      setGstinMatches([]);
      return;
    }
    let cancelled = false;
    api
      .get("/parties/search", { params: { q: value, role: prefix, limit: 5 } })
      .then((res) => {
        if (!cancelled) {
          setGstinMatches((res.data as PartySearchItem[]).filter((p) => p.gstin === value && p.id !== partyId));
        }
      })
      .catch(() => {
        if (!cancelled) setGstinMatches([]);
      });
    return () => {
      cancelled = true;
    };
  }, [gstinValue, partyId, prefix]);

  const applyParty = (party: Party) => {
    const opts = { shouldValidate: true, shouldDirty: true } as const;
    setValue(`${prefix}_name`, party.name, opts);
    setValue(`${prefix}_address`, formatPartyAddress(party), opts);
    setValue(`${prefix}_phone`, party.phone || "", opts);
    setValue(`${prefix}_gstin`, party.gstin || "", opts);
    setValue(`${prefix}_party_id`, party.id, opts);
    setQuery(party.name);
    setOpen(false);
    setActive(-1);
  };

  const selectResult = async (item: PartySearchItem) => {
    try {
      const res = await api.get(`/parties/${item.id}`);
      applyParty(res.data);
    } catch {
      applyParty({
        ...item,
        company_id: 0,
        address_line_1: "",
        address_line_2: null,
        address_line_3: null,
        pincode: null,
        email: null,
        notes: null,
        created_by_id: null,
        created_at: "",
        updated_at: "",
      });
    }
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!open && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      setOpen(true);
      return;
    }
    if (!open) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => Math.min(i + 1, results.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (active >= 0 && results[active]) selectResult(results[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  const exactGstinMatch = gstinMatches[0];

  return (
    <div className="space-y-1 md:col-span-2" ref={wrapperRef}>
      <label className="label">{label} Name</label>
      <div className="relative">
        <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
        <input
          {...nameField}
          className="input pl-9 pr-9"
          placeholder={`Search saved ${prefix}s by name, GSTIN, phone or city...`}
          value={query}
          role="combobox"
          aria-expanded={open}
          aria-autocomplete="list"
          onChange={(e) => {
            nameField.onChange(e);
            setQuery(e.target.value);
            setValue(`${prefix}_name`, e.target.value, { shouldValidate: true, shouldDirty: true });
            setValue(`${prefix}_party_id`, null);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
        />
        {partyId && (
          <button
            type="button"
            title="Stop using saved party (fields stay editable)"
            className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
            onClick={() => setValue(`${prefix}_party_id`, null, { shouldDirty: true })}
          >
            <X className="w-4 h-4" />
          </button>
        )}

        {open && (
          <div className="absolute z-30 mt-1 w-full bg-white border border-slate-200 rounded-md shadow-lg overflow-hidden">
            {loading && <div className="px-3 py-2 text-xs text-slate-400">Searching...</div>}
            {!loading && results.length === 0 && (
              <div className="px-3 py-2 text-xs text-slate-400">No saved parties match.</div>
            )}
            <ul role="listbox" className="max-h-64 overflow-y-auto">
              {results.map((p, idx) => (
                <li key={p.id}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={idx === active}
                    className={"w-full text-left px-3 py-2 text-sm " + (idx === active ? "bg-slate-100" : "hover:bg-slate-50")}
                    onMouseEnter={() => setActive(idx)}
                    onClick={() => selectResult(p)}
                  >
                    <div className="font-medium text-slate-800">{p.name}</div>
                    <div className="text-xs text-slate-500">
                      {[p.city, p.state].filter(Boolean).join(", ")}
                      {p.gstin ? ` • ${p.gstin}` : ""}
                      {p.phone ? ` • ${p.phone}` : ""}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
            <button
              type="button"
              className="w-full text-left px-3 py-2 text-sm text-accent font-medium border-t border-slate-100 hover:bg-slate-50 flex items-center gap-2"
              onClick={() => {
                setOpen(false);
                setShowCreate(true);
              }}
            >
              <Plus className="w-4 h-4" /> Add new party
            </button>
          </div>
        )}
      </div>

      {(formState.errors as any)[`${prefix}_name`] && (
        <p className="text-xs text-red-600">{String((formState.errors as any)[`${prefix}_name`]?.message)}</p>
      )}

      {partyId && (
        <p className="text-xs text-accent flex items-center gap-1">
          <Link2 className="w-3 h-3" /> Using saved party #{partyId}. Edits here only affect this LR.
        </p>
      )}

      {exactGstinMatch && (
        <div className="flex flex-wrap items-center gap-2 text-xs bg-amber-50 border border-amber-200 text-amber-800 rounded px-2 py-1.5">
          <span>This GSTIN matches saved party “{exactGstinMatch.name}”.</span>
          <button type="button" className="font-semibold underline" onClick={() => selectResult(exactGstinMatch)}>
            Use saved party
          </button>
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-start justify-center overflow-y-auto p-4">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-3xl my-8 p-5">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-semibold text-slate-800">Add new party</h3>
              <button type="button" className="text-slate-400 hover:text-slate-700" onClick={() => setShowCreate(false)}>
                <X className="w-5 h-5" />
              </button>
            </div>
            <PartyForm
              initial={{ name: query }}
              defaultRole={prefix}
              submitLabel="Save & Use Party"
              onCancel={() => setShowCreate(false)}
              onSaved={(party) => {
                setShowCreate(false);
                applyParty(party);
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
