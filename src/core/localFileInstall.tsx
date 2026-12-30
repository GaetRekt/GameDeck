import { useRef, useState } from 'react';
import { Dropdown, Focusable, ModalRoot, TextField } from '@decky/ui';
import { showModalWithFocusReturn } from './focusReturn';
import { linearRowButton } from '../controllerLinearNav';
import { tr } from './i18n';
import { GdButton, said } from '../ui/gd';
import { expectInstall } from './requestedInstallDriver'; import { focusTransferRow } from './storeEntryFocus'; import { followTransfer } from './storeDownloads';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';

/** A game installed from a file on a USB stick, a drive or the home folder (backend: core/local_payload). */
export const LOCAL_FILE_EXTENSIONS = ['zip', '7z', 'rar', 'exe', '001'];
export const LOCAL_FILE_LABEL = tr('Depuis un fichier ou un support amovible', 'From a file or removable media');
export const LOCAL_FILE_HINT = tr('Une archive ou un programme d’installation · le fichier reste en place',
  'An archive or a setup program · the file stays where it is');

type Choice = { title: string; root: string };

function LocalInstallModal({ closeModal, seen, roots, size, onDone }: any) {
  const Root: any = ModalRoot;
  const [title, setTitle] = useState(String(seen.title || ''));
  const [root, setRoot] = useState('');
  const done = useRef(false);
  const finish = (value: Choice | null) => {
    if (done.current) return;
    done.current = true;
    onDone(value);
    closeModal?.();
  };
  const usable = (roots as any[]).filter(row => row?.path && !row.error);
  const current = usable.find(row => row.selected) || usable[0];
  const label = (row: any) => `${row.label || row.path} · ${size(row.free)} ${tr('libres', 'free')}`;
  const options = [{ data: '', label: current ? tr('Par défaut · ', 'Default · ') + label(current) : tr('Emplacement par défaut', 'Default location') },
    ...usable.filter(row => row !== current).map(row => ({ data: String(row.path), label: label(row) }))];
  const volumes = Number(seen.volumes || 1);
  const ready = !!title.trim();
  return (
    <Root closeModal={() => finish(null)} onCancel={() => finish(null)}>
      <Focusable autoFocus flow-children="column" data-gd-local-install style={{ display: 'flex', flexDirection: 'column', gap: 12, minWidth: 440, maxWidth: 720 }}>
        <div style={{ fontSize: 18, fontWeight: 600 }}>{tr('Installer depuis un fichier', 'Install from a file')}</div>
        <div style={{ fontSize:FS_META, opacity: .75, overflowWrap:'break-word' }}>
          {seen.name} · {size(seen.size)}{volumes > 1 ? ` · ${volumes} volumes` : ''}
        </div>
        <TextField spellCheck={false} label={tr('Nom du jeu', 'Game name')} value={title} onChange={(e: any) => setTitle(typeof e === 'string' ? e : String(e?.target?.value ?? ''))} />
        <div role="group" aria-label={tr('Emplacement d’installation', 'Install location')}>
          <div style={{ fontSize:FS_META, opacity: .75, marginBottom: 4 }}>{tr('Emplacement d’installation', 'Install location')}</div>
          <Dropdown rgOptions={options} selectedOption={root} onChange={(option: any) => setRoot(String(option?.data || ''))} />
        </div>
        <div style={{ fontSize:FS_META, opacity: .75 }}>{tr('Le Catalogue lit le fichier sur place : le support doit rester branché jusqu’à la fin de l’installation. Le fichier n’est jamais modifié ni supprimé.',
          'The Catalog reads the file where it is: keep the media plugged in until the installation ends. The file is never changed or deleted.')}</div>
        <Focusable flow-children="row" style={{ display: 'flex', gap: 8 }} onButtonDown={linearRowButton}>
          <GdButton disabled={!ready} onClick={() => ready && finish({ title: title.trim(), root })}>{tr('Installer', 'Install')}</GdButton>
          <GdButton onClick={() => finish(null)}>{tr('Annuler', 'Cancel')}</GdButton>
        </Focusable>
      </Focusable>
    </Root>
  );
}

function askLocalInstall(seen: any, roots: any[], size: (n: number) => string): Promise<Choice | null> {
  return new Promise(resolve => {
    try { showModalWithFocusReturn(<LocalInstallModal seen={seen} roots={roots} size={size} onDone={resolve} />); }
    catch { resolve(null); }
  });
}

/** Picker, then name and location, then the job: the transfer's own screen follows it from there. */
export async function installFromLocalFile(ctx: any): Promise<any | null> {
  const { actionRpc, pickFile, setMsg } = ctx;
  const size = (n: number) => (typeof ctx.bytes === 'function' ? ctx.bytes(n) : `${n}`);
  const where = await actionRpc('local_install_inspect', [], tr('Fichier local', 'Local file'), 15000);
  const file = await pickFile(String(where?.start || '/run/media'), LOCAL_FILE_EXTENSIONS);
  if (!file) return null;
  const seen = await actionRpc('local_install_inspect', [file], tr('Fichier local', 'Local file'), 30000);
  if (!seen?.ok) { if (!seen?.rpc_error) setMsg(said.error(seen?.error || tr('Fichier refusé', 'File refused'))); return null; }
  const roots = await actionRpc('get_storage_roots', [], tr('Stockage', 'Storage'), 20000);
  const choice = await askLocalInstall(seen, Array.isArray(roots) ? roots : [], size);
  if (!choice) return null;
  const r = await actionRpc('install_local_file', [seen.path, choice.title, { install_root: choice.root, ...((globalThis as any).GameDeckTrial ? { trial: true } : {}) }], tr('Installation', 'Installation'), 60000);
  if (!r?.ok || !r.torrent_job) { if (!r?.rpc_error) setMsg(said.error(r?.error || tr('Installation impossible', 'Installation failed'))); return null; }
  expectInstall(String(r.torrent_job.id || ''));   // its Steam shortcut, even when it is installed before the next look
  setMsg(said.ok(tr(`Installation de ${choice.title} lancée`, `Installing ${choice.title}`)));
  return r.torrent_job;
}

/** Followed as the Catalogue's other installs: its card in Téléchargements, under the focus, then « Jouer ». The panel, without cards: its page. */
export async function openLocalFileInstall(ctx: any): Promise<void> {
  const job = await installFromLocalFile(ctx);
  if (!job?.id) return;
  if (ctx.fullscreen) { if (ctx.view === 'downloads') followTransfer(job.id); else { focusTransferRow(job.id); ctx.setView('downloads'); } await ctx.refreshLive?.(); return; }
  ctx.setSelectedTorrentJob?.(job);
  ctx.setTorrentAnalysis?.(null);
  ctx.setView('torrent:' + job.id);
  await ctx.refreshLive?.();
}
