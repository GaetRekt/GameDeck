import { useEffect, useState } from 'react';
import { DialogButton, Focusable } from '@decky/ui';
import { call } from './steamLikeShared';
import { setFolderChoice } from './core/releaseListContext';
import { tr } from './core/i18n';

// Side by side: stacked, the two buttons made the location column scroll.
const SIDE = { flex: '1 1 0', minWidth: 0, padding: '4px 8px', minHeight: 32, fontSize:'var(--gd-fs-meta,16px)' } as const;

/** The game's folder, and when it exists, « Créer « Nom (2) » » (default) or « Écraser « Nom » ». */
export function InstallFolderChoice({ title, drive }: { title: string; drive: string }) {
  const [plan, setPlan] = useState<any>(null);
  const [choice, setChoice] = useState<'new' | 'replace'>('new');
  useEffect(() => {
    let alive = true; setPlan(null); setChoice('new'); setFolderChoice('');
    void Promise.resolve().then(() => call('get_install_folder_plan', String(title || ''), String(drive || '')))
      .then((p: any) => { if (alive && p?.ok) setPlan(p); }).catch(() => {});
    return () => { alive = false; };
  }, [title, drive]);
  useEffect(() => { setFolderChoice(!plan?.exists ? '' : choice === 'replace' && plan.replaceable ? `replace:${plan.name}` : `new:${plan.name}`); }, [choice, plan]);
  if (!plan?.name) return null;
  if (!plan.exists) return <div className="gd-install-muted" data-gd-install-folder="new">{tr('Dossier du jeu : ','Game folder: ')}{plan.name}</div>;
  const mark = (_on: boolean) => '';   // the choice made shows by aria-pressed (its look), no « ✓ » in the text
  return <Focusable data-gd-install-folder="exists" flow-children="column" className="gd-install-choice-block">
    <div className="gd-location-warning">{tr(`Le dossier « ${plan.name} » existe déjà.`,`The folder “${plan.name}” already exists.`)}</div>
    <Focusable flow-children="row" style={{ display: 'flex', gap: 8 }}>
      <DialogButton className="gd-dialog-control" style={SIDE} aria-pressed={choice === 'new'} onClick={() => setChoice('new')}>{mark(choice === 'new')}{tr(`Créer « ${plan.alternative} »`,`Create “${plan.alternative}”`)}</DialogButton>
      <DialogButton className="gd-dialog-control" style={SIDE} aria-pressed={choice === 'replace'} disabled={!plan.replaceable} onClick={() => { if (plan.replaceable) setChoice('replace'); }}>{mark(choice === 'replace')}{tr(`Écraser « ${plan.name} »`,`Overwrite “${plan.name}”`)}</DialogButton>
    </Focusable>
    {/* one short line, only when it says something the buttons do not: the body of the preparation must not scroll */}
    {(!plan.replaceable || choice === 'replace') && <div className="gd-install-muted">{!plan.replaceable ? tr(`Écraser impossible : ${plan.replace_refused}.`,`Can’t overwrite: ${plan.replace_refused}.`)
      : tr('Supprimé après réussite, remis en place sinon.','Deleted after success, put back otherwise.')}</div>}
  </Focusable>;
}
