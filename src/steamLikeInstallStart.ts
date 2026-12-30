import { useEffect, useRef } from 'react';
import { initialInstallSourceIndex } from './steamLikeInstallSelection';
import { mostRoom, recommendedInstallSourceIndex } from './steamLikeInstallRecommendation';
export { mostRoom };

/** « Installer » in one A. The install window opened on the list of every release
 * (46 cards for Elden Ring) and waited for a choice. It now opens on the recommended release (the order of
 * steamLikeInstallRecommendation: ready, complete, most recent…) with « Installer » focused; « Autres versions » goes back
 * to the list. The list stays first when the user's choice is asked for (`chooseVersion`: a game installed from the
 * Launchers page) and for an update among several releases. A release chosen before
 * (`initialIndex` > 0) is kept. */
export function installStart(sources: any[], initialIndex: number, chooseVersion: boolean, updateMode: boolean, refresh: unknown, installable: (s: any) => boolean, room: number | null = null) {
  const rows = Array.isArray(sources) ? sources : [];
  const list = chooseVersion || (updateMode && (!!refresh || rows.length > 1));
  const advised = !list && rows.length > 1 && !(initialIndex > 0) ? recommendedInstallSourceIndex(rows, updateMode, room) : -1;
  return { idx: advised >= 0 ? advised : initialInstallSourceIndex(rows, initialIndex, installable), step: (list ? 'source' : 'confirm') as 'source' | 'confirm', confirmed: !list, advised: advised >= 0 };
}

/** The window opened on the advised release before the drives were read; once they are, the advice is
 * made again with their room, once, while the player has not chosen another release. */
export function useAdviceWithRoom(start: { advised?: boolean }, sources: any[], updateMode: boolean, drives: any[] | null | undefined, idx: number, setIdx: (n: number) => void) {
  const pending = useRef(!!start.advised), first = useRef(idx);
  useEffect(() => {
    if (!pending.current || !Array.isArray(drives)) return;
    pending.current = false;
    const room = mostRoom(drives);
    if (!room || idx !== first.current) return;
    const better = recommendedInstallSourceIndex(sources, updateMode, room);
    if (better >= 0 && better !== idx) setIdx(better);
  }, [drives]);
}

/** The drive the game goes to, when none was chosen: Steam's default one, or — when it lacks the room — the one with the
 * most free space that has it (« le disque qui a la place »). Nothing is changed once the player chose a drive. */
export function roomyDrive(rows: any[] | null | undefined, need: number): string {
  const list = Array.isArray(rows) ? rows : [], chosen = list.find((r: any) => r?.selected);
  if (!(need > 0) || !chosen || Number(chosen.free || 0) >= need) return '';
  const fit = list.filter((r: any) => Number(r?.free || 0) >= need && r?.path).sort((a: any, b: any) => Number(b.free) - Number(a.free))[0];
  return fit ? String(fit.path) : '';
}
export function useRoomyDrive(rows: any[] | null | undefined, drive: string, setDrive: (p: string) => void, need: number, active: boolean) {
  useEffect(() => { if (!active || drive) return; const pick = roomyDrive(rows, need); if (pick) setDrive(pick); }, [rows, need, active]);
}
