import type { SensorContext } from "@dnd-kit/core";
import { describe, expect, it } from "vitest";

import type { Order } from "../api/types";
import { columnCoordinates } from "./keyboard";

// Three 300 px columns side by side, 20 px apart, and a 260 px wide card.
const rect = (left: number) => ({
  left,
  top: 100,
  width: 300,
  height: 400,
  right: left + 300,
  bottom: 500,
});
const droppableRects = new Map([
  ["Pending", rect(0)],
  ["Out for delivery", rect(320)],
  ["Delivered", rect(640)],
]);
const order = { id: 1, status: "Pending" } as Order;

function move(code: string, over: string | null = null) {
  const context = {
    active: { id: 1, data: { current: { order } } },
    over: over && { id: over },
    collisionRect: { left: 20, top: 140, width: 260, height: 80 },
    droppableRects,
  } as unknown as SensorContext;
  const event = new KeyboardEvent("keydown", { code });
  return columnCoordinates(event, { active: 1, context, currentCoordinates: { x: 20, y: 140 } });
}

describe("columnCoordinates", () => {
  it("jumps to the middle of the next column, below its heading", () => {
    expect(move("ArrowRight")).toEqual({ x: 340, y: 140 });
    expect(move("ArrowDown")).toEqual({ x: 340, y: 140 });
  });

  it("starts from the column the card is over, not where it came from", () => {
    expect(move("ArrowRight", "Out for delivery")).toEqual({ x: 660, y: 140 });
    expect(move("ArrowLeft", "Out for delivery")).toEqual({ x: 20, y: 140 });
  });

  it("stays put at the edge of the board and ignores other keys", () => {
    expect(move("ArrowLeft")).toBeUndefined();
    expect(move("ArrowRight", "Delivered")).toBeUndefined();
    expect(move("KeyA")).toBeUndefined();
  });
});
