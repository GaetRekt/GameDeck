import { useState } from 'react';
import { FaGamepad } from 'react-icons/fa';
import { notificationImages } from './notificationArtwork';

/** Decorative Steam-sized artwork, with a finite fallback chain and no focus target. */
export function NotificationLogo({ artwork }: { artwork?: Record<string, unknown> }) {
  const [failed, setFailed] = useState<string[]>([]);
  const image = notificationImages(artwork).find(url => !failed.includes(url));
  return <span aria-hidden="true" style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: 40, height: 40, flexShrink: 0, overflow: 'hidden', borderRadius: 4 }}>
    {image ? <img key={image} src={image} alt="" referrerPolicy="no-referrer" style={{ width: '100%', height: '100%', objectFit: 'cover' }}
      onError={() => setFailed(previous => previous.includes(image) ? previous : [...previous, image])} /> : <FaGamepad size={28} />}
  </span>;
}
