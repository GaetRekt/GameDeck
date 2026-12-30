import { useLayoutEffect, useRef, useState } from 'react';
import { sectionGroupOf } from './steamDownloadsDetect';
import { readSkin, type Skin } from './steamDownloadsSkin';
import { takeVerifiedSteamFocus } from './core/steamFocus';

/**
 * Where
 * GameDeck's lines go INSIDE Steam's Downloads page, read from the page itself.
 *
 *   hero      — Steam's large header (the « Active » section), when Steam downloads nothing itself;
 *   now       — just before « Up Next », in Steam's scrolled list;
 *   next      — at the end of « Up Next », after Steam's lines (its empty-queue sentence is then hidden by CSS);
 *   scheduled — at the end of « Scheduled » (after « Up Next » with a heading of ours when Steam has none);
 *   completed — at the end of « Completed » (at the end of the list with a heading of ours when Steam has none);
 *   tail      — Steam's sections not found: one GameDeck section at the end of Steam's scrolled content.
 *
 * Each place is an element of ours put beside Steam's (never inside its drag-and-drop lists) and filled by a React
 * portal from the route frame. Steam re-renders: a light observer (child lists only, one pass per frame, our own
 * changes ignored) puts an element back only when it is not where it belongs; a focus it held is given back.
 */
export type HostKey = 'hero' | 'now' | 'next' | 'scheduled' | 'first' | 'completed' | 'tail';   // First — above Steam's « Terminé » list
export const HOST_KEYS: HostKey[] = ['hero', 'now', 'next', 'scheduled', 'first', 'completed', 'tail'];
export const HOST_ATTR = 'data-gd-downloads-host';
export type Layout = { hosts: Record<HostKey, HTMLElement | null>; steamHero: boolean; heading: { scheduled: boolean; completed: boolean }; skin: Skin };
const EMPTY: Layout = { hosts: { hero: null, now: null, next: null, scheduled: null, first: null, completed: null, tail: null }, steamHero: false, heading: { scheduled: false, completed: false }, skin: { row: null, head: null } };

const shown = (el: Element | null | undefined): el is HTMLElement => {
  if (!el) return false;
  const r = (el as HTMLElement).getBoundingClientRect();
  return r.width > 0 && r.height > 0;
};

/** Steam's sections on the page: [up next, scheduled, completed] (null when not drawn), their list, the header zone. */
export function readDownloadsPage(page: HTMLElement) {
  const sections: (HTMLElement | null)[] = [null, null, null];
  const headings: (HTMLElement | null)[] = [null, null, null];
  for (const h3 of Array.from(page.querySelectorAll<HTMLElement>('h3'))) {
    if (h3.closest(`[${HOST_ATTR}]`) || !shown(h3)) continue;
    const label = h3.firstElementChild?.firstElementChild?.textContent || h3.textContent || '';
    const g = sectionGroupOf(label);
    if (g >= 0 && !sections[g] && h3.parentElement) { sections[g] = h3.parentElement; headings[g] = h3; }
  }
  const list = (sections.find(Boolean) || null)?.parentElement || null;
  let zone: HTMLElement | null = null;
  for (let b: HTMLElement | null = list; b && b !== page && !zone; b = b.parentElement)
    for (let s = b.previousElementSibling as HTMLElement | null; s && !zone; s = s.previousElementSibling as HTMLElement | null)
      if (s.getBoundingClientRect().height >= 100) zone = s;
  const steamHero = !!zone && Array.from(zone.querySelectorAll('[role="button"],img')).some(el => !el.closest(`[${HOST_ATTR}]`));
  // A line of Steam's queue to read its classes from — never its large header, which is the same line enlarged.
  const line = Array.from(page.querySelectorAll<HTMLElement>('[role="listitem"] > [role="button"]')).find(el => !el.closest(`[${HOST_ATTR}]`) && !zone?.contains(el) && !!el.querySelector('button')) || null;
  return { sections, headings, list, zone, steamHero, line };
}

const after = (section: HTMLElement) => section.querySelector<HTMLElement>(':scope > [role="list"]') || section.lastElementChild as HTMLElement | null;

function put(host: HTMLElement, parent: HTMLElement | null, before: Node | null) {
  if (!parent) { if (host.isConnected) host.remove(); return; }
  if (host.parentNode === parent && (before === host || (before ? host.nextSibling === before : !host.nextSibling))) return;
  const doc = host.ownerDocument, focused = doc.activeElement as HTMLElement | null, held = !!focused && host.contains(focused);
  parent.insertBefore(host, before);
  if (held && focused?.isConnected) takeVerifiedSteamFocus(focused);
}

/** Puts each host where it belongs on this page; the layout found. */
export function placeHosts(page: HTMLElement, hosts: Record<HostKey, HTMLElement>, store: Storage | null): Layout {
  const { sections: [up, scheduled, completed], headings, list, zone, steamHero, line } = readDownloadsPage(page);
  const listAfter = (s: HTMLElement) => after(s)?.nextSibling ?? null;
  // The same inset as Steam's own lines (its list is narrower than its section).
  // Measured on one of Steam's lines (its left in its section), else on the padding of « Up Next »'s list.
  const lineLeft = (() => {
    const section = line?.closest('[role="list"]')?.parentElement, list = up && after(up);
    if (line && section) return line.getBoundingClientRect().left - section.getBoundingClientRect().left;
    if (!list || !up) return null;
    return list.getBoundingClientRect().left - up.getBoundingClientRect().left + (parseFloat(list.ownerDocument.defaultView?.getComputedStyle(list).paddingLeft || '0') || 0);
  })();
  const inset = lineLeft === null ? '' : `${Math.max(0, Math.round(lineLeft))}px`;
  if (inset) for (const host of Object.values(hosts)) if (host.style.getPropertyValue('--gd-dl-inset') !== inset) host.style.setProperty('--gd-dl-inset', inset);
  put(hosts.hero, zone, null);
  put(hosts.now, up && list ? list : null, up);
  put(hosts.next, up, up ? listAfter(up) : null);
  if (scheduled) put(hosts.scheduled, scheduled, listAfter(scheduled));
  else put(hosts.scheduled, up && list ? list : null, up?.nextSibling ?? null);
  if (completed) { put(hosts.first, completed, after(completed)); put(hosts.completed, completed, listAfter(completed)); }
  else { put(hosts.first, null, null); put(hosts.completed, up && list ? list : null, null); }
  // Nothing recognised: the end of Steam's scrolled content, never a block fixed over the page.
  const scroller = list || Array.from(page.querySelectorAll<HTMLElement>('div')).slice(0, 200).find(el => /(auto|scroll)/.test(el.ownerDocument.defaultView?.getComputedStyle(el).overflowY || '')) || page;
  put(hosts.tail, up ? null : scroller, null);
  return { hosts: { ...hosts, hero: zone ? hosts.hero : null, now: up ? hosts.now : null, next: up ? hosts.next : null, scheduled: up ? hosts.scheduled : null, first: completed ? hosts.first : null, completed: up ? hosts.completed : null, tail: up ? null : hosts.tail },
    steamHero, heading: { scheduled: !scheduled, completed: !completed }, skin: readSkin(headings[0] || headings.find(Boolean) || null, line, store) };
}

const signature = (l: Layout) => [HOST_KEYS.map(k => l.hosts[k] ? 1 : 0).join(''), l.steamHero, l.heading.scheduled, l.heading.completed, JSON.stringify(l.skin)].join('|');

export function useDownloadsLayout(pageRef: { current: HTMLElement | null }): Layout {
  const [layout, setLayout] = useState<Layout>(EMPTY);
  const last = useRef('');
  useLayoutEffect(() => {
    const page = pageRef.current, doc = page?.ownerDocument, win = doc?.defaultView;
    if (!page || !doc || !win) return;
    const hosts = Object.fromEntries(HOST_KEYS.map(key => {
      const host = doc.createElement('div');
      host.setAttribute(HOST_ATTR, key); host.className = `gd-dl-host gd-dl-host-${key}`;
      return [key, host];
    })) as unknown as Record<HostKey, HTMLElement>;
    let store: Storage | null = null; try { store = win.localStorage; } catch {}
    let frame = 0;
    const run = () => {
      frame = 0;
      const next = placeHosts(page, hosts, store), sig = signature(next);
      if (sig !== last.current) { last.current = sig; setLayout(next); }
    };
    const schedule = (records?: MutationRecord[]) => {
      if (records && records.every(r => (r.target as HTMLElement).closest?.(`[${HOST_ATTR}]`))) return;
      if (!frame) frame = win.requestAnimationFrame(run);
    };
    const Obs = (win as any).MutationObserver || MutationObserver, observer = new Obs(schedule);
    observer.observe(page, { childList: true, subtree: true });
    run();
    return () => { observer.disconnect(); if (frame) win.cancelAnimationFrame(frame); for (const host of Object.values(hosts)) host.remove(); last.current = ''; setLayout(EMPTY); };
  }, []);
  return layout;
}
