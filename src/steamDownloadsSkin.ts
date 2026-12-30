/**
 * GameDeck's lines on Steam's Downloads page wear the classes Steam gives its own lines.
 *
 * Steam's classes are hashed per build, so they are read from the page, never written here: from a line of Steam's
 * queue (any section) and from the heading of « Up Next », always drawn. The same classes give the same sizes, the
 * same focus (Steam draws it on `.gpfocus`, which its navigation puts on our line too) and the theme's colours.
 * A page with no Steam line to read from reuses the last line read with the same build (same heading class);
 * without any, `skin.row` is empty and GameDeck's own copy of the measured layout applies (steamDownloadsStyles.ts).
 * No import: the bench loads this file as it is.
 */
export type RowSkin = { row: string; inner: string; grid: string; capsule: string; text: string; textCol: string; titleLine: string; titleBox: string; subLine: string; sub: string; date: string; buttons: string; buttonBox: string; buttonWrap: string; button: string };
export type HeadSkin = { h3: string; labelBox: string; label: string; count: string; line: string };
export type Skin = { row: RowSkin | null; head: HeadSkin | null };

const STATE = /^(gpfocus|gpfocuswithin|Focusable|Panel)$/;
const own = (el: Element | null | undefined) => !el ? '' : String((el as HTMLElement).className || '').split(/\s+/).filter(c => c && !STATE.test(c) && !c.startsWith('gd-')).join(' ');
const KEY = 'gamedeck.downloads.skin';
let memory: { build: string; row: RowSkin } | null = null;

function readRow(line: HTMLElement): RowSkin | null {
  const inner = line.firstElementChild, grid = inner?.firstElementChild, [capsule, text, buttons] = Array.from(grid?.children || []);
  const textCol = text?.children[0], titleLine = textCol?.children[0], subLine = textCol?.children[1], date = text?.children[1];
  const buttonBox = buttons?.firstElementChild, buttonWrap = buttonBox?.firstElementChild, button = buttonWrap?.querySelector('button');
  const skin: RowSkin = { row: own(line), inner: own(inner), grid: own(grid), capsule: own(capsule), text: own(text), textCol: own(textCol), titleLine: own(titleLine),
    titleBox: own(titleLine?.firstElementChild), subLine: own(subLine), sub: own(subLine?.firstElementChild), date: own(date), buttons: own(buttons), buttonBox: own(buttonBox), buttonWrap: own(buttonWrap), button: own(button) };
  return skin.row && skin.inner && skin.grid && skin.titleBox && skin.button ? skin : null;
}

function readHead(h3: HTMLElement | null): HeadSkin | null {
  const box = h3?.firstElementChild, [label, count] = Array.from(box?.children || []);
  if (!h3 || !box || !label) return null;
  return { h3: own(h3), labelBox: own(box), label: own(label), count: own(count), line: own(box.nextElementSibling) };
}

/** Classes of Steam's own line and section heading on this page; `line` is any of Steam's queue lines, if one is drawn. */
export function readSkin(heading: HTMLElement | null, line: HTMLElement | null, store: Storage | null = null): Skin {
  const head = readHead(heading), build = head?.h3 || '';
  let row = line ? readRow(line) : null;
  try {
    if (!memory && store) memory = JSON.parse(store.getItem(KEY) || 'null');
    if (row && build) { if (memory?.build !== build || JSON.stringify(memory.row) !== JSON.stringify(row)) { memory = { build, row }; store?.setItem(KEY, JSON.stringify(memory)); } }
    else if (!row && memory && memory.build === build) row = memory.row;
  } catch { /* A private or full storage only loses the memory. */ }
  return { row, head };
}

