import { ORDER_STATUSES, type Order, type OrderStatus } from "../api/types";

export type Board = Record<OrderStatus, Order[]>;

export function groupByStatus(orders: Order[]): Board {
  const board = Object.fromEntries(ORDER_STATUSES.map((s) => [s, [] as Order[]])) as Board;
  for (const order of orders) {
    board[order.status].push(order);
  }
  return board;
}

// Returns a new list with one order's status changed. Used for optimistic updates,
// so the card moves before the server confirms the change.
export function moveOrder(orders: Order[], id: number, status: OrderStatus): Order[] {
  return orders.map((order) => (order.id === id ? { ...order, status } : order));
}

// The column one step before or after `status`, or null at either end of the board.
export function adjacentStatus(status: OrderStatus, step: -1 | 1): OrderStatus | null {
  return ORDER_STATUSES[ORDER_STATUSES.indexOf(status) + step] ?? null;
}
