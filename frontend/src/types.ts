export type PaymentType = "To Pay" | "Paid" | "To Be Billed";
export type GstPaidBy = "Consignor" | "Consignee" | "GTA RCM";
export type LRStatus = "Booked" | "Dispatched" | "In Transit" | "Out for Delivery" | "Delivered" | "Delivery Exception";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  company_id: number;
  created_at: string;
  updated_at: string;
}

export interface Company {
  id: number;
  name: string;
  logo_url: string | null;
  address: string;
  phone: string;
  gstin: string | null;
  lr_prefix: string;
  next_lr_sequence: number;
  terms_conditions: string;
  created_at: string;
  updated_at: string;
}

export interface LorryReceipt {
  id: number;
  lr_number: string;
  booking_date: string;
  payment_type: PaymentType;
  gst_invoice_number: string | null;
  eway_bill_number: string | null;
  declared_goods_value: number | null;
  gst_paid_by: GstPaidBy;
  consignor_name: string;
  consignor_address: string;
  consignor_phone: string | null;
  consignor_gstin: string | null;
  consignee_name: string;
  consignee_address: string;
  consignee_phone: string | null;
  consignee_gstin: string | null;
  origin: string;
  destination: string;
  vehicle_number: string | null;
  driver_name: string | null;
  driver_phone: string | null;
  goods_description: string;
  packages_count: number;
  actual_weight: number;
  charged_weight: number | null;
  freight_amount: number;
  additional_charges: number | null;
  remarks: string | null;
  is_draft: boolean;
  status: LRStatus;
  tracking_token: string | null;
  estimated_delivery_date: string | null;
  finalized_at: string | null;
  company_id: number;
  created_by_id: number;
  created_at: string;
  updated_at: string;
}

export interface LorryReceiptListItem {
  id: number;
  lr_number: string;
  booking_date: string;
  payment_type: PaymentType;
  consignor_name: string;
  consignee_name: string;
  vehicle_number: string | null;
  origin: string;
  destination: string;
  status: LRStatus;
  freight_amount: number;
  created_at: string;
}

export interface StatusHistory {
  id: number;
  previous_status: LRStatus | null;
  new_status: LRStatus;
  location: string | null;
  remarks: string | null;
  updated_by: string;
  created_at: string;
}

export interface TrackingShipment {
  lr_number: string;
  booking_date: string;
  origin: string;
  destination: string;
  vehicle_number: string | null;
  status: LRStatus;
  last_update_time: string | null;
  estimated_delivery_date: string | null;
  company_name: string;
  company_phone: string;
  status_history: StatusHistory[];
}

export interface DashboardStats {
  total_lrs: number;
  in_transit: number;
  delivered: number;
  awaiting_dispatch: number;
}

export interface WhatsAppShare {
  phone: string;
  message: string;
  whatsapp_url: string;
  note: string;
}

export interface CreateLRInput {
  booking_date: string;
  payment_type: PaymentType;
  gst_invoice_number?: string;
  eway_bill_number?: string;
  declared_goods_value?: number;
  gst_paid_by?: GstPaidBy;
  consignor_name: string;
  consignor_address: string;
  consignor_phone?: string;
  consignor_gstin?: string;
  consignee_name: string;
  consignee_address: string;
  consignee_phone?: string;
  consignee_gstin?: string;
  origin: string;
  destination: string;
  vehicle_number?: string;
  driver_name?: string;
  driver_phone?: string;
  goods_description: string;
  packages_count: number;
  actual_weight: number;
  charged_weight?: number;
  freight_amount: number;
  additional_charges?: number;
  remarks?: string;
  estimated_delivery_date?: string;
}
