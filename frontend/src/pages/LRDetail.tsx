import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import api from "@/services/api";
import type { LorryReceipt, StatusHistory } from "@/types";
import { Truck, Printer, Loader2, RefreshCw, MapPin, Phone, Clock, Send } from "lucide-react";
import { toast } from "sonner";

const PROGRESS_STATUSES = ["Booked", "Dispatched", "In Transit", "Out for Delivery", "Delivered"];

function allowedNextStatuses(status: string): string[] {
  if (status === "Delivered") return [];
  if (status === "Delivery Exception") return ["In Transit", "Out for Delivery", "Delivered"];
  return PROGRESS_STATUSES.slice(PROGRESS_STATUSES.indexOf(status) + 1).concat("Delivery Exception");
}

export default function LRDetail() {
  const { id } = useParams<{ id: string }>();
  const [lr, setLr] = useState<LorryReceipt | null>(null);
  const [history, setHistory] = useState<StatusHistory[]>([]);
  const [loading, setLoading] = useState(true);
  const [newStatus, setNewStatus] = useState("");
  const [location, setLocation] = useState("");
  const [remarks, setRemarks] = useState("");
  const [updating, setUpdating] = useState(false);
  const [savingParty, setSavingParty] = useState<string | null>(null);

  useEffect(() => {
    load();
  }, [id]);

  const load = async () => {
    try {
      const [r, h] = await Promise.all([api.get(`/lrs/${id}`), api.get(`/lrs/${id}/history`)]);
      setLr(r.data);
      setHistory(h.data);
    } catch (e: any) {
      toast.error("Failed to load LR: " + (e.response?.data?.detail || ""));
    } finally {
      setLoading(false);
    }
  };

  const handleStatusUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    setUpdating(true);
    try {
      await api.post(`/lrs/${id}/status`, { new_status: newStatus, location: location || undefined, remarks: remarks || undefined });
      toast.success("Status updated");
      setNewStatus("");
      setLocation("");
      setRemarks("");
      load();
    } catch (e: any) {
      toast.error(e.response?.data?.detail || "Update failed");
    } finally {
      setUpdating(false);
    }
  };

  const saveAsParty = async (role: "consignor" | "consignee") => {
    setSavingParty(role);
    try {
      const res = await api.post(`/lrs/${id}/party`, null, { params: { role } });
      toast.success(`Saved ${role} as party: ${res.data.name}`);
      load();
    } catch (e: any) {
      toast.error(e.response?.data?.detail || "Could not save party");
    } finally {
      setSavingParty(null);
    }
  };

  const statusColor = (s: string) => {
    const c: Record<string, string> = {
      Booked: "bg-blue-50 text-blue-700 border-blue-100",
      Dispatched: "bg-amber-50 text-amber-700 border-amber-100",
      "In Transit": "bg-indigo-50 text-indigo-700 border-indigo-100",
      "Out for Delivery": "bg-purple-50 text-purple-700 border-purple-100",
      Delivered: "bg-green-50 text-green-700 border-green-100",
      "Delivery Exception": "bg-red-50 text-red-700 border-red-100",
    };
    return c[s] || "bg-slate-100 text-slate-600";
  };

  if (loading) return <div className="h-64 flex items-center justify-center"><Loader2 className="w-8 h-8 animate-spin text-accent" /></div>;
  if (!lr) return <div className="text-center py-10">LR not found.</div>;

  return (
    <div className="max-w-4xl mx-auto space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">LR {lr.lr_number}</h1>
          <p className="text-slate-500 text-sm">Booking date: {new Date(lr.booking_date).toLocaleDateString("en-IN")} &nbsp;|&nbsp; Payment: {lr.payment_type}</p>
        </div>
        <div className="flex gap-2">
          {lr.is_draft && (
            <Link to={"/create/" + lr.id} className="btn-secondary">
              <RefreshCw className="w-4 h-4 mr-2" /> Continue Editing
            </Link>
          )}
          {!lr.is_draft && (
            <>
              <a href={lr.tracking_token ? "/track/" + lr.tracking_token : "#"} target="_blank" rel="noopener noreferrer" className="btn-secondary">
                <MapPin className="w-4 h-4 mr-2" /> Tracking Link
              </a>
              <button onClick={() => window.open(`/api/lrs/${lr.id}/pdf`, "_blank")} className="btn-secondary">
                <Printer className="w-4 h-4 mr-2" /> PDF
              </button>
              <button onClick={openWhatsApp} className="btn-secondary">
                <Send className="w-4 h-4 mr-2" /> WhatsApp
              </button>
            </>
          )}
          <Link to="/" className="btn-secondary">
            <Truck className="w-4 h-4 mr-2" /> Back
          </Link>
        </div>
      </div>

      {!lr.is_draft && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="p-4 rounded-lg border bg-slate-50">
            <div className="text-xs text-slate-500 uppercase">Status</div>
            <div className={`text-lg font-bold ${statusColor(lr.status)} border border-b p-2 rounded inline-block`}>{lr.status}</div>
            {lr.estimated_delivery_date && (
              <div className="mt-2 text-xs text-slate-500">Est. delivery: {new Date(lr.estimated_delivery_date).toLocaleDateString("en-IN")}</div>
            )}
          </div>
          <div className="p-4 rounded-lg border bg-slate-50">
            <div className="text-xs text-slate-500 uppercase">Vehicle</div>
            <div className="text-lg font-bold text-slate-800 font-mono">{lr.vehicle_number || "—"}</div>
            <div className="mt-1 text-xs text-slate-500">{lr.driver_name || "—"}</div>
          </div>
          <div className="p-4 rounded-lg border bg-slate-50">
            <div className="text-xs text-slate-500 uppercase">Freight</div>
            <div className="text-lg font-bold text-slate-800">₹{Number(lr.freight_amount).toLocaleString("en-IN")}</div>
            {lr.additional_charges && (
              <div className="mt-1 text-xs text-slate-500">+ ₹{Number(lr.additional_charges).toLocaleString("en-IN")} extra</div>
            )}
          </div>
          <div className="p-4 rounded-lg border bg-slate-50">
            <div className="text-xs text-slate-500 uppercase">Packages</div>
            <div className="text-lg font-bold text-slate-800">{lr.packages_count}</div>
            <div className="mt-1 text-xs text-slate-500">{lr.actual_weight} kg</div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-slate-800 flex items-center gap-2"><Phone className="w-4 h-4" /> Consignor</h2>
            {lr.consignor_party_id ? (
              <Link to={`/parties/${lr.consignor_party_id}`} className="text-xs text-accent hover:underline">Saved party</Link>
            ) : (
              <button className="text-xs text-accent hover:underline disabled:opacity-50" disabled={savingParty === "consignor"} onClick={() => saveAsParty("consignor")}>
                {savingParty === "consignor" ? "Saving..." : "Save as party"}
              </button>
            )}
          </div>
          <div className="space-y-2 text-sm">
            <div><span className="text-slate-500">Name:</span> {lr.consignor_name}</div>
            <div><span className="text-slate-500">Address:</span> {lr.consignor_address}</div>
            <div><span className="text-slate-500">Phone:</span> {lr.consignor_phone || "—"}</div>
            {lr.consignor_gstin && <div><span className="text-slate-500">GSTIN:</span> {lr.consignor_gstin}</div>}
          </div>
        </div>
        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-slate-800 flex items-center gap-2"><Phone className="w-4 h-4" /> Consignee</h2>
            {lr.consignee_party_id ? (
              <Link to={`/parties/${lr.consignee_party_id}`} className="text-xs text-accent hover:underline">Saved party</Link>
            ) : (
              <button className="text-xs text-accent hover:underline disabled:opacity-50" disabled={savingParty === "consignee"} onClick={() => saveAsParty("consignee")}>
                {savingParty === "consignee" ? "Saving..." : "Save as party"}
              </button>
            )}
          </div>
          <div className="space-y-2 text-sm">
            <div><span className="text-slate-500">Name:</span> {lr.consignee_name}</div>
            <div><span className="text-slate-500">Address:</span> {lr.consignee_address}</div>
            <div><span className="text-slate-500">Phone:</span> {lr.consignee_phone || "—"}</div>
            {lr.consignee_gstin && <div><span className="text-slate-500">GSTIN:</span> {lr.consignee_gstin}</div>}
          </div>
        </div>
      </div>

      <div className="card">
        <h2 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2"><Truck className="w-4 h-4" /> Shipment</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <div><span className="text-slate-500">Origin:</span> {lr.origin}</div>
          <div><span className="text-slate-500">Destination:</span> {lr.destination}</div>
          <div><span className="text-slate-500">Vehicle:</span> {lr.vehicle_number || "—"}</div>
          <div><span className="text-slate-500">Driver:</span> {lr.driver_name || "—"}</div>
          <div><span className="text-slate-500">Goods:</span> {lr.goods_description}</div>
          <div><span className="text-slate-500">Packages:</span> {lr.packages_count}</div>
          <div><span className="text-slate-500">Actual weight:</span> {lr.actual_weight} kg</div>
          {lr.charged_weight && <div><span className="text-slate-500">Charged weight:</span> {lr.charged_weight} kg</div>}
          <div><span className="text-slate-500">Freight:</span> ₹{Number(lr.freight_amount).toLocaleString("en-IN")}</div>
          {lr.additional_charges && <div><span className="text-slate-500">Additional:</span> ₹{Number(lr.additional_charges).toLocaleString("en-IN")}</div>}
          <div><span className="text-slate-500">GST paid by:</span> {lr.gst_paid_by}</div>
          {lr.eway_bill_number && <div><span className="text-slate-500">E-Way Bill:</span> {lr.eway_bill_number}</div>}
          {lr.declared_goods_value != null && <div><span className="text-slate-500">Declared goods value:</span> ₹{Number(lr.declared_goods_value).toLocaleString("en-IN")}</div>}
          {lr.remarks && <div className="md:col-span-2"><span className="text-slate-500">Remarks:</span> {lr.remarks}</div>}
        </div>
      </div>

      {!lr.is_draft && (
        <div className="card">
          <h2 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2"><Clock className="w-4 h-4" /> Update Status</h2>
          <form onSubmit={handleStatusUpdate} className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <select
              value={newStatus}
              onChange={(e) => setNewStatus(e.target.value)}
              className="input"
              disabled={updating}
            >
                <option value="">New status</option>
                {allowedNextStatuses(lr.status).map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
            <input
              className="input"
              placeholder="Location (optional)"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              disabled={updating}
            />
            <input
              className="input"
              placeholder="Remarks (optional)"
              value={remarks}
              onChange={(e) => setRemarks(e.target.value)}
              disabled={updating}
            />
            <button type="submit" className="btn-primary disabled:opacity-60 disabled:pointer-events-none" disabled={updating || !newStatus}>
              {updating ? "Updating..." : "Update"}
            </button>
          </form>
        </div>
      )}

      <div className="card">
        <h2 className="text-sm font-semibold text-slate-800 mb-3">Status History</h2>
        <div className="space-y-4">
          {history.length === 0 ? (
            <p className="text-sm text-slate-400">No history yet.</p>
          ) : (
            history.map((h) => (
              <div key={h.id} className="flex gap-3">
                <div className="w-2 h-2 rounded-full bg-slate-300 mt-2 shrink-0"></div>
                <div className="flex-1">
                  <div className="flex items-center gap-2 text-sm">
                    <span className={"text-xs font-bold uppercase " + statusColor(h.new_status)}>{h.new_status}</span>
                    <span className="text-xs text-slate-400">{new Date(h.created_at).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}</span>
                    {h.location && <span className="text-xs text-slate-400">• {h.location}</span>}
                  </div>
                  <div className="text-sm text-slate-600">{h.updated_by}</div>
                  {h.remarks && <div className="text-xs text-slate-500 mt-1">{h.remarks}</div>}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );

  function openWhatsApp() {
    fetch(`/api/lrs/${id}/whatsapp`)
      .then((r) => r.json())
      .then((data: any) => {
        window.open(data.whatsapp_url, "_blank");
        toast.info(data.note);
      })
      .catch(() => toast.error("Could not prepare WhatsApp message"));
  }
}
