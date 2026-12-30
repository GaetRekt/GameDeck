/** « Le jeu s'est fermé tout de suite »: the probable causes the backend read in the game's own logs
 * (core/launch_causes.py), each with GameDeck's own action when there is one: the game's components, a check of its
 * files. A cause whose remedy is another Proton points at the « Réessayer avec Proton » choices of the same window. */
import { useState } from 'react';
import { tr, said } from './i18n';
import { cx, GdButton } from '../ui/gd';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';

export type LaunchCause = { kind: string; text: string; action: '' | 'components' | 'verify' | 'proton'; detail?: string };
type Call = (name: string) => (...args: any[]) => Promise<any>;

const KINDS = new Set(['unimplemented', 'vcredist', 'dotnet', 'missing_dll', 'missing_file', 'anticheat']);
const ACTIONS = new Set(['', 'components', 'verify', 'proton']);

/** The causes as the backend sent them, four at most; anything else is dropped. */
export function launchCauses(info: any): LaunchCause[] {
  const rows = Array.isArray(info?.causes) ? info.causes : [];
  const out: LaunchCause[] = [];
  for (const row of rows) {
    const text = typeof row?.text === 'string' ? row.text.trim() : '';
    if (!text || !KINDS.has(row?.kind) || out.some(c => c.kind === row.kind)) continue;
    out.push({ kind: row.kind, text: text.slice(0, 600), action: ACTIONS.has(row?.action) ? row.action : '', detail: typeof row?.detail === 'string' ? row.detail.slice(0, 120) : '' });
    if (out.length >= 4) break;
  }
  return out;
}

/** What a press does, said when it is over. */
async function act(rpc: Call, action: LaunchCause['action'], catalogId: string): Promise<string> {
  try {
    if (action === 'components') {
      const r = await rpc('install_catalog_windows_deps')(catalogId);
      if (!r?.ok) return said.error(String(r?.error || tr('Composants non installés', 'Components not installed')));
      return r.failed ? tr('Certains composants ne se sont pas installés : voir le journal', 'Some components did not install: see the log') : tr('Composants installés : relancer le jeu', 'Components installed: start the game again');
    }
    if (action === 'verify') {
      const r = await rpc('verify_catalog')(catalogId);
      const failed = (Array.isArray(r?.checks) ? r.checks : []).filter((x: any) => !x?.ok).map((x: any) => String(x?.label || x?.id || '')).filter(Boolean);
      if (r?.ok) return tr('Fichiers vérifiés : rien ne manque', 'Files checked: nothing is missing');
      return said.error(failed.length ? failed.join(', ') : String(r?.error || tr('Vérification impossible', 'Verification failed')));
    }
  } catch (e: any) { return said.error(String(e?.message || e || tr('Erreur', 'Error'))); }
  return '';
}

export function LaunchCausesCard({ info, rpc }: { info: any; rpc: Call }) {
  const [busy, setBusy] = useState(''), [said, setSaid] = useState('');
  if (!info?.quick) return null;
  const causes = launchCauses(info), catalogId = String(info?.catalog_id || '');
  const run = async (cause: LaunchCause) => {
    if (busy) return;
    setBusy(cause.kind); setSaid('');
    setSaid(await act(rpc, cause.action, catalogId)); setBusy('');
  };
  const label = (action: LaunchCause['action']) => action === 'components' ? tr('Installer les composants du jeu', 'Install the game’s components') : tr('Vérifier les fichiers', 'Check the files');
  return <div data-gd-crash-causes style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 12, border: `1px solid ${cx.line}`, borderRadius: cx.radius, background: cx.surface }}>
    <div style={{ fontSize: 16, fontWeight: 600 }}>{tr('Le jeu s’est fermé tout de suite', 'The game closed at once')}</div>
    {!causes.length && <div style={{ fontSize:FS_META, lineHeight: 1.45, color: cx.dim }}>{tr('Ses messages d’erreur ne disent pas pourquoi.', 'Its error messages do not say why.')}</div>}
    {causes.map(cause => <div key={cause.kind} data-gd-crash-cause={cause.kind} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ fontSize:FS_META, lineHeight: 1.45 }}>{cause.text}</div>
      {cause.action === 'proton' && <div style={{ fontSize:FS_META, color: cx.dim }}>{tr('Autre version : « Réessayer avec Proton » ci-dessous', 'Another version: “Retry with Proton” below')}</div>}
      {(cause.action === 'components' || cause.action === 'verify') && !!catalogId && info?.managed &&
        <GdButton data-gd-crash-cause-action={cause.action} aria-disabled={!!busy || undefined} style={busy ? { opacity: .62 } : undefined} onClick={() => { void run(cause); }}>
          {busy === cause.kind ? tr('En cours…', 'Working…') : label(cause.action)}</GdButton>}
    </div>)}
    {!!said && <div data-gd-crash-cause-said style={{ fontSize:FS_META }}>{said}</div>}
  </div>;
}
