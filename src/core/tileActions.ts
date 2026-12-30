import { useRef } from 'react';
import type { Card } from './storeTile';

type Root = () => HTMLDivElement | null;
type Does = { open: (g: Card, slot: number, shelf: string, root: Root) => void; focused: (slot: number, id: string, shelf: string, root: Root) => void;
  /** X on a tile: what its line offers, done at once */ act?: (g: Card, slot: number, shelf: string, root: Root) => void;
  /** ≡ on a tile: the game's menu, opened at `at` */ menu?: (g: Card, slot: number, shelf: string, root: Root, at?: EventTarget | null) => void };
/** One set of handlers per tile's place, the same from a drawing to the next; what they do is read at the press. */
export function useTileActions(does: Does) {
  const latest = useRef(does); latest.current = does;
  const places = useRef(new Map<string, { root: Root; open: (g: Card) => void; act: (g: Card) => void; menu: (g: Card, at?: EventTarget | null) => void; focus: (slot: number, id: string) => void }>()).current;
  return (shelf: string, slot: number, root: Root) => {
    const key = `${shelf}:${slot}`, known = places.get(key);
    if (known) { known.root = root; return known; }
    const place = { root, open: (g: Card) => latest.current.open(g, slot, shelf, place.root), act: (g: Card) => latest.current.act?.(g, slot, shelf, place.root),
      menu: (g: Card, at?: EventTarget | null) => latest.current.menu?.(g, slot, shelf, place.root, at),
      focus: (s: number, id: string) => latest.current.focused(s, id, shelf, place.root) };
    places.set(key, place);
    return place;
  };
}
