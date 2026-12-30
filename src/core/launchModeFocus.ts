import {takeSteamFocus} from './steamFocus';

/**
 * The controller focus of the mode dialog, looked at twice after it opens.
 *
 * Opened while Steam is still moving to the game's screen, the dialog could be left without the controller focus
 * (once out of two when opened from the pending requests). A focused dialog button carries
 * no `gpfocus`, it is the document's active element: tested, or a player already on the second mode is pulled back
 * to the first. The mode taken is the one the dialog opened on (`data-gd-preferred`: the mode chosen last).
 *
 * Steam draws the focus only in a window that holds the browser focus or has already seen the controller: without
 * either, the dialog showed three identical buttons and A took the first. When nothing is
 * drawn the dialog says itself where A lands (`data-gd-bare`). Nothing to undo: the style gives way as soon as a
 * focus is drawn.
 *
 * Steam opens a dialog on its first button, whatever button is marked preferred (the mode
 * chosen last was marked, and the focus sat on « Solo »). So, in the first moments only, a focus found on the first
 * mode is moved to the mode the dialog opened on. Later the focus is the player's: it is never moved off a button.
 */
export function lookAtDialogFocus(box:()=>HTMLElement|null,alive:()=>boolean):()=>void{
 const look=(early:boolean)=>{const el=box();if(!el||!alive())return;
  const first=el.querySelector<HTMLElement>('.gd-launch-mode-choice'),wanted=el.querySelector<HTMLElement>('.gd-launch-mode-choice[data-gd-preferred]')||first,active=el.ownerDocument.activeElement;
  const arrived=!!first&&wanted!==first&&(active===first||!!(first as any).classList?.contains?.('gpfocus')),nowhere=!el.querySelector('.gpfocus')&&!el.contains(active);
  if(early?arrived:nowhere)takeSteamFocus(wanted,true);
  if(!early&&!el.querySelector('.gpfocus,button:focus'))el.setAttribute('data-gd-bare','');
 };
 const timers=([[150,true],[350,true],[450,false],[1400,false]] as [number,boolean][]).map(([ms,early])=>setTimeout(()=>look(early),ms));
 return()=>timers.forEach(clearTimeout);
}
