import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";

import {
  useCreateOrder,
  useCustomer,
  useCustomerOrders,
  useDeleteOrder,
  useChangeOrderStatus,
  useProducts,
} from "../api/queries";
import { ORDER_STATUSES, type OrderStatus } from "../api/types";
import { AttachmentsCard, CustomerHeader, HistoryCard } from "../components/CustomerPanels";
import { Timeline } from "../components/Timeline";
import {
  Card,
  ErrorMessage,
  StatusBadge,
  buttonClass,
  dangerButtonClass,
  inputClass,
} from "../components/ui";

export function CustomerPage() {
  const params = useParams();
  const customerId = Number(params.id);
  const customer = useCustomer(customerId);
  const orders = useCustomerOrders(customerId);

  if (customer.isPending) return <p className="text-sm text-slate-500">Loading…</p>;
  if (customer.error) return <ErrorMessage error={customer.error} />;

  return (
    <div className="space-y-6">
      <div>
        <Link to="/customers" className="text-sm text-sky-700 hover:underline">
          ← Customers
        </Link>
        <div className="mt-1">
          <CustomerHeader customer={customer.data} />
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card title={`Orders (${orders.data?.count ?? 0})`}>
            {orders.isPending ? (
              <p className="text-sm text-slate-500">Loading…</p>
            ) : orders.error ? (
              <ErrorMessage error={orders.error} />
            ) : orders.data.results.length === 0 ? (
              <p className="text-sm text-slate-500">No orders for this customer yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {orders.data.results.map((order) => (
                  <OrderRow
                    key={order.id}
                    id={order.id}
                    product={order.product_name}
                    status={order.status}
                  />
                ))}
              </ul>
            )}
          </Card>
        </div>
        <NewOrderCard customerId={customerId} />
      </div>

      <Timeline customerId={customerId} hasEmail={Boolean(customer.data.email)} />

      <div className="grid gap-6 lg:grid-cols-2">
        <AttachmentsCard customerId={customerId} />
        <HistoryCard customerId={customerId} />
      </div>
    </div>
  );
}

function OrderRow({ id, product, status }: { id: number; product: string; status: OrderStatus }) {
  const changeStatus = useChangeOrderStatus();
  const deleteOrder = useDeleteOrder();

  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
      <span className="font-medium text-slate-800">{product}</span>
      <div className="flex items-center gap-3">
        <select
          aria-label={`Status for order ${id}`}
          className="rounded border border-slate-300 px-2 py-1 text-sm"
          value={status}
          disabled={changeStatus.isPending}
          onChange={(e) => changeStatus.mutate({ id, status: e.target.value as OrderStatus })}
        >
          {ORDER_STATUSES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <StatusBadge status={status} />
        <button
          className={dangerButtonClass}
          disabled={deleteOrder.isPending}
          onClick={() => {
            if (window.confirm("Delete this order?")) deleteOrder.mutate(id);
          }}
        >
          Delete
        </button>
      </div>
      <div className="w-full">
        <ErrorMessage error={changeStatus.error ?? deleteOrder.error} />
      </div>
    </li>
  );
}

function NewOrderCard({ customerId }: { customerId: number }) {
  const products = useProducts();
  const createOrder = useCreateOrder(customerId);
  const [productId, setProductId] = useState("");
  const [status, setStatus] = useState<OrderStatus>("Pending");

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!productId) return;
    createOrder.mutate(
      { product: Number(productId), status },
      { onSuccess: () => setProductId("") },
    );
  }

  return (
    <Card title="New order">
      {products.error ? (
        <ErrorMessage error={products.error} />
      ) : (
        <form onSubmit={handleSubmit} className="space-y-3">
          <select
            className={inputClass}
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            required
          >
            <option value="">Choose a product</option>
            {products.data?.results.map((product) => (
              <option key={product.id} value={product.id}>
                {product.name} ({product.price})
              </option>
            ))}
          </select>
          <select
            className={inputClass}
            value={status}
            onChange={(e) => setStatus(e.target.value as OrderStatus)}
          >
            {ORDER_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <ErrorMessage error={createOrder.error} />
          <button className={buttonClass} disabled={createOrder.isPending} type="submit">
            Create order
          </button>
        </form>
      )}
    </Card>
  );
}
