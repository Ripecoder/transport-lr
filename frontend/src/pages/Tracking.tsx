import { useState, useEffect } from "react";
import { useParams } from "react-router-dom";
import api from "@/services/api";
import type { TrackingShipment } from "@/types";
import { Truck, MapPin, Clock, CheckCircle, AlertCircle, Phone, Link as LinkIcon } from "lucide-react";
import { toast } from "sonner";

const STATUS_ORDER: string[] = ["Booked", "Dispatched", "In Transit", "Out for Delivery", "Delivered"];

export default function Tracking() {
  const { token } = useParams<{ token: string }>();
  const [shipment, setShipment] = useState<TrackingShipment | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get(`/track/${token}`)
      .then((r) => setShipment(r.data))
      .catch((e: any) => {
        setError(e.response?.status === 404 ? "Tracking link not found or invalid." : "Failed to load tracking.");
      })
      .finally(() => setLoading(false));
  }, [token]);

  const statusIndex = STATUS_ORDER.indexOf(shipment?.status || "");
  const currentStep = statusIndex >= 0 ? statusIndex : 0;

  if (loading) return <TrackingSkeleton />;
  if (error || !shipment) return <TrackingError>{error}</TrackingError>;

  return (
    <div className="min-h-screen bg-slate-50 p-4 md:p-6">
      <div className="max-w-xl mx-auto">
        {/* Header */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 mb-6 shadow-sm">
          <div className="flex items-start gap-3 mb-3">
            <div className="w-10 h-10 rounded bg-accent/10 text-accent flex items-center justify-center">
              <Truck className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900">Consignment Tracking</h1>
              <p className="text-sm text-slate-500">LR No: <span className="font-mono font-bold text-slate-800">{shipment.lr_number}</span></p>
            </div>
          </div>
          <div className="flex items-center justify-between text-xs text-slate-500 border-t pt-3 mt-3">
            <span>Booked: {new Date(shipment.booking_date).toLocaleDateString("en-IN")}</span>
            <span>Vehicle: <span className="font-mono font-bold text-slate-800">{shipment.vehicle_number || "—"}</span></span>
          </div>
        </div>

        {/* Progress timeline */}
        <div className="mb-6">
          <h2 className="text-sm font-semibold text-slate-700 mb-4">Shipment Progress</h2>
          {shipment.status === "Delivery Exception" && (
            <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
              <span>Delivery exception reported. Contact the transport office for details.</span>
            </div>
          )}
          <div className="relative">
            <div className="absolute left-3 top-3 bottom-3 w-0.5 bg-slate-200" />
            {STATUS_ORDER.map((status, i) => {
              const active = i <= currentStep;
              const completed = i < currentStep;
              return (
                <div key={status} className="flex items-start gap-3 mb-6 relative z-10">
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 border ${
                    completed ? "bg-green-600 border-green-600 text-white" :
                    active ? "bg-accent border-accent text-white" :
                    "bg-white border-slate-300 text-slate-400"
                  }`}>
                    {completed ? <CheckCircle className="w-4 h-4" /> : active ? <Clock className="w-4 h-4" /> : i + 1}
                  </div>
                  <div>
                    <div className={`text-sm font-semibold ${
                      completed ? "text-green-700" : active ? "text-accent" : "text-slate-500"
                    }`}>{status}</div>
                    {i === currentStep && active && (
                      <div className="text-xs text-slate-500 mt-0.5">Current status</div>
                    )}
                    {i < currentStep && (
                      <div className="text-xs text-slate-400 mt-0.5">Completed</div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Current status card */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 mb-6 shadow-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className={`w-8 h-8 rounded flex items-center justify-center ${
              shipment.status === "Delivered" ? "bg-green-100 text-green-700" :
              shipment.status === "Delivery Exception" ? "bg-red-100 text-red-700" :
              "bg-accent/10 text-accent"
            }`}>
              {shipment.status === "Delivered" ? <CheckCircle className="w-4 h-4" /> :
               shipment.status === "Delivery Exception" ? <AlertCircle className="w-4 h-4" /> : <MapPin className="w-4 h-4" />}
            </div>
            <div>
              <div className="text-sm font-bold text-slate-900 capitalize">{shipment.status}</div>
              {shipment.last_update_time && (
                <div className="text-xs text-slate-500">Updated: {new Date(shipment.last_update_time).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}</div>
              )}
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t">
            <div>
              <div className="text-xs text-slate-500 uppercase">From</div>
              <div className="text-sm text-slate-800">{shipment.origin}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500 uppercase">To</div>
              <div className="text-sm text-slate-800">{shipment.destination}</div>
            </div>
          </div>
          {shipment.estimated_delivery_date && (
            <div className="mt-4 pt-3 border-t flex items-center gap-2 text-sm">
              <Clock className="w-3 h-3 text-slate-400" />
              <span className="text-slate-700">Estimated delivery: {new Date(shipment.estimated_delivery_date).toLocaleDateString("en-IN")}</span>
            </div>
          )}
        </div>

        {/* History */}
        <div className="mb-8">
          <h2 className="text-sm font-semibold text-slate-700 mb-3">Updates</h2>
          <div className="space-y-3">
            {shipment.status_history.map((h, i) => (
              <div key={h.id} className="flex gap-3">
                <div className="w-2 h-2 rounded-full bg-slate-300 mt-2 shrink-0"></div>
                <div>
                  <div className="text-xs font-bold text-slate-600 uppercase">{h.new_status}</div>
                  <div className="text-xs text-slate-400">{new Date(h.created_at).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}</div>
                  {h.location && <div className="text-xs text-slate-500 mt-0.5">{h.location}</div>}
                  {h.remarks && <div className="text-xs text-slate-500 mt-0.5 italic">{h.remarks}</div>}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Contact */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 text-center">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Need help?</h3>
          <p className="text-xs text-slate-500 mb-3">Contact the transport office for any queries about this consignment.</p>
          {shipment.company_phone ? (
            <a href={`tel:${shipment.company_phone.replace(/[^+\d]/g, "")}`} className="btn-primary w-full inline-flex justify-center">
              <Phone className="w-4 h-4 mr-2" /> Call {shipment.company_name || "Transport Company"}
            </a>
          ) : (
            <p className="text-sm text-slate-500">No contact number available.</p>
          )}
          <p className="text-xs text-slate-400 mt-4">This page does not require an account. Share this link with the customer.</p>
        </div>
      </div>
    </div>
  );
}

function TrackingSkeleton() {
  return (
    <div className="min-h-screen bg-slate-50 p-4 md:p-6">
      <div className="max-w-xl mx-auto space-y-6">
        <div className="bg-white border rounded-xl p-5">
          <div className="h-4 bg-slate-200 rounded w-1/3 mb-3" />
          <div className="h-3 bg-slate-200 rounded w-full mb-2" />
          <div className="h-3 bg-slate-200 rounded w-1/2" />
        </div>
        <div className="h-20 bg-slate-200 rounded-xl" />
        <div className="h-32 bg-slate-200 rounded-xl" />
      </div>
    </div>
  );
}

function TrackingError({ children }: { children: string }) {
  return (
    <div className="min-h-screen bg-slate-50 p-8 flex items-center justify-center">
      <div className="max-w-md text-center">
        <AlertCircle className="w-10 h-10 mx-auto text-red-500 mb-3" />
        <h2 className="text-lg font-bold text-slate-900 mb-2">Tracking not found</h2>
        <p className="text-slate-600 mb-4">{children}</p>
        <button onClick={() => window.location.href = "/"} className="btn-primary">Back to Dashboard</button>
      </div>
    </div>
  );
}
