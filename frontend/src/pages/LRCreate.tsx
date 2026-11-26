import { useState } from "react";
import { useForm, FormProvider, useFormContext } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { useNavigate, Link, useParams } from "react-router-dom";
import api from "@/services/api";
import { Save, FileText, Send, Truck, Building, RotateCcw } from "lucide-react";
import { toast } from "sonner";

const lrSchema = z.object({
  booking_date: z.string().nonempty("Booking date is required"),
  payment_type: z.enum(["To Pay", "Paid", "To Be Billed"]),
  gst_invoice_number: z.string().optional().or(z.literal("")),
  consignor_name: z.string().min(2, "Consignor name is required"),
  consignor_address: z.string().min(5, "Consignor address is required"),
  consignor_phone: z.string().min(6, "Valid phone required"),
  consignor_gstin: z.string().optional().or(z.literal("")),
  consignee_name: z.string().min(2, "Consignee name is required"),
  consignee_address: z.string().min(5, "Consignee address is required"),
  consignee_phone: z.string().min(6, "Valid phone required"),
  consignee_gstin: z.string().optional().or(z.literal("")),
  origin: z.string().min(2, "Origin required"),
  destination: z.string().min(2, "Destination required"),
  vehicle_number: z.string().min(3, "Vehicle number required"),
  driver_name: z.string().optional().or(z.literal("")),
  driver_phone: z.string().optional().or(z.literal("")),
  goods_description: z.string().min(3, "Goods description required"),
  packages_count: z.coerce.number().int().min(1, "At least 1 package"),
  actual_weight: z.coerce.number().min(0, "Weight must be positive"),
  charged_weight: z.coerce.number().min(0).optional().or(z.literal("")),
  freight_amount: z.coerce.number().min(0, "Freight must be positive"),
  additional_charges: z.coerce.number().min(0).optional().or(z.literal("")),
  remarks: z.string().optional().or(z.literal("")),
  estimated_delivery_date: z.string().optional().or(z.literal("")),
});

type FormValues = z.infer<typeof lrSchema>;

const SECTIONS = [
  { id: "receipt", label: "Receipt Details", icon: FileText },
  { id: "consignor", label: "Consignor (Sender)", icon: Building },
  { id: "consignee", label: "Consignee (Receiver)", icon: Building },
  { id: "shipment", label: "Shipment Details", icon: Truck },
];

export default function LRCreate() {
  const navigate = useNavigate();
  const { id } = useParams<{ id?: string }>();
  const [editing, setEditing] = useState(!!id);
  const [loading, setLoading] = useState(false);
  const [shouldFinalize, setShouldFinalize] = useState(false);
  const [existing, setExisting] = useState<any>(null);

  const methods = useForm<FormValues>({
    resolver: zodResolver(lrSchema),
    defaultValues: {
      booking_date: new Date().toISOString().split("T")[0],
      payment_type: "To Pay",
      gst_invoice_number: "",
      consignor_gstin: "",
      consignee_gstin: "",
      driver_name: "",
      driver_phone: "",
      charged_weight: "",
      additional_charges: "",
      remarks: "",
      estimated_delivery_date: "",
    },
  });

  const loadExisting = async () => {
    if (!id) return;
    try {
      const res = await api.get(`/lrs/${id}`);
      setExisting(res.data);
      methods.reset({
        booking_date: res.data.booking_date,
        payment_type: res.data.payment_type,
        gst_invoice_number: res.data.gst_invoice_number || "",
        consignor_name: res.data.consignor_name,
        consignor_address: res.data.consignor_address,
        consignor_phone: res.data.consignor_phone,
        consignor_gstin: res.data.consignor_gstin || "",
        consignee_name: res.data.consignee_name,
        consignee_address: res.data.consignee_address,
        consignee_phone: res.data.consignee_phone,
        consignee_gstin: res.data.consignee_gstin || "",
        origin: res.data.origin,
        destination: res.data.destination,
        vehicle_number: res.data.vehicle_number,
        driver_name: res.data.driver_name || "",
        driver_phone: res.data.driver_phone || "",
        goods_description: res.data.goods_description,
        packages_count: res.data.packages_count,
        actual_weight: res.data.actual_weight,
        charged_weight: res.data.charged_weight || "",
        freight_amount: res.data.freight_amount,
        additional_charges: res.data.additional_charges || "",
        remarks: res.data.remarks || "",
        estimated_delivery_date: res.data.estimated_delivery_date || "",
      });
    } catch (e: any) {
      toast.error("Failed to load LR: " + (e.response?.data?.detail || ""));
    }
  };

  const onSubmit = async (values: FormValues) => {
    setLoading(true);
    try {
      let res;
      if (editing && existing) {
        res = await api.put(`/lrs/${existing.id}`, values);
      } else {
        res = await api.post("/lrs", values);
      }
      const lr = res.data;
      if (shouldFinalize) {
        await api.post(`/lrs/${lr.id}/finalize`);
        toast.success("LR finalized: " + lr.lr_number);
        navigate(`/lrs/${lr.id}`);
      } else {
        toast.success("Draft saved: " + lr.lr_number);
        navigate(`/lrs/${lr.id}`);
      }
    } catch (e: any) {
      toast.error(e.response?.data?.detail || "Save failed");
    } finally {
      setLoading(false);
      setShouldFinalize(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-5">
      <div className="flex items-center gap-2">
        <h1 className="text-2xl font-bold text-slate-900">{editing ? "Edit LR" : "Create New LR"}</h1>
        <span className="text-xs font-medium px-2 py-1 rounded bg-blue-50 text-blue-700 border border-blue-100">
          {editing ? "Editing" : "Draft"}
        </span>
      </div>
      <p className="text-sm text-slate-500">Fill in the details. Save as draft, or finalize to generate the PDF and customer tracking link.</p>

      <form onSubmit={methods.handleSubmit(onSubmit)} className="space-y-6">
        <FormProvider {...methods}>
          {SECTIONS.map((section) => (
            <section key={section.id} className="card">
              <div className="flex items-center gap-2 mb-4">
                <section.icon className="w-4 h-4 text-accent" />
                <h2 className="text-sm font-semibold text-slate-800 uppercase tracking-wider">{section.label}</h2>
              </div>
              {section.id === "receipt" && <ReceiptFields />}
              {section.id === "consignor" && <PartyFields prefix="consignor" label="Consignor (Sender)" />}
              {section.id === "consignee" && <PartyFields prefix="consignee" label="Consignee (Receiver)" />}
              {section.id === "shipment" && <ShipmentFields />}
            </section>
          ))}
        </FormProvider>
      </form>

      <div className="card bg-slate-50 border-slate-200 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Drafts are saved but not finalized. Finalizing assigns a permanent LR number, generates the PDF, and creates a customer tracking link.
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => {
              setShouldFinalize(false);
              methods.handleSubmit(onSubmit)({} as any);
            }}
            disabled={loading}
            className="btn-secondary disabled:opacity-60 disabled:pointer-events-none"
          >
            <Save className="w-4 h-4 mr-2" /> Save Draft
          </button>
          <button
            type="button"
            onClick={() => {
              setShouldFinalize(true);
              methods.handleSubmit(onSubmit)({} as any);
            }}
            disabled={loading}
            className="btn-primary disabled:opacity-60 disabled:pointer-events-none"
          >
            <Send className="w-4 h-4 mr-2" /> Finalize & Generate LR
          </button>
        </div>
      </div>
    </div>
  );
}

function ReceiptFields() {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <Field label="Booking Date" name="booking_date" type="date" />
      <Field label="Payment Type" name="payment_type" as="select">
        <option value="To Pay">To Pay</option>
        <option value="Paid">Paid</option>
        <option value="To Be Billed">To Be Billed</option>
      </Field>
      <Field label="GST Invoice Number (optional)" name="gst_invoice_number" />
      <div className="md:col-span-2">
        <div className="flex items-center gap-2 text-xs text-slate-500 mb-2">
          <RotateCcw className="w-3 h-3" /> LR number is auto-generated on finalize.
        </div>
      </div>
    </div>
  );
}

function PartyFields({ prefix, label }: { prefix: string; label: string }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <Field label={label + " Name"} name={prefix + "_name"} required />
      <Field label="Address" name={prefix + "_address"} as="textarea" rows={2} />
      <Field label="Phone" name={prefix + "_phone"} type="tel" />
      <Field label="GSTIN (optional)" name={prefix + "_gstin"} placeholder="22AAAAA0000A1Z5" />
    </div>
  );
}

function ShipmentFields() {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <Field label="Origin" name="origin" required />
      <Field label="Destination" name="destination" required />
      <Field label="Vehicle Number" name="vehicle_number" required placeholder="MH12AB1234" />
      <Field label="Driver Name (optional)" name="driver_name" />
      <Field label="Driver Phone (optional)" name="driver_phone" type="tel" />
      <Field label="Goods Description" name="goods_description" as="textarea" rows={2} required />
      <Field label="Number of Packages" name="packages_count" type="number" required />
      <Field label="Actual Weight (kg)" name="actual_weight" type="number" step="0.01" required />
      <Field label="Charged Weight (kg) (optional)" name="charged_weight" type="number" step="0.01" />
      <Field label="Freight Amount (₹)" name="freight_amount" type="number" step="0.01" required />
      <Field label="Additional Charges (₹) (optional)" name="additional_charges" type="number" step="0.01" />
      <Field label="Remarks (optional)" name="remarks" as="textarea" rows={2} />
    </div>
  );
}

function Field({ label, name, type = "text", as = "input", rows, required, placeholder }: any) {
  const { register, formState: { errors } } = useFormContext();
  const Comp = as as React.ElementType;
  return (
    <div className="space-y-1">
      <label className="label">{label}{required ? " <span className='text-red-500'>*</span>" : ""}</label>
      <Comp
        {...(register as any)(name)}
        type={type}
        placeholder={placeholder}
        rows={rows}
        className={"input " + (errors[name] ? "border-red-500 ring-2 ring-red-100" : "")}
      />
      {errors[name] && <span className="text-xs text-red-600">{String(errors[name].message)}</span>}
    </div>
  );
}
