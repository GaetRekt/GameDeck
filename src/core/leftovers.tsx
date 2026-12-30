/** « Nettoyage des restes » in Stockage: what uninstalled games and abandoned downloads left (core/leftovers.py).
 * Shown folded under one row; unfolded, each leftover is a row of its own, removed alone after a confirmation that names
 * it, its size and, for a Wine prefix, the save files it holds. Nothing is ever removed without that press. */
import { useEffect, useRef, useState } from 'react';
import { SettingsControl } from './settingsControl';
import { tr } from './i18n';
import { said } from '../ui/gd';
import { confirmDestructive } from './destructiveConfirm';

export type Leftover = { id: string; kind: 'staging' | 'archive' | 'prefix'; name: string; title: string; bytes: number; saves: number };
type Bytes = (n: number) => string;

/** What the row is called: the game a transfer still names, else the folder. */
export const leftoverLabel = (o: Leftover) => String(o.title || o.name || '').slice(0, 120);

export function leftoverKind(o: Leftover): string {
  return o.kind === 'prefix' ? tr('Dossier de compatibilité sans jeu', 'Compatibility folder with no game')
    : o.kind === 'archive' ? tr('Archive d’un jeu déjà installé', 'Archive of a game already installed')
    : tr('Téléchargement abandonné', 'Abandoned download');
}

/** The line under the row: what it is, its size, and the saves a prefix holds. */
export function leftoverNote(o: Leftover, bytes: Bytes): string {
  const saves = Number(o.saves) || 0;
  const held = saves ? ' · ' + tr(`${saves} fichier${saves > 1 ? 's' : ''} de sauvegarde`, `${saves} save file${saves > 1 ? 's' : ''}`) : '';
  return `${leftoverKind(o)} · ${bytes(Number(o.bytes) || 0)}${held}`;
}

/** The question asked before a removal. A prefix that holds saves says so first, plainly. */
export function leftoverQuestion(o: Leftover, bytes: Bytes): string {
  const what = `${leftoverLabel(o)} (${bytes(Number(o.bytes) || 0)})`, saves = Number(o.saves) || 0;
  if (o.kind === 'prefix') {
    const warn = saves ? tr(` Il contient ${saves} fichier${saves > 1 ? 's' : ''} de sauvegarde (Documents, AppData, Saved Games) : ${saves > 1 ? 'ils seront perdus' : 'il sera perdu'}. Les copier d’abord pour les garder.`,
      ` It holds ${saves} save file${saves > 1 ? 's' : ''} (Documents, AppData, Saved Games): ${saves > 1 ? 'they' : 'it'} will be lost. Copy them first to keep them.`) : '';
    return tr(`Supprimer ce dossier de compatibilité, qui n’appartient à aucun jeu installé ? ${what}.`, `Delete this compatibility folder, which belongs to no installed game? ${what}.`) + warn;
  }
  if (o.kind === 'archive') return tr(`Supprimer l’archive ou l’installateur de ce jeu déjà installé ? ${what}. Le jeu installé n’est pas touché.`, `Delete the archive or installer of this game already installed? ${what}. The installed game is not touched.`);
  return tr(`Supprimer ce téléchargement abandonné ? ${what}. Aucun jeu installé n’est touché.`, `Delete this abandoned download? ${what}. No installed game is touched.`);
}

export function leftoverResult(r: any, bytes: Bytes): string {
  if (r?.ok) return said.ok(tr(`${bytes(Number(r.bytes) || 0)} libérés`, `${bytes(Number(r.bytes) || 0)} freed`));
  if (r?.error === 'saves') return said.warn(tr('Gardé : ce préfixe contient des sauvegardes', 'Kept: this prefix holds saves'));
  if (r?.error === 'kept') return said.warn(tr('Gardé : il est de nouveau utilisé, ou n’a pas pu être supprimé', 'Kept: it is in use again, or could not be deleted'));
  return said.error(tr('Rien n’a été supprimé', 'Nothing was deleted'));
}

export function leftoverRows(reply: any): Leftover[] {
  const rows = reply?.ok && Array.isArray(reply.items) ? reply.items : [];
  return rows.filter((o: any) => o && typeof o.id === 'string' && /^(staging|prefix):/.test(o.id) && ['staging', 'archive', 'prefix'].includes(o.kind));
}

export function Leftovers({ passiveRpc, actionRpc, bytes, setMsg, Row, settings }: any) {
  const [rows, setRows] = useState<Leftover[] | null>(null), [open, setOpen] = useState(false), [busy, setBusy] = useState(''), alive = useRef(true);
  const off = settings?.storage_leftovers === false;
  const load = async () => {
    const r = await Promise.resolve(passiveRpc('get_leftovers', [], 30000)).catch(() => null);
    if (alive.current) setRows(leftoverRows(r));
  };
  useEffect(() => { alive.current = true; if (!off) void load(); return () => { alive.current = false; }; }, [off]);
  if (off || !rows) return null;
  const total = rows.reduce((n, o) => n + (Number(o.bytes) || 0), 0);
  const remove = async (o: Leftover) => {
    if (busy) return;
    if (!await confirmDestructive(tr('Nettoyage des restes', 'Leftover cleanup'), leftoverQuestion(o, bytes), tr('Supprimer', 'Delete'))) return;
    setBusy(o.id);
    const r = await Promise.resolve(actionRpc('remove_leftover', [o.id, (Number(o.saves) || 0) > 0], tr('Nettoyage','Cleaning up'), 120000)).catch(() => null);
    if (!alive.current) return;
    setBusy(''); setMsg(leftoverResult(r, bytes)); await load();
  };
  return <>
    <Row><SettingsControl layout="below" data-gd-leftovers onClick={() => setOpen(!open)}
      description={rows.length ? tr(`${rows.length} élément${rows.length > 1 ? 's' : ''} laissé${rows.length > 1 ? 's' : ''} par des téléchargements et des jeux désinstallés. Rien n’est supprimé sans confirmation.`,`${rows.length} item${rows.length > 1 ? 's' : ''} left by downloads and uninstalled games. Nothing is deleted without your confirmation.`)
        : tr('Aucun reste de jeu désinstallé ou de téléchargement abandonné.', 'No leftover of an uninstalled game or abandoned download.')}>
      {tr('Nettoyage des restes', 'Leftover cleanup')}{rows.length ? ` · ${bytes(total)}` : ''}</SettingsControl></Row>
    {open && rows.map(o => <Row key={o.id}><SettingsControl layout="below" data-gd-leftover={o.kind} aria-disabled={!!busy || undefined}
      description={leftoverNote(o, bytes)} onClick={() => { void remove(o); }}>
      {busy === o.id ? tr('Suppression…', 'Deleting…') : `${tr('Supprimer', 'Delete')} · ${leftoverLabel(o)}`}</SettingsControl></Row>)}
  </>;
}
