import React, { useRef } from 'react';
import { useGameDeckPageNav } from './steamCatalogPageNav';
import { gx } from './core/gdLook';

export function GameDeckPlayShell({children,autoFocus=true}:{children:React.ReactNode;autoFocus?:boolean}){
  void autoFocus; // native app-details owns the controller navigation tree
  const rootRef=useRef<HTMLDivElement|null>(null);
  // Keep Steam's native app-details tree (no nested Focusable): ←/→ inside the GameDeck
  // action lane and ↑/↓ across the block edges from the drawn geometry.
  useGameDeckPageNav(rootRef);
  // This shell must expose at most one interactive row on app-details.
  // Secondary/advanced actions are routed through the native Gérer menu/modal.
  return <div
    ref={rootRef}
    className="gamedeck-play-shell"
    style={{
      // Steam's own inset on a game's page (its play bar and the rows of other plugins start 2.8vw in)
      margin:'6px 2.8vw 10px',
      padding:'12px 16px',
      borderRadius:6,
      background:`color-mix(in srgb,${gx.ink} 58%,transparent)`,
      display:'flex',
      flexDirection:'column',
      gap:9,
      width:'auto',
      boxSizing:'border-box',
      position:'relative',
      zIndex:2,
    }}
  >{children}</div>;
}


