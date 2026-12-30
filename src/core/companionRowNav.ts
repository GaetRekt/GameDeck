/**
 * The row of Steam's Play button, where GameDeck draws its own action beside it.
 *
 * Steam's order of that row does not know the GameDeck action: → from Play is carried to it by GameDeck, but ← from
 * the first of Steam's controls on the right went straight to Play, over the action drawn in between. Steam is left to move first; when it lands on Play from the right of the action, the action takes
 * the focus. No dependency: the bench loads this file as it is.
 */

/** Whether `target` is drawn to the right of `action`, on the same row. */
export function rightOnSameRow(target: any, action: any): boolean {
  try {
    const t = target.getBoundingClientRect(), a = action.getBoundingClientRect();
    if (!(t.width > 0) || !(a.width > 0) || t.left < a.right - 4) return false;
    return Math.min(t.bottom, a.bottom) - Math.max(t.top, a.top) > Math.min(t.height, a.height) / 2;
  } catch { return false; }
}

/**
 * A ← press on `target`: whether the GameDeck action should be given the focus once Steam has moved.
 * `landed` is where Steam put the focus; `isPlay` tells whether an element is the Play button or inside it.
 */
export function actionSkippedOnLeft(target: any, lastAction: any, inHost: boolean, landed: any, isPlay: (el: any) => boolean): boolean {
  if (!target || !lastAction || inHost || isPlay(target) || !rightOnSameRow(target, lastAction)) return false;
  return !!landed && isPlay(landed);
}
