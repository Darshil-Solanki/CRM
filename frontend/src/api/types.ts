export type Role = "admin" | "manager" | "sales";

export interface Me {
  id: number;
  username: string;
  role: Role;
  // null until an administrator adds the user to an organization.
  organization: { id: number; name: string } | null;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export const ORDER_STATUSES = ["Pending", "Out for delivery", "Delivered"] as const;
export type OrderStatus = (typeof ORDER_STATUSES)[number];

export interface Customer {
  id: number;
  name: string;
  phone: string;
  email: string;
  owner: number | null;
  owner_name: string | null;
  date_created: string;
}

export const PRODUCT_CATEGORIES = ["Indoor", "Outdoor"] as const;
export type ProductCategory = (typeof PRODUCT_CATEGORIES)[number];

export interface Product {
  id: number;
  name: string;
  // The API sends decimals as strings to avoid float rounding.
  price: string;
  category: ProductCategory;
  description: string;
  date_created: string;
}

export interface Order {
  id: number;
  customer: number;
  customer_name: string;
  product: number;
  product_name: string;
  status: OrderStatus;
  date_created: string;
}

export const ACTIVITY_KINDS = ["note", "call", "meeting", "task", "email"] as const;
export type ActivityKind = (typeof ACTIVITY_KINDS)[number];

export const ACTIVITY_LABELS: Record<ActivityKind, string> = {
  note: "Note",
  call: "Call",
  meeting: "Meeting",
  task: "Task",
  email: "Email",
};

export interface Activity {
  id: number;
  customer: number;
  kind: ActivityKind;
  subject: string;
  body: string;
  due_at: string | null;
  completed: boolean;
  created_by: number | null;
  created_by_name: string | null;
  date_created: string;
}

export interface DashboardSummary {
  total_customers: number;
  total_orders: number;
  orders_by_status: Record<OrderStatus, number>;
  open_tasks: number;
  overdue_tasks: number;
  recent_orders: Order[];
}

export interface Attachment {
  id: number;
  original_name: string;
  size: number;
  uploaded_by: number | null;
  uploaded_by_name: string | null;
  date_created: string;
}

export interface HistoryEntry {
  date: string;
  change: "created" | "updated" | "deleted";
  user: string | null;
  name: string;
  phone: string;
  email: string;
}

export interface EmailTemplate {
  id: number;
  name: string;
  subject: string;
  body: string;
}

// Money values arrive as strings with two decimals.
export interface Analytics {
  scope: "organization" | "own";
  total_orders: number;
  delivered_orders: number;
  conversion_rate: number;
  booked_revenue: string;
  delivered_revenue: string;
  revenue_by_month: { month: string; revenue: string; orders: number }[];
  top_customers: { customer_id: number; name: string; orders: number; revenue: string }[];
  rep_leaderboard?: { rep: string; delivered_orders: number; revenue: string }[];
}

// Sent over the /ws/orders/ WebSocket whenever an order the user can see changes.
export interface OrderEvent {
  event: "order.updated" | "order.deleted";
  order: {
    id: number;
    customer_id: number;
    customer_name: string;
    product_name: string;
    status: OrderStatus;
  };
}
