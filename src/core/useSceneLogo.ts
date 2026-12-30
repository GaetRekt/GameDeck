import { useEffect, useState } from 'react';
import { judge, type Judged } from './sceneLogo';

/** The logo that reads on the ink, or null while the title stands in its place. */
export function useSceneLogo(logos: string[]): { url: string; look: Judged } | null {
  const key = logos.join('|'), [logo, setLogo] = useState<{ key: string; url: string; look: Judged } | null>(null);
  useEffect(() => {
    let alive = true;
    void (async () => { for (const url of logos) { const look = await judge(url); if (!alive) return; if (look.ok) { setLogo({ key, url, look }); return; } } })();
    return () => { alive = false; };
  }, [key]);
  return logo?.key === key ? logo : null;
}
