import { useState } from "react";
import api from "@/services/api";
import type { Party, PartyInput, PartyRoleHint } from "@/types";
import { toast } from "sonner";

interface PartyFormProps {
  initial?: Partial<Party>;
  defaultRole?: PartyRoleHint;
  onSaved: (party: Party) => void;
  onCancel?: () => void;
  submitLabel?: string;
}

const EMPTY: PartyInput = {
  name: "",
  address_line_1: "",
  address_line_2: "",
  address_line_3: "",
  city: "",
  state: "",
  pincode: "",
  phone: "",
  gstin: "",
  email: "",
  notes: "",
  role_hint: "both",
  is_active: true,
};

export default function PartyForm({ initial, defaultRole, onSaved, onCancel, submitLabel }: PartyFormProps) {
  const [form, setForm] = useState<PartyInput>({
    ...EMPTY,
    ...initial,
    role_hint: initial?.role_hint || defaultRole || "both",
    is_active: initial?.is_active ?? true,
  } as PartyInput);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const set = (key: keyof PartyInput, value: string | boolean) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload = Object.fromEntries(
        (Object.keys(EMPTY) as (keyof PartyInput)[]).map((key) => [key, form[key]])
      );
      payload.gstin = form.gstin ? form.gstin.toUpperCase() : form.gstin;
      const res = initial?.id
        ? await api.put(`/parties/${initial.id}`, payload)
        : await api.post("/parties", payload);
      toast.success(initial?.id ? "Party updated" : "Party saved");
      onSaved(res.data);
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Could not save party");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Field label="Party Name" required>
          <input className="input" value={form.name} onChange={(e) => set("name", e.target.value)} required />
        </Field>
        <Field label="GSTIN (optional)">
          <input
            className="input font-mono uppercase"
            value={form.gstin || ""}
            maxLength={15}
            placeholder="27ABCDE1234F1Z5"
            onChange={(e) => set("gstin", e.target.value.toUpperCase())}
          />
        </Field>
        <Field label="Address Line 1" required>
          <input className="input" value={form.address_line_1} onChange={(e) => set("address_line_1", e.target.value)} required />
        </Field>
        <Field label="Address Line 2 (optional)">
          <input className="input" value={form.address_line_2 || ""} onChange={(e) => set("address_line_2", e.target.value)} />
        </Field>
        <Field label="Address Line 3 (optional)">
          <input className="input" value={form.address_line_3 || ""} onChange={(e) => set("address_line_3", e.target.value)} />
        </Field>
        <Field label="City">
          <input className="input" value={form.city || ""} onChange={(e) => set("city", e.target.value)} />
        </Field>
        <Field label="State">
          <input className="input" value={form.state || ""} onChange={(e) => set("state", e.target.value)} />
        </Field>
        <Field label="Pincode">
          <input className="input" value={form.pincode || ""} onChange={(e) => set("pincode", e.target.value)} />
        </Field>
        <Field label="Phone">
          <input className="input" type="tel" value={form.phone || ""} onChange={(e) => set("phone", e.target.value)} />
        </Field>
        <Field label="Email (optional)">
          <input className="input" type="email" value={form.email || ""} onChange={(e) => set("email", e.target.value)} />
        </Field>
        <Field label="Role">
          <select className="input" value={form.role_hint} onChange={(e) => set("role_hint", e.target.value)}>
            <option value="both">Consignor or Consignee</option>
            <option value="consignor">Consignor only</option>
            <option value="consignee">Consignee only</option>
          </select>
        </Field>
        <Field label="Status">
          <select className="input" value={form.is_active ? "active" : "inactive"} onChange={(e) => set("is_active", e.target.value === "active")}>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
          </select>
        </Field>
        <div className="md:col-span-2">
          <Field label="Notes (optional)">
            <textarea className="input" rows={2} value={form.notes || ""} onChange={(e) => set("notes", e.target.value)} />
          </Field>
        </div>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <div className="flex gap-2">
        <button type="submit" className="btn-primary disabled:opacity-60" disabled={saving}>
          {saving ? "Saving..." : submitLabel || (initial?.id ? "Save Changes" : "Save Party")}
        </button>
        {onCancel && (
          <button type="button" className="btn-secondary" onClick={onCancel} disabled={saving}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}

function Field({ label, required, children }: { label: string; required?: boolean; children: React.ReactNode }) {
  return (
    <div className="space-y-1">
      <label className="label">
        {label}
        {required && <span className="text-red-500"> *</span>}
      </label>
      {children}
    </div>
  );
}
