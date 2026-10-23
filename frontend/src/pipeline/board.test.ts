import { describe, expect, it } from "vitest";

import type { Order } from "../api/types";
import { adjacentStatus, groupByStatus, moveOrder } from "./board";

const order = (id: number, status: Order["status"]): Order => ({
  id,
  customer: 1,
  customer_name: "Acme",
  product: 1,
  product_name: "Monitor",
  status,
  date_created: "2026-01-01T00:00:00Z",
});

describe("groupByStatus", () => {
  it("places each order in its status column and keeps empty columns", () => {
    const board = groupByStatus([order(1, "Pending"), order(2, "Delivered")]);

    expect(board.Pending.map((o) => o.id)).toEqual([1]);
    expect(board.Delivered.map((o) => o.id)).toEqual([2]);
    expect(board["Out for delivery"]).toEqual([]);
  });
});

describe("moveOrder", () => {
  it("changes only the matching order and does not mutate the input", () => {
    const original = [order(1, "Pending"), order(2, "Pending")];

    const moved = moveOrder(original, 2, "Delivered");

    expect(moved[1].status).toBe("Delivered");
    expect(moved[0].status).toBe("Pending");
    expect(original[1].status).toBe("Pending");
  });
});

describe("adjacentStatus", () => {
  it("steps through the columns in board order and stops at the ends", () => {
    expect(adjacentStatus("Pending", 1)).toBe("Out for delivery");
    expect(adjacentStatus("Out for delivery", 1)).toBe("Delivered");
    expect(adjacentStatus("Out for delivery", -1)).toBe("Pending");
    expect(adjacentStatus("Delivered", 1)).toBeNull();
    expect(adjacentStatus("Pending", -1)).toBeNull();
  });
});
