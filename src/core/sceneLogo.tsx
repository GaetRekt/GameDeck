/** The logo of a game's scene, as Découvrir draws it (NovaHome's widePicture.logoBox and wordmark): its visible part (the
 * picture's transparent margins left out, read once from a small copy) fitted into 360 × 72, grown three times at most, a
 * compact logo standing 96 px high; a logo too dark for the ink (under 3 : 1) gives way to the title — unless it is of one
 * plain colour (Mini Metro's): it loses nothing of its drawing, and is drawn light (NovaHome's pictureTone, the same rule). */

import { LOGO_LOST, LOGO_SAMPLE, logoUnlit } from '../shared/logoLight';

/** A logo's box on the scene, as Découvrir draws it (NovaHome's widePicture.LOGO_BOX / logoBox): its VISIBLE part fitted
 * into 360 × 72, grown three times at most; a compact logo (less than 2.5 times as wide as tall: Resident Evil 4's, 1.66 : 1)
 * may stand 96 px high. Cyberpunk 2077's logo, drawn small in a large transparent picture, stood minuscule at its whole size. */
export const LOGO_BOX = { w: 360, h: 72, grow: 3, tall: 96, compact: 2.5 } as const;
export function logoBox(w: number, h: number): { w: number; h: number } | null {
  if (!(w > 0 && h > 0)) return null;
  const k = Math.min(LOGO_BOX.w / w, (w / h < LOGO_BOX.compact ? LOGO_BOX.tall : LOGO_BOX.h) / h, LOGO_BOX.grow);
  return { w: Math.round(w * k), h: Math.round(h * k) };
}
/** The visible part of a logo (`crop`: fractions of its picture, alpha ≥ 32 with 2 samples of margin) in a sample's pixels. */
export type LogoCrop = { x: number; y: number; width: number; height: number };
export function visiblePart(data: ArrayLike<number>, w: number, h: number): LogoCrop | null {
  let left = w, top = h, right = -1, bottom = -1;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    if (data[(y * w + x) * 4 + 3] < 32) continue;
    if (x < left) left = x; if (y < top) top = y; if (x > right) right = x; if (y > bottom) bottom = y;
  }
  if (right < 0) return null;
  const x0 = Math.max(0, left - 2) / w, y0 = Math.max(0, top - 2) / h;
  return { x: x0, y: y0, width: Math.min(w, right + 3) / w - x0, height: Math.min(h, bottom + 3) / h - y0 };
}
/** Where a logo is drawn: its visible part's box (logoBox) and the whole picture's place in it; null when it cannot be. */
export function logoDrawn(size: readonly [number, number], crop: LogoCrop | null): { w: number; h: number; width: string; left: string; top: string } | null {
  const c = crop && crop.width > 0 && crop.height > 0 ? crop : { x: 0, y: 0, width: 1, height: 1 };
  const box = logoBox(size[0] * c.width, size[1] * c.height);
  if (!box) return null;
  const pct = (v: number) => `${Math.round(v * 1000) / 1000}%`;
  return { ...box, width: pct(100 / c.width), left: pct((-100 * c.x) / c.width), top: pct((-100 * c.y) / c.height) };
}
/** Whether a logo reads on the ink, read once per address for the session from a small copy of it (Steam's servers allow
 * it), with its natural size and visible part; a picture that cannot be read says nothing against it (drawn whole). */
export type Judged = { ok: boolean; /** a dark logo of one colour, drawn light */ light?: true; size?: readonly [number, number]; crop?: LogoCrop | null };
const INK = [13, 12, 10] as const, SAMPLE_W = 24, SAMPLE_H = 14;
/** How far from its mean a one-colour logo's pixels may be, on average (of 255: its smoothed edges). */
export const FLAT = 14;
/** A one-colour logo in the text's own light: its shape kept, its colour gone. */
export const LOGO_LIGHT = 'brightness(0) invert(0.93)';
const lin = (c: number) => { const s = c / 255; return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
const light = (c: readonly number[]) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
/** How a logo stands on the ink, from a 24 × 14 sample of it (RGBA): it reads (3 : 1 at least), it is drawn light (dark, of one plain
 *  colour, and no plain block), or the title is written instead. */
export function logoLook(px: ArrayLike<number>, w = SAMPLE_W, h = SAMPLE_H): 'reads' | 'light' | 'title' {
  const mean = [0, 0, 0]; let weight = 0, on = 0, far = 0, all = 0;
  for (let i = 0; i < w * h * 4; i += 4) {
    const a = px[i + 3] / 255;
    if (a < 0.5) continue;
    on++; weight += a;
    for (let c = 0; c < 3; c++) mean[c] += px[i + c] * a;
  }
  const opaque = on / (w * h);
  if (!weight || opaque < 0.02) return 'reads';
  for (let c = 0; c < 3; c++) mean[c] /= weight;
  if ((Math.max(light(mean), light(INK)) + 0.05) / (Math.min(light(mean), light(INK)) + 0.05) >= 3) return 'reads';
  for (let i = 0; i < w * h * 4; i += 4) {
    const a = px[i + 3] / 255;
    if (a < 0.06) continue;
    all += a; far += a * Math.max(...mean.map((v, c) => Math.abs(px[i + c] - v)));
  }
  return far / all <= FLAT && opaque < 0.95 ? 'light' : 'title';
}
const judged = new Map<string, Judged>();
export function judge(url: string): Promise<Judged> {
  const known = judged.get(url);
  if (known !== undefined) return Promise.resolve(known);
  return new Promise((resolve) => {
    try {
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => {
        let out: Judged = { ok: true };
        try {
          const w0 = img.naturalWidth || img.width, h0 = img.naturalHeight || img.height;
          if (!w0 || !h0) out = { ok: false };
          else {
            out = { ok: true, size: [w0, h0] };
            const k = Math.min(1, 160 / Math.max(w0, h0)), w = Math.max(1, Math.round(w0 * k)), h = Math.max(1, Math.round(h0 * k));
            const c = document.createElement('canvas'); c.width = w; c.height = h;
            const g = c.getContext('2d');
            if (g) { g.drawImage(img, 0, 0, w, h); const crop = visiblePart(g.getImageData(0, 0, w, h).data, w, h);
              c.width = SAMPLE_W; c.height = SAMPLE_H; g.drawImage(img, 0, 0, SAMPLE_W, SAMPLE_H);
              let look = logoLook(g.getImageData(0, 0, SAMPLE_W, SAMPLE_H).data);
              // a bright figure does not save dark letters (Counter-Strike 2's navy name beside its « 2 »)
              if (look === 'reads') { const { w: sw, h: sh } = LOGO_SAMPLE; c.width = sw; c.height = sh; g.drawImage(img, 0, 0, sw, sh); if (logoUnlit(g.getImageData(0, 0, sw, sh).data, sw, sh, INK) >= LOGO_LOST) look = 'title'; }
              out = { ok: look !== 'title', ...(look === 'light' ? { light: true as const } : {}), size: [w0, h0], crop }; }
          }
        } catch { /* drawn whole */ }
        judged.set(url, out); resolve(out);
      };
      img.onerror = () => { const out = { ok: false }; judged.set(url, out); resolve(out); };
      img.src = url;
    } catch { resolve({ ok: false }); }
  });
}


/** The scene's logo: its visible part in its box (logoDrawn), else the picture whole within 360 × 72. */
export function SceneLogo({ url, look, title }: { url: string; look: Judged; title: string }) {
  const filter = look.light ? LOGO_LIGHT : undefined;
  const box = look.size ? logoDrawn(look.size, look.crop ?? null) : null;
  if (!box) return <img data-gd-scene-logo src={url} alt={title} draggable={false}
    style={{ display: 'block', maxWidth: LOGO_BOX.w, maxHeight: LOGO_BOX.h, width: 'auto', height: 'auto', objectFit: 'contain', objectPosition: 'left bottom', filter }} />;
  return <span data-gd-scene-logo="" role="img" aria-label={title} style={{ display: 'block', position: 'relative', width: box.w, height: box.h, overflow: 'hidden' }}>
    <img src={url} alt="" draggable={false} style={{ position: 'absolute', maxWidth: 'none', height: 'auto', width: box.width, left: box.left, top: box.top, filter }} />
  </span>;
}
