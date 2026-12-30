import { useState } from 'react';
import { GdButton } from '../ui/gd';
import { Focusable, ModalRoot } from '@decky/ui';
import { openExternalWebWithFocusReturn, showModalWithFocusReturn } from './focusReturn';
import { take } from './inputBus';
import { tr } from './i18n';

const LEFT = 11, RIGHT = 12;
/** ← → between the game's pictures; any other button is left to Steam (B closes). Returns the index to show. */
export function shotStep(button: number, index: number, count: number): number {
  if (count < 2) return index;
  if (button === LEFT) return (index + count - 1) % count;
  if (button === RIGHT) return (index + 1) % count;
  return index;
}

/** The pictures of « Actualités et annonces » could not be reached with the pad
 * (on a game without Steam news nothing in that column could). They are one stop of the sheet; A shows them here. */
export function SteamShotViewer({ shots, start = 0, closeModal }: { shots: string[]; start?: number; closeModal?: () => void }) {
  const list = shots.filter((url) => typeof url === 'string' && url).slice(0, 12), Root: any = ModalRoot;
  const [index, setIndex] = useState(Math.min(Math.max(0, start), Math.max(0, list.length - 1)));
  const onButtonDown = (event: any) => {
    const button = Number(event?.detail?.button), next = shotStep(button, index, list.length);
    if (next === index) return;
    setIndex(next);
    take(event, 'steamShotViewer');
  };
  return <Root closeModal={closeModal} onCancel={closeModal}>
    <Focusable data-gd-shot-viewer flow-children="column" onButtonDown={onButtonDown} style={{ display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'center', maxWidth: '100%' }}>
      {list.length ? <img src={list[index]} alt={tr(`Capture ${index + 1} sur ${list.length}`,`Screenshot ${index + 1} of ${list.length}`)} style={{ maxWidth: '100%', maxHeight: '64vh', objectFit: 'contain', borderRadius: 6 }} /> : null}
      <small data-gd-shot-count style={{ opacity: .7 }}>{list.length ? `${index + 1} / ${list.length}` : ''}{list.length > 1 ? tr(' · ← → Capture suivante · B Retour',' · ← → Next screenshot · B Back') : tr(' · B Retour',' · B Back')}</small>
      <GdButton preferredFocus style={{ width: 'auto', minWidth: 200 }} onClick={closeModal}>{tr('Retour à la fiche','Back to the game page')}</GdButton>
    </Focusable>
  </Root>;
}

export function openSteamShotViewer(shots: string[], start: number, hint?: Element | null) {
  return showModalWithFocusReturn(<SteamShotViewer shots={shots} start={start} />, hint);
}

/** Steam's own page of a game in its store (« Page du Magasin Steam »), the focus back on what opened it: the « Autres sources »
 * line and Y of a game's sheet. */
export function openSteamStorePage(appid: unknown, hint?: Element | null): boolean {
  const id = Number(appid) >>> 0;
  if (!id) return false;
  openExternalWebWithFocusReturn(`https://store.steampowered.com/app/${id}/`, hint);
  return true;
}
