/** « Aller à la lettre »: « # » (the names no letter begins) then A to Z, nine a row, so that any of them is a few presses away. A
 * letter no game of the list has is dimmed and leads nowhere. Where each one begins comes from the backend: no page is read. */
import { useEffect, useRef } from 'react';
import { Focusable, ModalRoot } from '@decky/ui';
import { ControllerGrid } from '../controllerGrid';
import { cx, cxFont, CxStyle, GD_SURFACE, GdSurface } from '../ui/gd';
import { StoreAction } from './storeAction';
import { showModalWithFocusReturn } from './focusReturn';
import { counted, tr } from './i18n';
import { takeSteamFocus } from './steamFocus';

/** For each letter there is: where its first game is by name, how many it has. */
export type Letters = Record<string, [number, number]>;
const ALL = [...'#ABCDEFGHIJKLMNOPQRSTUVWXYZ'];
/** The letter the game at `at` is under. */
export const letterAt = (letters: Letters, at: number): string => ALL.find((l) => letters[l] && at >= letters[l][0] && at < letters[l][0] + letters[l][1]) || '';

function LettersModal({ letters, here, named, go, closeModal }: { letters: Letters; here: string; named: boolean; go: (at: number) => void; closeModal?: () => void }) {
  const Root: any = ModalRoot, once = useRef(false), first = here || ALL.find((l) => letters[l]) || '';
  // Steam opens a window on its first control: the letter the list is at takes the focus then
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { const t = setTimeout(() => { const el = box.current?.querySelector<HTMLElement>(`[data-gd-letter="${first}"]`); if (el) takeSteamFocus(el); }, 60); return () => clearTimeout(t); }, []);
  const pick = (l: string) => { if (once.current) return; once.current = true; closeModal?.(); go(letters[l][0]); };
  return <Root closeModal={closeModal} onCancel={closeModal}><CxStyle /><GdSurface.Provider value={GD_SURFACE.page}>
    <Focusable ref={box} data-gd-letters flow-children="column" style={{ display: 'flex', flexDirection: 'column', gap: 12, color: cx.text }}>
      <h2 style={{ margin: 0, fontSize: 22, fontWeight: 500, lineHeight: 1.25 }}>{tr('Aller à la lettre', 'Go to a letter')}</h2>
      <p style={{ margin: 0, fontSize: cxFont('meta'), lineHeight: 1.4, color: cx.dim }}>{named ? '' : tr('La liste passe au tri par nom. ', 'The list is then sorted by name. ')}{tr('# : chiffres et autres alphabets.', '#: numbers and other alphabets.')}</p>
      <ControllerGrid items={ALL} columns={9} minItemWidth={52} gap={8} renderItem={(l) => <StoreAction key={l} data-gd-letter={l} aria-disabled={!letters[l] || undefined}
        aria-label={`${l} · ${letters[l] ? counted(letters[l][1], 'jeu', 'jeux', 'game', 'games') : tr('aucun jeu', 'no game')}`} onOKActionDescription={letters[l] ? tr('Aller à cette lettre', 'Go to this letter') : ''}
        style={{ padding: 0, minHeight: 48, opacity: letters[l] ? undefined : .4 }} onClick={() => pick(l)}>{l}</StoreAction>} />
    </Focusable></GdSurface.Provider></Root>;
}
export const openLetters = (o: { letters: Letters; here: string; named: boolean; go: (at: number) => void }, at?: Element | null): void => { showModalWithFocusReturn(<LettersModal {...o} />, at); };
