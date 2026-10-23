import { Link } from "react-router";

import { useDashboard } from "../api/queries";
import { ORDER_STATUSES } from "../api/types";
import { BarRow, Card, ErrorMessage, StatusBadge } from "../components/ui";

export function DashboardPage() {
  const { data, error, isPending } = useDashboard();

  if (isPending) return <p className="text-sm text-slate-500">Loading…</p>;
  if (error) return <ErrorMessage error={error} />;

  const { total_customers, total_orders, orders_by_status, recent_orders } = data;
  const largest = Math.max(1, ...ORDER_STATUSES.map((s) => orders_by_status[s]));

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Customers" value={total_customers} />
        <Stat label="Orders" value={total_orders} />
        <Stat label="Pending" value={orders_by_status.Pending} />
        <Stat label="Delivered" value={orders_by_status.Delivered} />
        <Stat label="Open tasks" value={data.open_tasks} />
        <Stat label="Overdue tasks" value={data.overdue_tasks} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Orders by status">
          <ul className="space-y-3">
            {ORDER_STATUSES.map((status) => (
              <BarRow key={status} label={status} value={orders_by_status[status]} max={largest} />
            ))}
          </ul>
        </Card>

        <Card title="Recent orders">
          {recent_orders.length === 0 ? (
            <p className="text-sm text-slate-500">No orders yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {recent_orders.map((order) => (
                <li key={order.id} className="flex items-center justify-between py-2">
                  <Link
                    to={`/customers/${order.customer}`}
                    className="text-sky-700 hover:underline"
                  >
                    {order.customer_name}
                  </Link>
                  <span className="text-slate-600">{order.product_name}</span>
                  <StatusBadge status={order.status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-3xl font-semibold text-slate-900">{value}</p>
    </div>
  );
}
