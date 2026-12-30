/** The ground under a picture that stands whole in a scene (a cover, a screenshot), as Découvrir sets it: one plain tint of the
 * picture's own, from the ink at the words' side to the screen's edge — a small cover stood alone in the black. Never a blurred copy of
 * it. Until its colours are read, or when its server does not let them be, the raised ground. */
import { useEffect, useState } from 'react';
import { SCENE } from '../shared/storeLayout';
import { cx } from '../ui/gd';

type RGB = [number, number, number];
const INK: RGB = [13, 12, 10], W = 24, H = 14, KEPT = 300;
const lin = (c: number) => { const s = c / 255; return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
const luminance = (c: readonly number[]) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
const mean = (px: ArrayLike<number>, from: number): RGB => {
  const out: RGB = [0, 0, 0], n = W * H - from;
  for (let i = from; i < W * H; i++) for (let k = 0; k < 3; k++) out[k] += px[i * 4 + k] / n;
  return out;
};
/** The tint of a W × H sample (RGBA): its foot's colour, the whole picture's when its foot is black, mixed into the ink so that it is
 * seen and never dazzles; null for a picture all black. */
export function groundOf(px: ArrayLike<number>): RGB | null {
  const frank = (c: RGB) => Math.max(...c) - Math.min(...c) >= 40;
  let c = [mean(px, W * (H - 2)), mean(px, 0)].find((x) => luminance(x) >= 0.02 || frank(x));
  if (!c) return null;
  const mix = (k: number) => c!.map((v, n) => Math.round(v * k + INK[n] * (1 - k))) as RGB;
  let k = 0.42;
  while (luminance(mix(k)) < 0.006 && Math.max(...c) < 235) c = c.map((v) => v * 1.08) as RGB;
  while (k > 0.05 && luminance(mix(k)) > 0.035) k -= 0.02;
  return mix(k);
}
const known = new Map<string, RGB | null>();
async function read(url: string): Promise<void> {
  let out: RGB | null = null;
  try {
    const img = new Image(); img.crossOrigin = 'anonymous'; img.src = url; await img.decode();
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const g = c.getContext('2d', { willReadFrequently: true });
    if (g) { g.drawImage(img, 0, 0, W, H); out = groundOf(g.getImageData(0, 0, W, H).data); }
  } catch { /* its server does not let it be read */ }
  if (known.size >= KEPT) known.delete(known.keys().next().value!);
  known.set(url, out);
}
export function SceneGround({ url }: { url: string }) {
  const [, redraw] = useState(0);
  useEffect(() => { if (known.has(url)) return undefined; let on = true; void read(url).then(() => { if (on) redraw((n) => n + 1); }); return () => { on = false; }; }, [url]);
  const c = known.get(url), at = (k: number) => (c ? `rgba(${c.join(', ')}, ${k})` : `color-mix(in srgb, ${cx.raised} ${k * 100}%, transparent)`);
  return <>
    <div data-gd-scene-ground={c ? c.join(',') : ''} style={{ position: 'absolute', inset: 0, background: `linear-gradient(90deg, ${at(0)} 0, ${at(0.3)} min(12%, 88px), ${at(0.75)} min(26%, 190px), ${at(1)} min(40%, 294px))` }} />
    <div style={{ position: 'absolute', left: 0, right: 0, bottom: -1, height: SCENE.foot, background: `linear-gradient(0deg, ${cx.ink}, transparent)` }} />
  </>;
}
