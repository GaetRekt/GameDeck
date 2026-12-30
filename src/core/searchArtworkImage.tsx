import { useState } from 'react';
import { FaGamepad } from 'react-icons/fa';
import { searchArtworkCandidates } from './searchArtwork';
import { gx } from './gdLook';

/** Decorative only: never creates a controller stop or replaces Steam's label. */
export function SearchArtworkImage({ game, fill = false }: { game: any; fill?: boolean }) {
  const [failed, setFailed] = useState<string[]>([]), [loaded, setLoaded] = useState(''), [portrait, setPortrait] = useState('');
  const candidates = searchArtworkCandidates(game), image = candidates.find(item => !failed.includes(item.url));
  const visible = !!image && image.url === loaded;
  // Native cards keep their own fallback title until a replacement really loaded.
  if (fill && !image) return null;
  return <div data-gd-search-artwork={image?.role || 'fallback'} aria-hidden="true" style={{
    ...(fill ? { position: 'absolute' as const, inset: 0, zIndex: 1 } : { position: 'relative' as const, width: 76, height: 44, flex: '0 0 76px', borderRadius: 4 }),
    overflow: 'hidden', pointerEvents: 'none', display: 'grid', placeItems: 'center',
    background: fill && !visible ? 'transparent' : `var(--gamedeck-surface,color-mix(in srgb,${gx.text} 12%,${gx.ink}))`,
  }}>
    {!fill && <FaGamepad style={{ opacity: .45, fontSize: 22 }} />}
    {image && <img key={image.url} src={image.url} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer"
      onLoad={event => { const el=event.currentTarget;setPortrait(el.naturalWidth>0&&el.naturalHeight>el.naturalWidth?image.url:'');setLoaded(image.url); }} onError={() => setFailed(previous => previous.includes(image.url) ? previous : [...previous.filter(url => candidates.some(item => item.url === url)), image.url])}
      style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: portrait===image.url?'contain':image.fit, opacity: visible ? 1 : 0 }} />}
  </div>;
}
