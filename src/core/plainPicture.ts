/** Pictures that are no scene of a game: its logo alone on a plain ground. */
/** A logo on a plain ground (a transparent one its host made black: SHITU's): its border of one colour, but where the logo touches it, and half of the picture. */
export function plainGround(px: ArrayLike<number>, w: number, h: number): boolean {
  let edge = 0, all = 0;
  for (let i = 0; i < w * h; i++) if ([0, 1, 2].every((c) => Math.abs(px[i * 4 + c] - px[c]) <= 10)) { all++; if (i < w || i >= w * (h - 1) || i % w === 0 || i % w === w - 1) edge++; }
  return edge >= (2 * w + 2 * h - 4) * 0.9 && all >= (w * h) / 2;
}
const logos = new Map<string, boolean>();
/** An artwork of IGDB may be the game's logo alone: read once a session, before it is loaded to be shown (the browser would keep an answer
 * whose pixels cannot be read). */
export async function isLogo(url: string): Promise<boolean> {
  if (!/\/ar\w+\.\w+$/.test(url)) return false;
  const known = logos.get(url); if (known !== undefined) return known;
  try {
    const img = new Image(); img.crossOrigin = 'anonymous'; img.src = url; await img.decode();
    const c = document.createElement('canvas'), w = 64, h = 36; c.width = w; c.height = h;
    const g = c.getContext('2d'); if (!g) return false;
    g.drawImage(img, 0, 0, w, h);
    const out = plainGround(g.getImageData(0, 0, w, h).data, w, h);
    if (logos.size >= 256) logos.clear();
    logos.set(url, out); return out;
  } catch { return false; }
}
