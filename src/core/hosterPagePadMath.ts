/** Cursor arithmetic of the pad-operated hoster page: pure, so that it is tested without a screen. */
export type PadPoint = { x: number; y: number };
export type PadSize = { width: number; height: number };
export const PAD_STEPS = [16, 48, 4];

/** The cursor after a direction of the pad (9 up, 10 down, 11 left, 12 right), kept inside the picture. */
export function movePad(cursor: PadPoint, button: number, size: PadSize, step: number): PadPoint {
  const dx = button === 11 ? -step : button === 12 ? step : 0, dy = button === 9 ? -step : button === 10 ? step : 0;
  return { x: Math.max(0, Math.min(size.width - 1, cursor.x + dx)), y: Math.max(0, Math.min(size.height - 1, cursor.y + dy)) };
}

/** Picture coordinates of a pointer position on the displayed (scaled) picture, or null outside it. */
export function tapPoint(offsetX: number, offsetY: number, shown: PadSize, size: PadSize): PadPoint | null {
  if (!(shown.width > 0) || !(shown.height > 0) || offsetX < 0 || offsetY < 0 || offsetX > shown.width || offsetY > shown.height) return null;
  return { x: Math.min(size.width - 1, Math.round(offsetX * size.width / shown.width)), y: Math.min(size.height - 1, Math.round(offsetY * size.height / shown.height)) };
}
