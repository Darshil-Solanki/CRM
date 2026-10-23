import { KeyboardCode, type KeyboardCoordinateGetter } from "@dnd-kit/core";

import type { Order, OrderStatus } from "../api/types";
import { adjacentStatus } from "./board";

// Keyboard dragging on the board. dnd-kit's default moves a card 25 px per arrow key,
// which takes a dozen presses to reach the next column; this jumps a whole column.
// Right/Down go to the next status, Left/Up to the previous one, so it works both
// with columns side by side and stacked on narrow screens.

const STEPS: Partial<Record<string, -1 | 1>> = {
  [KeyboardCode.Right]: 1,
  [KeyboardCode.Down]: 1,
  [KeyboardCode.Left]: -1,
  [KeyboardCode.Up]: -1,
};

// Space or Enter drops. Tab cancels instead of dropping, so tabbing away mid-move
// never changes a status by accident.
export const keyboardCodes = {
  start: [KeyboardCode.Space, KeyboardCode.Enter],
  cancel: [KeyboardCode.Esc, KeyboardCode.Tab],
  end: [KeyboardCode.Space, KeyboardCode.Enter],
};

// Space between a column's top edge and the card, so it lands below the heading.
const TOP_OFFSET = 40;

export const columnCoordinates: KeyboardCoordinateGetter = (event, { context }) => {
  const step = STEPS[event.code];
  if (step === undefined) return undefined;
  event.preventDefault();

  const order = context.active?.data.current?.order as Order | undefined;
  const current = (context.over?.id ?? order?.status) as OrderStatus | undefined;
  const target = current && adjacentStatus(current, step);
  const rect = target && context.droppableRects.get(target);
  const card = context.collisionRect;
  if (!rect || !card) return undefined;

  // Centre the card horizontally in the target column, just below its heading.
  return { x: rect.left + (rect.width - card.width) / 2, y: rect.top + TOP_OFFSET };
};
