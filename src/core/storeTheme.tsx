import { useEffect, useRef } from 'react';

/** The Catalogue's one palette, the console's: its colours are the look's tokens (`--cx-*`, put on GameDeck's root by
 * ControllerScreen, palettes of 23/12), never derived from Steam's controls (a light control no longer turns the Catalogue
 * light, a translucent one no longer makes its panels see-through). Only our root is marked; no theme patch, no polling. */
export function StoreTheme() {
  const anchor = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const root = anchor.current?.closest<HTMLElement>('[data-gd-store-shell]');
    if (root) root.dataset.gdPalette = 'dark';
  }, []);
  return <span ref={anchor} hidden />;
}
