import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api from "@/services/api";
import type { Party, PartyNumbers, Period } from "@/types";
import { formatPartyAddress } from "@/lib/parties";
import { toast } from "sonner";
import { Loader2, Pencil, ArrowLeft, FilePlus2, Power, Trash2 } from "lucide-react";
import PartyForm from "@/components/PartyForm";
import PeriodSelector from "@/components/PeriodSelector";
import SummaryCards from "@/components/SummaryCards";

const STATUS_ORDER = ["Booked", "Dispatched", "In Transit", "Out for Delivery", "Delivered", "Delivery Exception"];

function todayStr() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export default function PartyDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [party, setParty] = useState<Party | null>(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [period, setPeriod] = useState<Period>("month");
  const [from, setFrom] = useState(todayStr());
  const [to, setTo] = useState(todayStr());
  const [numbers, setNumbers] = useState<PartyNumbers | null>(null);
  const [numbersError, setNumbersError] = useState("");

  const loadParty = async () => {
    try {
      const res = await api.get(`/parties/${id}`);
      setParty(res.data);
    } catch (e: any) {
      toast.error(e.response?.data?.detail || "Failed to load party");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadParty();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => {
    let cancelled = false;
    const params: Record<string, string> = { period };
    if (period === "custom") {
      params.from = from;
      params.to = to;
    }
    api
      .get(`/parties/${id}/numbers`, { params })
      .then((res) => {
        if (!cancelled) {
          setNumbers(res.data);
          setNumbersError("");
        }
      })
      .catch((e: any) => {
        if (!cancelled) setNumbersError(e.response?.data?.detail || "Failed to load party numbers");
      });
    return () => {
      cancelled = true;
    };
  }, [id, period, from, to]);

  const toggleActive = async () => {
    if (!party) return;
    try {
      const res = await api.post(`/parties/${party.id}/${party.is_active ? "deactivate" : "activate"}`);
      setParty(res.data);
      toast.success(res.data.is_active ? "Party activated" : "Party deactivated");
    } catch (e: any) {
      toast.error(e.response?.data?.detail || "Action failed");
    }
  };

  const removeParty = async () => {
    if (!party) return;
    if (!window.confirm(`Delete party "${party.name}"? This is only allowed when it has no LRs.`)) return;
    try {
      await api.delete(`/parties/${party.id}`);
      toast.success("Party deleted");
      navigate("/parties");
    } catch (e: any) {
      toast.error(e.response?.data?.detail || "Delete failed");
    }
  };

  if (loading) return <div className="h-64 flex items-center justify-center"><Loader2 className="w-8 h-8 animate-spin text-accent" /></div>;
  if (!party) return <div className="text-center py-10">Party not found.</div>;

  return (
    <div className="max-w-4xl mx-auto space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <Link to="/parties" className="text-sm text-slate-500 hover:text-slate-800 inline-flex items-center gap-1">
            <ArrowLeft className="w-4 h-4" /> Back to parties
          </Link>
          <h1 className="text-2xl font-bold text-slate-900 mt-1">{party.name}</h1>
          <p className="text-slate-500 text-sm">
            {party.is_active ? "Active" : "Inactive"} • {party.role_hint === "both" ? "Consignor or consignee" : party.role_hint}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn-secondary" onClick={() => navigate(`/create?party_id=${party.id}&role=consignor`)}>
            <FilePlus2 className="w-4 h-4 mr-2" /> Create LR as consignor
          </button>
          <button className="btn-secondary" onClick={() => navigate(`/create?party_id=${party.id}&role=consignee`)}>
            <FilePlus2 className="w-4 h-4 mr-2" /> Create LR as consignee
          </button>
        </div>
      </div>

      <div className="card">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-slate-800">Party details</h2>
          <button className="btn-secondary" onClick={() => setEditing((v) => !v)}>
            <Pencil className="w-4 h-4 mr-2" /> {editing ? "Close" : "Edit"}
          </button>
        </div>

        {editing ? (
          <PartyForm
            initial={party}
            onCancel={() => setEditing(false)}
            onSaved={(updated) => {
              setParty(updated);
              setEditing(false);
              toast.success("Party updated. Existing LRs keep their saved details.");
            }}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            <Detail label="Address" value={formatPartyAddress(party)} />
            <Detail label="Phone" value={party.phone || "—"} />
            <Detail label="GSTIN" value={party.gstin || "—"} mono />
            <Detail label="Email" value={party.email || "—"} />
            <Detail label="City" value={party.city || "—"} />
            <Detail label="State" value={party.state || "—"} />
            {party.notes && <Detail label="Notes" value={party.notes} />}
          </div>
        )}

        <div className="flex flex-wrap gap-2 mt-4 pt-4 border-t border-slate-100">
          <button className="btn-secondary" onClick={toggleActive}>
            <Power className="w-4 h-4 mr-2" /> {party.is_active ? "Deactivate" : "Activate"}
          </button>
          <button className="btn-danger" onClick={removeParty}>
            <Trash2 className="w-4 h-4 mr-2" /> Delete
          </button>
          <p className="text-xs text-slate-400 self-center">Deactivate if the party has LRs; delete only when it has none.</p>
        </div>
      </div>

      <div className="card space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-800">Party-wise numbers</h2>
            <p className="text-xs text-slate-500">{numbers?.date_range_label || "Loading..."}</p>
          </div>
          <PeriodSelector period={period} setPeriod={setPeriod} from={from} setFrom={setFrom} to={to} setTo={setTo} />
        </div>

        {numbersError && <p className="text-sm text-red-600">{numbersError}</p>}

        {numbers && (
          <>
            <SummaryCards
              cards={[
                { label: "Total LRs", value: numbers.total },
                { label: "As consignor", value: numbers.as_consignor },
                { label: "As consignee", value: numbers.as_consignee },
                { label: "Freight", value: `₹${numbers.total_freight.toLocaleString("en-IN")}` },
                { label: "Packages", value: numbers.total_packages },
                { label: "Weight (kg)", value: numbers.total_weight.toLocaleString("en-IN") },
              ]}
            />
            <div className="flex flex-wrap gap-2">
              {STATUS_ORDER.map((status) => (
                <span key={status} className="px-2 py-1 rounded bg-slate-50 border border-slate-200 text-xs text-slate-600">
                  {status}: <strong>{numbers.status_counts[status] || 0}</strong>
                </span>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function Detail({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div>
      <div className="text-xs text-slate-500 uppercase">{label}</div>
      <div className={"text-slate-800 " + (mono ? "font-mono" : "")}>{value}</div>
    </div>
  );
}
