import { localDateTime } from './core/steamLanguage';
import { useEffect, useRef, useState } from 'react';
import { DialogButton, Focusable, Menu, MenuItem, MenuSeparator, ModalRoot, showContextMenu } from '@decky/ui';
import { rememberOpener, showModalWithFocusReturn } from './core/focusReturn';
import { call, clearDialogError, setDialogError } from './steamLikeShared';
import { DriveList, useDrives, defaultDrive } from './steamLikeDrives';
import { sanitizeFrontendError } from './core/frontendError';
import { BusyButton } from './controllerBusyButton';
import { bytes } from './controllerFiles';

import { linearRowButton } from './controllerLinearNav';
import { tr, said } from './core/i18n'; import { cx } from './ui/gd';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
function DrivePicker({ closeModal, title, current, onDone }: any) {
  const rows = useDrives();
  const cancelRef=useRef<HTMLDivElement|null>(null);
  const [drive, setDrive] = useState('');
  const others = (rows || []).filter((r: any) => !current || !String(current).startsWith(String(r.path).replace(/\/$/, '') + '/'));
  const effectiveDrive = drive || (rows && others.length ? defaultDrive(others) : '');
  useEffect(() => { if (rows && !drive && effectiveDrive) setDrive(effectiveDrive); }, [rows, effectiveDrive]);
  const finish = (v: any) => { onDone(v); closeModal?.(); };
  const Root: any = ModalRoot;
  return (
    <Root closeModal={() => finish(null)} onCancel={() => finish(null)}>
      <Focusable key={rows===null?'drives-loading':'drives-loaded'} autoFocus flow-children="column" style={{ display: 'flex', flexDirection: 'column', gap: 10, minWidth: 420 }}>
        <div style={{ fontSize: 20, fontWeight: 700 }}>{title}</div>
        {rows === null ? <div style={{ fontSize:FS_META, opacity: 0.7 }}>{tr('Lecture des disques…','Reading the drives…')}</div>
          : others.length ? <DriveList rows={others} selected={effectiveDrive} onSelect={setDrive} need={0} preferred />
          : <div style={{ fontSize:FS_META, opacity: 0.7 }}>{tr('Aucun autre emplacement disponible.','No other location available.')}</div>}
        <Focusable flow-children="row" style={{ display: 'flex', gap: 8, marginTop: 6 }} onButtonDown={linearRowButton}>
          <DialogButton ref={cancelRef} preferredFocus={rows===null||!others.length} onClick={() => finish(null)}>{tr('Annuler','Cancel')}</DialogButton>
          <DialogButton disabled={!effectiveDrive} onClick={() => finish(effectiveDrive)} style={{ background: cx.accent, color: cx.onAccent }}>{tr('Déplacer','Move')}</DialogButton>
        </Focusable>
      </Focusable>
    </Root>
  );
}

/** Pick another library drive for "Déplacer le dossier d'installation". */
export function openDrivePicker(title: string, currentDir = ''): Promise<string | null> {
  return new Promise((resolve) => {
    let settled = false;
    const done = (v: any) => { if (!settled) { settled = true; resolve(v || null); } };
    clearDialogError();
    try { showModalWithFocusReturn(<DrivePicker title={title} current={currentDir} onDone={done} />); }
    catch (e) { setDialogError(e); console.error('[GameDeck] drive picker', sanitizeFrontendError(e)); done(null); }
  });
}

/** `current`: the choice in place, said in words after the label (« · actuel ») — never a « ✓ » written before it. */
export type ManageItem = { label: string; onSelected: () => void | Promise<void>; tone?: 'destructive' | 'emphasis' | 'positive'; disabled?: boolean; current?: boolean } | 'separator';

/** Steam's native context menu (same component as Steam's ⚙ "Gérer" menu). */
export function showManageMenu(anchor: EventTarget | undefined, title: string, items: ManageItem[]) {
  try {
    // A dialog or the browser opened from an item gives the focus back to this anchor.
    rememberOpener(anchor && typeof (anchor as any).closest === 'function' ? anchor as Element : null);
    showContextMenu(
      <Menu label={title}>
        {items.map((it, i) => it === 'separator'
          ? <MenuSeparator key={`sep-${i}`} />
          : <MenuItem key={it.label} tone={it.tone} disabled={it.disabled} onSelected={() => {
              try { void Promise.resolve(it.onSelected()).catch((e) => console.error('[GameDeck] menu', sanitizeFrontendError(e))); }
              catch (e) { console.error('[GameDeck] menu', sanitizeFrontendError(e)); }
            }}>{it.label}{it.current ? tr(' · actuel', ' · current') : ''}</MenuItem>)}
      </Menu>,
      anchor,
    );
    return true;
  } catch (e) {
    console.error('[GameDeck] context menu', sanitizeFrontendError(e));
    return false;
  }
}

// ------------------------------------------------------------------ saves (+ hardening)
function SavesDialog({ closeModal, catalogId, title, pickFolder, confirm }: any) {
  const [st, setSt] = useState<any>(null);
  const firstActionRef=useRef<HTMLDivElement|null>(null);
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState('');
  const load = async () => {
    const r = await call('get_catalog_saves', catalogId);
    setSt(r);
    if (!r?.ok) setMsg(said.error(r?.error || tr('Impossible de lire les sauvegardes','Could not read the saves')));
    return r;
  };
  useEffect(() => { void load(); }, []);
  const run = async (label: string, fn: () => Promise<any>, ok: (r: any) => string) => {
    setBusy(label); setMsg('');
    try {
      const r = await fn();
      setMsg(r?.ok ? ok(r) : said.error(r?.error || tr('Échec','Failed')));
      await load();
      return r;
    } catch (e: any) {
      const safe = sanitizeFrontendError(e?.message || e || tr('Erreur','Error'));
      setMsg(said.error(safe));
      return { ok: false, error: safe };
    } finally { setBusy(''); }
  };
  const chooseFolder = async () => {
    const v = await pickFolder(st?.save_path || st?.configured_path || st?.home || '');
    if (!v) return;
    await run(tr('Enregistrement…','Saving…'), () => call('update_catalog_extras', catalogId, { save_path: v }), () => said.ok(tr('Dossier des sauvegardes défini','Saves folder set')));
  };
  const Root: any = ModalRoot;
  const when = (t: number) => localDateTime(t);
  return (
    <Root closeModal={closeModal} onCancel={closeModal}>
      {/* Remount once the state is loaded so autoFocus lands on the first action,
          not on « Fermer » (the only control present while « Lecture… » was shown). */}
      <Focusable key={st ? 'saves-loaded' : 'saves-loading'} autoFocus flow-children="column" style={{ display: 'flex', flexDirection: 'column', gap: 8, minWidth: 440 }}>
        <div style={{ fontSize: 20, fontWeight: 700 }}>{tr('Sauvegardes · ','Saves · ')}{title}</div>
        {!st ? <div style={{ fontSize:FS_META, opacity: 0.7 }}>{tr('Lecture…','Reading…')}</div> : <>
          <div style={{ fontSize:FS_META, opacity: 0.8 }}>{tr('État : ','State: ')}<b>{!st.save_path && !st.configured_path ? tr('à configurer','to set up') : st.state || '—'}</b>{st.auto ? tr(' · sauvegarde automatique en fin de session',' · automatic save at the end of a session') : ''}</div>
          <div style={{ fontSize:FS_META, opacity: 0.6, wordBreak: 'break-all' }}>{tr('Jeu : ','Game: ')}{st.save_path || (st.configured_path ? st.configured_path + tr(' (invalide)',' (invalid)') : tr('dossier non défini','folder not set'))}{tr(' · Copies : ',' · Copies: ')}{st.root}</div>
          <Focusable flow-children="column" style={{ display: 'flex', flexDirection: 'column', gap: 8, width: '100%' }}>
            <DialogButton ref={firstActionRef} preferredFocus onClick={()=>{if(!busy)void chooseFolder();}} aria-disabled={!!busy||undefined} style={busy?{opacity:0.62}:undefined}>{(st.save_path || st.configured_path) ? tr('Changer le dossier du jeu…','Change the game folder…') : tr('Choisir le dossier des sauvegardes du jeu…','Choose the game’s saves folder…')}</DialogButton>
            {st.configured && <BusyButton onClick={() => run(tr('Sauvegarde…','Saving…'), () => call('backup_catalog_saves', catalogId), (r) => r.unchanged ? said.ok(tr('Déjà à jour','Already up to date')) : said.ok(tr('Sauvegarde créée','Save created')))} busy={!!busy}>{tr('Sauvegarder maintenant','Save now')}</BusyButton>}
            {(st.save_path || st.configured_path) && <BusyButton busy={!!busy} onClick={async () => {
              if (!await confirm(tr('Désactiver les sauvegardes de ce jeu','Turn off saves for this game'), tr('Oublier le dossier choisi ? Les copies déjà faites sont gardées.','Forget the folder chosen? The copies already made are kept.'), tr('Désactiver','Turn off'))) return;
              await run(tr('Désactivation…','Turning off…'), () => call('update_catalog_extras', catalogId, { save_path: '' }), () => said.ok(tr('Sauvegarde automatique désactivée pour ce jeu','Automatic save turned off for this game')));
            }}>{tr('Désactiver pour ce jeu','Turn off for this game')}</BusyButton>}
          </Focusable>
          {(st.backups || []).length > 0 && <div style={{ fontSize:FS_META, opacity: 0.7, marginTop: 4 }}>{tr('Restaurer une sauvegarde · ','Restore a save · ')}{(((st.backups || []).length)+' '+(((st.backups || []).length)>1?tr('copies','copies'):tr('copie','copy')))}, {bytes((st.backups || []).reduce((sum: number, b: any) => sum + (Number(b.bytes) || 0), 0))}</div>}
          <Focusable flow-children="column" style={{ display: 'flex', flexDirection: 'column', gap: 4, maxHeight: 260, overflowY: 'auto' }}>
            {(st.backups || []).slice(0, 10).map((b: any) => (
              <Focusable key={b.id} flow-children="row" onButtonDown={linearRowButton} style={{ display: 'flex', gap: 6 }}>
                <BusyButton busy={!!busy} style={{ textAlign: 'left', minHeight: 0, padding: '6px 10px', flex: '1 1 auto', minWidth: 0 }}
                  onClick={async () => {
                    if (!await confirm(tr('Restaurer les sauvegardes','Restore the saves'), tr(`Remplacer les sauvegardes actuelles par celles du ${when(b.created_at)} ? L’état actuel est d’abord sauvegardé.`,`Replace the current saves with those of ${when(b.created_at)}? The current state is saved first.`), tr('Restaurer','Restore'))) return;
                    await run(tr('Restauration…','Restoring…'), () => call('restore_catalog_saves', catalogId, b.id), () => said.ok(tr('Sauvegardes restaurées','Saves restored')));
                  }}>
                  {when(b.created_at)} · {(b.files+' '+(b.files>1?tr('fichiers','files'):tr('fichier','file')))}{Number(b.bytes) > 0 ? ` · ${bytes(Number(b.bytes))}` : ''} · {b.reason}{b.host ? ` · ${b.host}` : ''}
                </BusyButton>
                <BusyButton busy={!!busy} data-gd-save-delete style={{ minHeight: 0, padding: '6px 10px', flex: '0 0 auto', minWidth: 0, width: 'auto' }}
                  onClick={async () => {
                    if (!await confirm(tr('Supprimer cette copie','Delete this copy'), tr(`Supprimer la copie du ${when(b.created_at)} ? Les sauvegardes du jeu ne sont pas touchées ; cette copie ne pourra plus être restaurée.`,`Delete the copy of ${when(b.created_at)}? The game’s saves are not touched; this copy can no longer be restored.`), tr('Supprimer','Delete'))) return;
                    await run(tr('Suppression…','Deleting…'), () => call('delete_catalog_save', catalogId, b.id), (r) => said.ok(tr('Copie supprimée','Copy deleted')) + (Number(r.freed) > 0 ? ` · ${bytes(Number(r.freed))}`+tr(' libérés',' freed') : ''));
                  }}>
                  {tr('Supprimer','Delete')}
                </BusyButton>
              </Focusable>
            ))}
          </Focusable>
        </>}
        {(busy || msg) && <div style={{ fontSize:FS_META }}>{busy || msg}</div>}
        <DialogButton onClick={() => closeModal?.()}>{tr('Fermer','Close')}</DialogButton>
      </Focusable>
    </Root>
  );
}

/** Steam Cloud-like saves dialog. ``pickFolder``/``confirm`` come from controllerUx. */
export function openSavesDialog(catalogId: string, title: string, pickFolder: (start: string) => Promise<string>, confirm: (t: string, b: string, ok: string) => Promise<boolean>) {
  try { showModalWithFocusReturn(<SavesDialog catalogId={catalogId} title={title} pickFolder={pickFolder} confirm={confirm} />); return true; }
  catch (e) { console.error('[GameDeck] saves dialog', sanitizeFrontendError(e)); return false; }
}
