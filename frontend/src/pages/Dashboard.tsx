import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import api from "@/services/api";
import type { DashboardStats, LorryReceiptListItem } from "@/types";
import { Truck, Search, Filter, Plus, Clock, CheckCircle, AlertTriangle, Loader2, Barcode } from "lucide-react";

const STATUS_COLORS: Record<string, string> = {
  Booked: "bg-blue-50 text-blue-700",
  Dispatched: "bg-amber-50 text-amber-700",
  "In Transit": "bg-indigo-50 text-indigo-700",
  "Out for Delivery": "bg-purple-50 text-purple-700",
  Delivered: "bg-green-50 text-green-700",
  "Delivery Exception": "bg-red-50 text-red-700",
};

export default function Dashboard() {
  const [stats, setStats] = useState<DashboardStats>({ total_lrs: 0, in_transit: 0, delivered: 0, awaiting_dispatch: 0 });
  const [lrs, setLrs] = useState<LorryReceiptListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState("");
  const [total, setTotal] = useState(0);

  useEffect(() => {
    let cancelled = false;
    const fetchData = async () => {
      setLoading(true);
      try {
        const [sRes, lRes] = await Promise.all([
          api.get("/dashboard/stats"),
          api.get("/lrs/", { params: { search: search || undefined, status: statusFilter || undefined, limit: 100 } }),
        ]);
        if (!cancelled) {
          setStats(sRes.data);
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
  }, [search, statusFilter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="text-slate-500 text-sm">Manage your lorry receipts and track shipments. {total} LR{total === 1 ? "" : "s"} found.</p>
        </div>
        <Link to="/create" className="btn-primary">
          <Plus className="w-4 h-4 mr-2" /> Create New LR
        </Link>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <StatCard title="Total LRs" value={stats.total_lrs} icon={<Truck className="w-5 h-5" />} color="bg-slate-100 text-slate-700" />
        <StatCard title="Awaiting Dispatch" value={stats.awaiting_dispatch} icon={<Clock className="w-5 h-5" />} color="bg-amber-100 text-amber-700" />
        <StatCard title="In Transit" value={stats.in_transit} icon={<AlertTriangle className="w-5 h-5" />} color="bg-indigo-100 text-indigo-700" />
        <StatCard title="Delivered" value={stats.delivered} icon={<CheckCircle className="w-5 h-5" />} color="bg-green-100 text-green-700" />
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
          <select
            className="input"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="Booked">Booked</option>
            <option value="Dispatched">Dispatched</option>
            <option value="In Transit">In Transit</option>
            <option value="Out for Delivery">Out for Delivery</option>
            <option value="Delivered">Delivered</option>
            <option value="Delivery Exception">Delivery Exception</option>
          </select>
        </div>
        {error && <p className="mb-3 text-sm text-red-600">{error}</p>}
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

function StatCard({ title, value, icon, color }: { title: string; value: number; icon: React.ReactNode; color: string }) {
  return (
    <div className={`card ${color}`}>
      <div className="flex items-center gap-3">
        <div className="p-2 rounded bg-white/60">{icon}</div>
        <div>
          <div className="text-xs text-slate-500">{title}</div>
          <div className="text-2xl font-bold text-slate-900">{value}</div>
        </div>
      </div>
    </div>
  );
}

