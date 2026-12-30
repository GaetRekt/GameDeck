/** An answer asked again and again (transfers, jobs, the console's state) is a new object each time, the same one most of
 * the time: kept as state as it came, it drew the whole screen again for nothing. `useKept` is useState for such an answer:
 * the value held stays — the same object — while the new one says the same thing. */
import { useRef, useState } from 'react';

/** Whether two answers of the backend (plain JSON values) say the same thing. */
export function sameData(a: any, b: any): boolean {
  if (a === b) return true;
  if (typeof a !== 'object' || typeof b !== 'object' || !a || !b) return typeof a === 'number' && typeof b === 'number' && a !== a && b !== b;
  const list = Array.isArray(a);
  if (list !== Array.isArray(b)) return false;
  if (list) {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (!sameData(a[i], b[i])) return false;
    return true;
  }
  const proto = Object.getPrototypeOf(a);
  if (proto !== Object.getPrototypeOf(b) || (proto !== null && proto.constructor?.name !== 'Object')) return false;   // a Map, a Date, a class: never judged
  const keys = Object.keys(a);
  if (keys.length !== Object.keys(b).length) return false;
  for (const k of keys) if (!Object.prototype.hasOwnProperty.call(b, k) || !sameData(a[k], b[k])) return false;
  return true;
}

export function useKept<T = any>(initial: T | (() => T)): [T, (next: T | ((held: T) => T)) => void] {
  const [value, set] = useState<T>(initial);
  const held = useRef(value);
  const keep = useRef<((next: T | ((held: T) => T)) => void) | null>(null);
  if (!keep.current) keep.current = (next) => {
    const now = typeof next === 'function' ? (next as (held: T) => T)(held.current) : next;
    if (sameData(held.current, now)) return;   // nothing is even scheduled
    held.current = now; set(() => now);
  };
  return [value, keep.current];
}
