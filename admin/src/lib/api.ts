export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    correlation_id?: string;
  };
}

export interface AdminSessionInfo {
  user_id: string;
  display_name: string;
  roles: string[];
  permissions: string[];
  mfa_active: boolean;
  step_up_valid: boolean;
  session_expires_at: string;
  permission_matrix: Record<string, string[]>;
}

export interface PlatformOverview {
  total_shops: number;
  approved_shops: number;
  suspended_shops: number;
  completed_bookings: number;
  cancelled_bookings: number;
  no_show_bookings: number;
  gross_payment_volume: string;
  open_support_tickets: number;
  open_abuse_cases: number;
}

export interface ShopDashboard {
  shop_id: string;
  period_start: string;
  period_end: string;
  completed_bookings: number;
  cancelled_bookings: number;
  no_show_bookings: number;
  gross_revenue: string;
  ledger_verified_revenue: string;
  currency: string;
  popular_services: Array<{
    service_id: string;
    service_name: string;
    booking_count: number;
    revenue: string;
  }>;
  popular_hair_models: Array<{
    model_name: string;
    booking_count: number;
  }>;
  peak_hours: Array<{
    hour_of_day: number;
    booking_count: number;
  }>;
}

export interface PlanVersion {
  id: string;
  plan_code: string;
  version: number;
  commission_rate: string;
  monthly_subscription_fee: string;
  currency: string;
  effective_from: string;
  effective_to: string | null;
  is_active: boolean;
  change_reason: string;
}

export interface ReconciliationDiscrepancy {
  id: string;
  discrepancy_scope: "psp_reconciliation" | "internal_ledger";
  discrepancy_type: string;
  reference_id: string;
  expected_amount: string;
  actual_amount: string;
  delta_amount: string;
  currency: string;
  details: string;
  status: "open" | "resolved" | "dismissed";
}

export interface ReconciliationRun {
  id: string;
  psp_provider: string;
  period_start: string;
  period_end: string;
  psp_total_gross: string;
  internal_payment_total_gross: string;
  internal_ledger_net_total: string;
  psp_discrepancy_count: number;
  ledger_discrepancy_count: number;
  status: string;
  psp_discrepancies: ReconciliationDiscrepancy[];
  ledger_discrepancies: ReconciliationDiscrepancy[];
}

export interface AuditLogItem {
  id: string;
  actor_user_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  correlation_id: string;
  reason: string | null;
  created_at: string;
}

export interface SupportTicketItem {
  id: string;
  category: string;
  subject: string;
  description: string;
  status: string;
  resolution_note: string | null;
  created_at: string;
}

export interface AbuseCaseItem {
  id: string;
  subject_type: string;
  subject_id: string;
  signal_type: string;
  severity: string;
  status: string;
  resolution_note: string | null;
  created_at: string;
}

export interface ExportJobItem {
  id: string;
  export_type: string;
  row_count: number;
  expires_at: string;
  download_url: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function adminFetch<T>(
  path: string,
  token: string,
  init?: RequestInit,
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const errBody = (await res.json().catch(() => null)) as ApiErrorEnvelope | null;
    throw new Error(errBody?.error?.message ?? `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}
