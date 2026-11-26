import { useState, useEffect } from "react";
import api from "@/services/api";
import type { Company } from "@/types";
import { Save, Layout, AlertTriangle } from "lucide-react";
import { toast } from "sonner";

export default function Settings() {
  const [company, setCompany] = useState<Company | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState<any>({});

  useEffect(() => {
    api.get("/company/")
      .then((r) => {
        setCompany(r.data);
        setForm({ ...r.data });
      })
      .catch(() => toast.error("Failed to load company settings"))
      .finally(() => setLoading(false));
  }, []);

  const handleChange = (name: string, value: any) => {
    setForm((prev: any) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.put("/company/", form);
      setCompany(res.data);
      setForm({ ...res.data });
      toast.success("Company settings saved");
    } catch (e: any) {
      toast.error(e.response?.data?.detail || "Save failed");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="h-64 flex items-center justify-center"><AlertTriangle className="w-8 h-8 animate-spin text-accent" /></div>;
  if (!company) return <div className="text-center py-10">No company configured.</div>;

  return (
    <div className="max-w-2xl mx-auto space-y-5">
      <div className="flex items-center gap-2">
        <h1 className="text-2xl font-bold text-slate-900">Company Settings</h1>
      </div>
      <p className="text-sm text-slate-500">These details appear on generated Lorry Receipts.</p>
      <form onSubmit={handleSubmit} className="card space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Field label="Company Name" name="name" type="text" required form={form} onChange={handleChange} />
          <Field label="LR Number Prefix" name="lr_prefix" type="text" placeholder="LR" form={form} onChange={handleChange} />
          <Field label="Next LR Sequence" name="next_lr_sequence" type="number" form={form} onChange={handleChange} />
          <Field label="Office Phone" name="phone" type="tel" required form={form} onChange={handleChange} />
          <Field label="GSTIN (optional)" name="gstin" type="text" placeholder="27ABCDE1234F1Z5" form={form} onChange={handleChange} />
        </div>
        <Field label="Office Address" name="address" type="textarea" rows={3} required form={form} onChange={handleChange} />
        <Field label="Terms and Conditions" name="terms_conditions" type="textarea" rows={6} required form={form} onChange={handleChange} />
        <button type="submit" className="btn-primary w-full" disabled={saving}>
          <Save className="w-4 h-4 mr-2" /> {saving ? "Saving..." : "Save Changes"}
        </button>
      </form>

      <div className="card border-slate-200 bg-slate-50 p-4">
        <h2 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2"><Layout className="w-4 h-4" /> Current Values</h2>
        <div className="space-y-1 text-sm">
          <div><span className="font-semibold">Name:</span> {company.name}</div>
          <div><span className="font-semibold">Address:</span> {company.address}</div>
          <div><span className="font-semibold">Phone:</span> {company.phone}</div>
          {company.gstin && <div><span className="font-semibold">GSTIN:</span> {company.gstin}</div>}
          <div><span className="font-semibold">LR Prefix:</span> {company.lr_prefix}</div>
          <div><span className="font-semibold">Next Sequence:</span> {company.next_lr_sequence}</div>
        </div>
      </div>
    </div>
  );
}

function Field({ label, name, type = "text", rows, required, form, onChange }: any) {
  return (
    <div className="space-y-1">
      <label className="label">{label}{required ? " <span className='text-red-500'>*</span>" : ""}</label>
      {type === "textarea" ? (
        <textarea
          name={name}
          rows={rows}
          defaultValue={form[name]}
          className="input"
          onChange={(e) => onChange(name, e.target.value)}
        />
      ) : (
        <input
          type={type}
          name={name}
          defaultValue={form[name]}
          className="input"
          onChange={(e) => onChange(name, e.target.value)}
        />
      )}
    </div>
  );
}
