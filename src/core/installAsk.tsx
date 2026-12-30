/** Découvrir asked the Catalogue to install a game: its install question (the version advised, the disk) comes over this quiet page,
 * never over a second sheet of the game the player has just left. It says what is looked for; when nothing can be asked, why — in a
 * sentence —, with « Réessayer » and the way to the Catalogue's sheet. B goes back to Découvrir. */
import { useRef, type RefObject } from 'react';
import { Focusable } from '@decky/ui';
import { linearRowButton } from '../controllerLinearNav';
import { cx, cxFont } from '../ui/gd';
import { StoreAction } from './storeAction';
import { tr } from './i18n';

/** The A that asked in Découvrir, still held, never answers here. */
export const ASK_DEAF_MS = 600;
export function InstallAsk({ title, problem, saying, busy, retry, sheet, back, boxRef }: { title: string; /** why nothing can be asked */ problem: string; /** what goes on */ saying: string;
  /** an install is being started: nothing to cancel any more */ busy: boolean; retry?: () => void; sheet: () => void; back: () => void; boxRef: RefObject<HTMLDivElement> }) {
  const since = useRef(Date.now()), heard = (f: () => void) => () => { if (Date.now() - since.current >= ASK_DEAF_MS) f(); };
  const again = !!problem && !!retry;
  return <div ref={boxRef} data-gd-install-ask={problem ? 'problem' : 'waiting'} style={{ padding: '150px 0 40px', maxWidth: 720 }}>
    <h1 style={{ margin: 0, fontSize: cxFont('h1'), fontWeight: 500, lineHeight: 1.15, color: cx.text, overflowWrap: 'break-word' }}>{title}</h1>
    <p role={problem ? 'alert' : 'status'} style={{ margin: '12px 0 0', fontSize: cxFont('body'), lineHeight: 1.45, color: problem ? cx.text : cx.dim }}>{problem || saying}</p>
    <Focusable flow-children="row" onButtonDown={linearRowButton} style={{ display: 'flex', flexWrap: 'wrap', gap: 16, marginTop: 24 }}>
      {/* one button that stays under the focus while its word changes */}
      <StoreAction key="first" data-gd-sheet-main preferredFocus aria-disabled={busy || undefined} onClick={heard(() => { if (!busy) (again ? retry! : back)(); })}>{again ? tr('Réessayer', 'Try again') : problem ? tr('Retour', 'Back') : tr('Annuler', 'Cancel')}</StoreAction>
      {problem ? <StoreAction key="sheet" onClick={sheet}>{tr('Voir la fiche', 'View game')}</StoreAction> : null}
    </Focusable></div>;
}
