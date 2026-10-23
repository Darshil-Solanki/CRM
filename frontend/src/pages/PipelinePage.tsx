import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type Announcements,
  type DragEndEvent,
} from "@dnd-kit/core";
import { useState } from "react";
import { Link } from "react-router";

import { useChangeOrderStatus, usePipelineOrders } from "../api/queries";
import { ORDER_STATUSES, type Order, type OrderStatus } from "../api/types";
import { ErrorMessage, inputClass } from "../components/ui";
import { groupByStatus } from "../pipeline/board";
import { columnCoordinates, keyboardCodes } from "../pipeline/keyboard";
import {
  DEFAULT_RANGE,
  RANGE_PRESETS,
  isValidRange,
  rangeQuery,
  type DateRange,
  type RangePreset,
} from "../pipeline/dateRange";

export function PipelinePage() {
  const [range, setRange] = useState<DateRange>(DEFAULT_RANGE);
  // An invalid custom range keeps showing the last valid one.
  const [appliedRange, setAppliedRange] = useState<DateRange>(DEFAULT_RANGE);
  const { data, error, isPending, isPlaceholderData } = usePipelineOrders(rangeQuery(appliedRange));
  const changeStatus = useChangeOrderStatus();

  // Pointer sensor waits for a small move so clicks on links still work.
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    // Instant scrolling: when columns are stacked, a smooth scroll to the next column
    // takes about half a second, and a quick drop or a second arrow press before it
    // ends would land in the wrong column.
    useSensor(KeyboardSensor, {
      coordinateGetter: columnCoordinates,
      keyboardCodes,
      scrollBehavior: "auto",
    }),
  );

  function changeRange(next: DateRange) {
    setRange(next);
    if (isValidRange(next)) setAppliedRange(next);
  }

  if (isPending) return <p className="text-sm text-slate-500">Loading…</p>;
  if (error) return <ErrorMessage error={error} />;

  const board = groupByStatus(data.results);

  function moveTo(order: Order, status: OrderStatus) {
    if (order.status !== status) changeStatus.mutate({ id: order.id, status });
  }

  function handleDragEnd(event: DragEndEvent) {
    if (!event.over) return;
    const order = event.active.data.current?.order as Order | undefined;
    if (order) moveTo(order, event.over.id as OrderStatus);
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-800">Order pipeline</h1>
        <p className="text-sm text-slate-500">
          Drag an order to another column, or pick a status on its card. Changes by other users
          appear automatically.
        </p>
        <p className="text-xs text-slate-500">
          Keyboard: Tab to a card, Space or Enter to pick it up, arrow keys to move it one column,
          Space or Enter to drop it, Escape to cancel.
        </p>
      </div>

      <DateRangeFilter range={range} onChange={changeRange} />
      <p className={`text-sm text-slate-500 ${isPlaceholderData ? "opacity-50" : ""}`}>
        {data.count} {data.count === 1 ? "order" : "orders"} created in this period.
      </p>

      <ErrorMessage error={changeStatus.error} />

      <DndContext
        sensors={sensors}
        onDragEnd={handleDragEnd}
        accessibility={{ announcements, screenReaderInstructions }}
      >
        <div className="grid gap-4 md:grid-cols-3">
          {ORDER_STATUSES.map((status) => (
            <Column key={status} status={status} orders={board[status]} onMove={moveTo} />
          ))}
        </div>
      </DndContext>
    </div>
  );
}

function DateRangeFilter({
  range,
  onChange,
}: {
  range: DateRange;
  onChange: (range: DateRange) => void;
}) {
  const valid = isValidRange(range);
  return (
    <div className="flex flex-wrap items-end gap-3">
      <label className="text-sm text-slate-600">
        Created
        <select
          className={`${inputClass} mt-1`}
          value={range.preset}
          onChange={(e) => onChange({ ...range, preset: e.target.value as RangePreset })}
        >
          {RANGE_PRESETS.map((preset) => (
            <option key={preset.value} value={preset.value}>
              {preset.label}
            </option>
          ))}
        </select>
      </label>
      {range.preset === "custom" && (
        <>
          <label className="text-sm text-slate-600">
            From
            <input
              type="date"
              className={`${inputClass} mt-1`}
              value={range.from}
              max={range.to || undefined}
              onChange={(e) => onChange({ ...range, from: e.target.value })}
            />
          </label>
          <label className="text-sm text-slate-600">
            To
            <input
              type="date"
              className={`${inputClass} mt-1`}
              value={range.to}
              min={range.from || undefined}
              onChange={(e) => onChange({ ...range, to: e.target.value })}
            />
          </label>
        </>
      )}
      {!valid && (
        <p className="text-sm text-red-700">The start date must be on or before the end date.</p>
      )}
    </div>
  );
}

type MoveOrder = (order: Order, status: OrderStatus) => void;

// What screen readers hear while a card is dragged; dnd-kit's defaults only say ids.
const screenReaderInstructions = {
  draggable:
    "To change the status, press Space or Enter to pick up the order, the arrow keys to " +
    "move it to another column, and Space or Enter to drop it. Press Escape to cancel.",
};

const announcements: Announcements = {
  onDragStart: ({ active }) => `Picked up order for ${describe(active.data.current)}.`,
  onDragOver: ({ over }) => (over ? `Over ${String(over.id)}.` : "Not over a column."),
  onDragEnd: ({ active, over }) =>
    over
      ? `Order for ${describe(active.data.current)} moved to ${String(over.id)}.`
      : "Order dropped outside the board. Status not changed.",
  onDragCancel: () => "Move cancelled. Status not changed.",
};

function describe(data: { order?: Order } | undefined): string {
  return data?.order ? `${data.order.customer_name}, ${data.order.product_name}` : "this customer";
}

function Column({
  status,
  orders,
  onMove,
}: {
  status: OrderStatus;
  orders: Order[];
  onMove: MoveOrder;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: status });

  return (
    <div
      ref={setNodeRef}
      className={`flex min-h-64 flex-col rounded-lg p-3 ${isOver ? "bg-sky-100" : "bg-slate-200/60"}`}
    >
      <h2 className="mb-3 flex items-center justify-between text-sm font-semibold text-slate-700">
        {status}
        <span className="rounded bg-white px-2 py-0.5 text-xs text-slate-600">{orders.length}</span>
      </h2>
      <div className="space-y-2">
        {orders.map((order) => (
          <OrderCard key={order.id} order={order} onMove={onMove} />
        ))}
      </div>
    </div>
  );
}

function OrderCard({ order, onMove }: { order: Order; onMove: MoveOrder }) {
  const { setNodeRef, setActivatorNodeRef, attributes, listeners, transform, isDragging } =
    useDraggable({ id: order.id, data: { order } });

  // The card itself is the drag handle for the keyboard, so Enter on the customer link
  // and keys in the status dropdown do their own job instead of starting a drag.
  function cardRef(node: HTMLElement | null) {
    setNodeRef(node);
    setActivatorNodeRef(node);
  }

  const style = transform
    ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` }
    : undefined;

  return (
    <div
      ref={cardRef}
      style={style}
      {...attributes}
      {...listeners}
      className={`cursor-grab rounded bg-white p-3 text-sm shadow-sm ring-1 ring-slate-200 ${
        isDragging ? "opacity-70" : ""
      }`}
    >
      <Link
        to={`/customers/${order.customer}`}
        className="font-medium text-sky-700 hover:underline"
        onPointerDown={(e) => e.stopPropagation()}
      >
        {order.customer_name}
      </Link>
      <p className="text-slate-600">{order.product_name}</p>
      <select
        aria-label={`Status of the order for ${order.customer_name}`}
        className="mt-2 w-full rounded border border-slate-300 px-2 py-1 text-xs text-slate-700"
        value={order.status}
        onPointerDown={(e) => e.stopPropagation()}
        onChange={(e) => onMove(order, e.target.value as OrderStatus)}
      >
        {ORDER_STATUSES.map((status) => (
          <option key={status} value={status}>
            {status}
          </option>
        ))}
      </select>
    </div>
  );
}
