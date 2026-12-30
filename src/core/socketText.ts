/** Text that can cross Decky's socket.
 *
 * Decky's loader encodes every RPC argument as UTF-8 on its way to the plugin. A lone UTF-16 surrogate cannot be
 * encoded: the loader raises `UnicodeEncodeError`, the plugin is never called, the interface gets a Python error.
 * On a console, a GameDeck search for
 * `'Deck ' + half an emoji` and one for `'Pok\uDCE9mon'` both answered « Python UnicodeEncodeError ».
 *
 * Two kinds of lone surrogate reach an argument:
 *  - U+DC80…U+DCFF is how the backend hands a byte that is not UTF-8 — a folder an old archive left in Latin-1. That
 *    text names a file and must come back as it is: it travels as U+FDD0 followed by the byte in two hexadecimal
 *    digits, which the backend's RPC door turns back (`gamedeck/plugin_api/boundary.py`, `restored`);
 *  - any other one is what a cut left of a character — `slice` in the middle of an emoji, a truncated paste, a
 *    peer's text. It means nothing and is dropped.
 * U+FDD0 itself, a code point no text is meant to carry, travels as U+FDD0 `00`, so that the way back is exact.
 */
import { callable } from '@decky/api';

const MARK = '\uFDD0';
const SURROGATE = /[\uD800-\uDFFF]/;
const LONE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/g;
const DEEPEST = 8;

/** The same text in the form that crosses the socket; the very same string when it already does. */
export function socketText(text: string): string {
  if (!SURROGATE.test(text) && text.indexOf(MARK) < 0) return text;
  return text.split(MARK).join(MARK + '00').replace(LONE, (half) => {
    const code = half.charCodeAt(0);
    return code >= 0xDC80 && code <= 0xDCFF ? MARK + (code - 0xDC00).toString(16).toUpperCase() : '';
  });
}

/** An argument with every text in it — keys included — in that form; the very same value when nothing changes. */
export function socketValue(value: any, depth = 0): any {
  if (typeof value === 'string') return socketText(value);
  if (!value || typeof value !== 'object' || depth >= DEEPEST) return value;
  if (Array.isArray(value)) {
    let out: any[] | null = null;
    for (let i = 0; i < value.length; i++) {
      const item = socketValue(value[i], depth + 1);
      if (item !== value[i]) { out = out || value.slice(); out[i] = item; }
    }
    return out || value;
  }
  const proto = Object.getPrototypeOf(value);
  if (proto !== Object.prototype && proto !== null) return value;
  let out: Record<string, any> | null = null;
  for (const key of Object.keys(value)) {
    const name = socketText(key), item = socketValue(value[key], depth + 1);
    if (name === key && item === value[key]) continue;
    const copy: Record<string, any> = out || (out = { ...value });
    if (name !== key) delete copy[key];
    copy[name] = item;
  }
  return out || value;
}

/** `callable` of Decky's API, its arguments made fit for the socket. The only place GameDeck takes `callable` from. */
export const socketCallable = <Args extends any[] = any[], Result = any>(name: string) => {
  const invoke = callable<any[], Result>(name);
  return (...args: Args): Promise<Result> => invoke(...(socketValue(args) as any[]));
};
