import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "@/services/api";
import type { Party } from "@/types";
import { Loader2, Plus, Search, Users } from "lucide-react";
import PartyForm from "@/components/PartyForm";
import { formatPartyAddress } from "@/lib/parties";

export default function Parties() {
  const [parties, setParties] = useState<Party[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [activeFilter, setActiveFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const params: Record<string, string | number | boolean> = { limit: 200 };
      if (search) params.search = search;
      if (activeFilter !== "all") params.is_active = activeFilter === "active";
      const res = await api.get("/parties/", { params });
      setParties(res.data.items);
      setTotal(res.data.total);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(load, 200);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, activeFilter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Parties</h1>
          <p className="text-slate-500 text-sm">{total} saved consignor/consignee profile{total === 1 ? "" : "s"}.</p>
        </div>
        <button className="btn-primary" onClick={() => setShowCreate((v) => !v)}>
          <Plus className="w-4 h-4 mr-2" /> New Party
        </button>
      </div>

      {showCreate && (
        <div className="card">
          <h2 className="text-sm font-semibold text-slate-800 mb-3">New party</h2>
          <PartyForm
            onCancel={() => setShowCreate(false)}
            onSaved={() => {
              setShowCreate(false);
              load();
            }}
          />
        </div>
      )}

      <div className="card">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2">
            <Search className="w-4 h-4 text-slate-400" />
            <input
              className="input w-full md:w-80"
              placeholder="Search by name, GSTIN, phone or city..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select className="input w-auto" value={activeFilter} onChange={(e) => setActiveFilter(e.target.value)}>
            <option value="all">All parties</option>
            <option value="active">Active only</option>
            <option value="inactive">Inactive only</option>
          </select>
        </div>

        {loading ? (
          <div className="h-48 flex items-center justify-center"><Loader2 className="w-8 h-8 animate-spin text-accent" /></div>
        ) : parties.length === 0 ? (
          <div className="h-48 flex flex-col items-center justify-center text-slate-400">
            <Users className="w-10 h-10 opacity-50 mb-2" />
            <p>No parties found</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="table-header">
                  <th className="table-cell">Name</th>
                  <th className="table-cell">City</th>
                  <th className="table-cell">Phone</th>
                  <th className="table-cell">GSTIN</th>
                  <th className="table-cell">Role</th>
                  <th className="table-cell">Status</th>
                </tr>
              </thead>
              <tbody>
                {parties.map((party) => (
                  <tr key={party.id} className="hover:bg-slate-50/50 transition">
                    <td className="table-cell font-medium">
                      <Link to={`/parties/${party.id}`} className="text-accent hover:underline">{party.name}</Link>
                      <div className="text-xs text-slate-400 truncate max-w-xs">{formatPartyAddress(party)}</div>
                    </td>
                    <td className="table-cell text-slate-600">{party.city || "—"}</td>
                    <td className="table-cell text-slate-600">{party.phone || "—"}</td>
                    <td className="table-cell font-mono text-xs">{party.gstin || "—"}</td>
                    <td className="table-cell capitalize text-slate-600">{party.role_hint}</td>
                    <td className="table-cell">
                      <span className={"px-2 py-1 rounded text-xs font-medium " + (party.is_active ? "bg-green-50 text-green-700" : "bg-slate-100 text-slate-500")}>
                        {party.is_active ? "Active" : "Inactive"}
                      </span>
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
