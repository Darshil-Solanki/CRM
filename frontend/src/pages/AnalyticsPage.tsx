import { Link } from "react-router";

import { useAnalytics } from "../api/queries";
import { BarRow, Card, ErrorMessage, formatMoney } from "../components/ui";

export function AnalyticsPage() {
  const { data, error, isPending } = useAnalytics();

  if (isPending) return <p className="text-sm text-slate-500">Loading…</p>;
  if (error) return <ErrorMessage error={error} />;

  const monthMax = Math.max(0, ...data.revenue_by_month.map((m) => Number(m.revenue)));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-800">Analytics</h1>
        <p className="text-sm text-slate-500">
          {data.scope === "organization"
            ? "All orders in your organization."
            : "Orders for your own customers."}{" "}
          Revenue is the sum of product prices.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Booked revenue" value={formatMoney(data.booked_revenue)} />
        <Stat label="Delivered revenue" value={formatMoney(data.delivered_revenue)} />
        <Stat label="Delivered orders" value={`${data.delivered_orders} of ${data.total_orders}`} />
        <Stat label="Delivery rate" value={`${data.conversion_rate}%`} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Delivered revenue by month (last 12 months)">
          {data.revenue_by_month.length === 0 ? (
            <p className="text-sm text-slate-500">No delivered orders yet.</p>
          ) : (
            <ul className="space-y-3">
              {data.revenue_by_month.map((month) => (
                <BarRow
                  key={month.month}
                  label={`${month.month} · ${month.orders} orders`}
                  value={Number(month.revenue)}
                  max={monthMax}
                  display={formatMoney(month.revenue)}
                />
              ))}
            </ul>
          )}
        </Card>

        <Card title="Top customers by booked revenue">
          {data.top_customers.length === 0 ? (
            <p className="text-sm text-slate-500">No orders yet.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="text-slate-500">
                <tr>
                  <th className="py-2 font-medium">Customer</th>
                  <th className="py-2 text-right font-medium">Orders</th>
                  <th className="py-2 text-right font-medium">Revenue</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.top_customers.map((customer) => (
                  <tr key={customer.customer_id}>
                    <td className="py-2">
                      <Link
                        to={`/customers/${customer.customer_id}`}
                        className="text-sky-700 hover:underline"
                      >
                        {customer.name || `Customer ${customer.customer_id}`}
                      </Link>
                    </td>
                    <td className="py-2 text-right text-slate-600">{customer.orders}</td>
                    <td className="py-2 text-right text-slate-600">
                      {formatMoney(customer.revenue)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      {data.rep_leaderboard && (
        <Card title="Sales rep leaderboard (delivered orders)">
          {data.rep_leaderboard.length === 0 ? (
            <p className="text-sm text-slate-500">No delivered orders yet.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="text-slate-500">
                <tr>
                  <th className="py-2 font-medium">Rep</th>
                  <th className="py-2 text-right font-medium">Delivered</th>
                  <th className="py-2 text-right font-medium">Revenue</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.rep_leaderboard.map((row) => (
                  <tr key={row.rep}>
                    <td className="py-2 text-slate-800">{row.rep}</td>
                    <td className="py-2 text-right text-slate-600">{row.delivered_orders}</td>
                    <td className="py-2 text-right text-slate-600">{formatMoney(row.revenue)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
    </div>
  );
}
