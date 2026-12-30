/** Steam draws its button legend over the bottom of the page, and scrolls a focused control only into the page's
 * scroller, which runs under the legend: a GameDeck block entered at the bottom of the screen stayed hidden behind it.
 * The block is brought up until its bottom clears the legend (8 % of the height, the legend and a margin). */
export function keepAboveLegend(root: HTMLElement): number {
  const view = root.ownerDocument?.defaultView;
  if (!view) return 0;
  const limit = view.innerHeight - Math.round(view.innerHeight * 0.08);
  const r = root.getBoundingClientRect();
  const over = Math.min(Math.ceil(r.bottom - limit), Math.max(0, Math.floor(r.top - 8)));
  if (over <= 0) return 0;
  for (let el = root.parentElement; el; el = el.parentElement) {
    const style = view.getComputedStyle(el);
    if (/(auto|scroll)/.test(style.overflowY) && el.scrollHeight > el.clientHeight) {
      const before = el.scrollTop;
      el.scrollTop = before + over;
      return el.scrollTop - before;
    }
  }
  return 0;
}
