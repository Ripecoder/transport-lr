import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "@/services/api";
import type { LorryReceiptListItem, Period, Summary } from "@/types";
import { Search, Plus, Loader2, Barcode, Download } from "lucide-react";
import { toast } from "sonner";
import PeriodSelector from "@/components/PeriodSelector";
import PartyMultiSelect from "@/components/PartyMultiSelect";
import SummaryCards from "@/components/SummaryCards";
import { useAuth } from "@/context/AuthContext";

const PAYMENT_MODE_LABELS: Record<string, string> = {
  PAID: "Paid",
  TO_PAY: "To Pay",
  TBB: "To Be Billed",
};

const STATUS_COLORS: Record<string, string> = {
  Booked: "bg-blue-50 text-blue-700",
  Dispatched: "bg-amber-50 text-amber-700",
  "In Transit": "bg-indigo-50 text-indigo-700",
  "Out for Delivery": "bg-purple-50 text-purple-700",
  Delivered: "bg-green-50 text-green-700",
  "Delivery Exception": "bg-red-50 text-red-700",
};

function todayStr() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export default function Dashboard() {
  const { trial } = useAuth();
  const blocked = !!trial?.is_blocked;
  const [summary, setSummary] = useState<Summary | null>(null);
  const [lrs, setLrs] = useState<LorryReceiptListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState("");
  const [total, setTotal] = useState(0);
  const [period, setPeriod] = useState<Period>("month");
  const [from, setFrom] = useState(todayStr());
  const [to, setTo] = useState(todayStr());
  const [partyIds, setPartyIds] = useState<number[]>([]);
  const [exporting, setExporting] = useState(false);

  const rangeParams = () => {
    const params: Record<string, string> = { period };
    if (period === "custom") {
      params.from = from;
      params.to = to;
    }
    if (partyIds.length > 0) params.party_ids = partyIds.join(",");
    return params;
  };

  useEffect(() => {
    let cancelled = false;
    const fetchData = async () => {
      setLoading(true);
      try {
        const params = rangeParams();
        const [sRes, lRes] = await Promise.all([
          api.get("/summary", { params }),
          api.get("/lrs/", {
            params: {
              ...params,
              search: search || undefined,
              status: statusFilter || undefined,
              limit: 100,
            },
          }),
        ]);
        if (!cancelled) {
          setSummary(sRes.data);
          setLrs(lRes.data.items);
          setTotal(lRes.data.total);
          setError("");
        }
      } catch (e: any) {
        if (!cancelled) setError(e.response?.data?.detail || "Failed to load dashboard");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    const timer = setTimeout(fetchData, 200);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, statusFilter, period, from, to, partyIds.join(",")]);

  const exportCsv = async () => {
    setExporting(true);
    try {
      const res = await api.get("/summary/export.csv", {
        params: { ...rangeParams() },
        responseType: "blob",
      });
      const disposition = res.headers["content-disposition"] || "";
      const match = disposition.match(/filename="?([^";]+)"?/);
      const filename = match?.[1] || "transport-lr.csv";
      const url = URL.createObjectURL(new Blob([res.data], { type: "text/csv;charset=utf-8" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      toast.success(`Exported ${res.headers["x-row-count"] || ""} LRs`);
    } catch (e: any) {
      toast.error(e.response?.data?.detail || "Export failed");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="text-slate-500 text-sm">Manage your lorry receipts and track shipments. {total} LR{total === 1 ? "" : "s"} found.</p>
        </div>
        {blocked ? (
          <button type="button" disabled className="btn-primary disabled:opacity-60 disabled:pointer-events-none">
            <Plus className="w-4 h-4 mr-2" /> Create New LR
          </button>
        ) : (
          <Link to="/create" className="btn-primary">
            <Plus className="w-4 h-4 mr-2" /> Create New LR
          </Link>
        )}
      </div>

      {trial?.is_blocked && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <p>{trial.blocked_message}</p>
          <a href={trial.whatsapp_url} target="_blank" rel="noopener noreferrer" className="btn-primary inline-flex mt-3">
            Contact us on WhatsApp
          </a>
        </div>
      )}

      <div className="card space-y-4">
        <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-3">
          <PeriodSelector period={period} setPeriod={setPeriod} from={from} setFrom={setFrom} to={to} setTo={setTo} />
          <div className="flex flex-wrap items-center gap-2">
            <PartyMultiSelect value={partyIds} onChange={setPartyIds} />
            <button className="btn-secondary" onClick={exportCsv} disabled={exporting || !summary}>
              {exporting ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Download className="w-4 h-4 mr-2" />}
              Export CSV
            </button>
          </div>
        </div>

        <p className="text-xs text-slate-500">Counting: {summary?.date_range_label || "…"}</p>

        {error && <p className="text-sm text-red-600">{error}</p>}

        {summary ? (
          <>
            <SummaryCards
              cards={[
                { label: "LR Count", value: summary.lr_count },
                { label: "Total Freight", value: `₹${summary.total_freight.toLocaleString("en-IN")}` },
                { label: "Packages", value: summary.total_packages },
                { label: "Delivered", value: summary.delivered_count },
                { label: "In Transit", value: summary.in_transit_count, hint: "Dispatched / transit / out for delivery" },
                { label: "Exceptions", value: summary.exceptions_count, tone: summary.exceptions_count ? "bg-red-50 border-red-100" : "" },
              ]}
            />
            <div className="flex flex-wrap gap-2">
              {Object.entries(summary.status_counts).map(([status, count]) => (
                <span key={status} className="px-2 py-1 rounded bg-slate-50 border border-slate-200 text-xs text-slate-600">
                  {status}: <strong>{count}</strong>
                </span>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(summary.payment_mode_counts ?? {}).map(([mode, count]) => (
                <span key={mode} className="px-2 py-1 rounded bg-emerald-50 border border-emerald-100 text-xs text-emerald-700">
                  {PAYMENT_MODE_LABELS[mode] ?? mode}: <strong>{count}</strong>
                  {" · "}₹{(summary.payment_mode_freight?.[mode] ?? 0).toLocaleString("en-IN")}
                </span>
              ))}
            </div>
          </>
        ) : (
          <div className="h-24 flex items-center justify-center"><Loader2 className="w-6 h-6 animate-spin text-accent" /></div>
        )}
      </div>

      <div className="card">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2">
            <Search className="w-4 h-4 text-slate-400" />
            <input
              className="input w-full md:w-80"
              placeholder="Search by LR number, vehicle, consignor or consignee..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select className="input" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All statuses</option>
            <option value="Booked">Booked</option>
            <option value="Dispatched">Dispatched</option>
            <option value="In Transit">In Transit</option>
            <option value="Out for Delivery">Out for Delivery</option>
            <option value="Delivered">Delivered</option>
            <option value="Delivery Exception">Delivery Exception</option>
          </select>
        </div>
        {loading ? (
          <div className="h-64 flex items-center justify-center"><Loader2 className="w-8 h-8 animate-spin text-accent" /></div>
        ) : lrs.length === 0 ? (
          <div className="h-64 flex flex-col items-center justify-center text-slate-400">
            <Barcode className="w-10 h-10 opacity-50 mb-2" />
            <p>No LRs found</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="table-header">
                  <th className="table-cell">LR Number</th>
                  <th className="table-cell">Date</th>
                  <th className="table-cell">Consignor</th>
                  <th className="table-cell">Consignee</th>
                  <th className="table-cell">Vehicle</th>
                  <th className="table-cell">Origin → Dest.</th>
                  <th className="table-cell">Status</th>
                  <th className="table-cell">Action</th>
                </tr>
              </thead>
              <tbody>
                {lrs.map((lr) => (
                  <tr key={lr.id} className="hover:bg-slate-50/50 transition">
                    <td className="table-cell font-medium">{lr.lr_number}</td>
                    <td className="table-cell text-slate-600">{new Date(lr.booking_date).toLocaleDateString("en-IN")}</td>
                    <td className="table-cell">{lr.consignor_name}</td>
                    <td className="table-cell">{lr.consignee_name}</td>
                    <td className="table-cell font-mono text-xs">{lr.vehicle_number}</td>
                    <td className="table-cell text-slate-600">{lr.origin} → {lr.destination}</td>
                    <td className="table-cell">
                      <span className={"px-2 py-1 rounded text-xs font-medium " + STATUS_COLORS[lr.status]}>{lr.status}</span>
                    </td>
                    <td className="table-cell">
                      <Link to={`/lrs/${lr.id}`} className="text-accent hover:text-accent-dark text-sm font-medium underline">View</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
