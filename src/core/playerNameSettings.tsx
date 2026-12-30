import { useEffect, useState } from 'react';
import { TextField } from '@decky/ui';
import { SettingsControl } from './settingsControl';
import { applyPlayerName } from './playerName';
import { tr } from './i18n';
import { CxField, gdFont, said } from '../ui/gd';

export const PLAYER_NAME_RULE = tr('3 à 15 lettres sans accent, chiffres, « _ », « - » ou « . ».', '3 to 15 unaccented letters, digits, “_”, “-” or “.”.');

/** « Pseudo dans les jeux »: chosen once, with Steam's keyboard; empty, the name Steam shows is used. */
export function PlayerNameSettings({ value, persist }: { value: string; persist: (patch: any, message: string) => Promise<boolean> }) {
  const [draft, setDraft] = useState(value || ''), [busy, setBusy] = useState(false), [used, setUsed] = useState('');
  useEffect(() => setDraft(value || ''), [value]);
  // On opening, and each time the saved value changes: the backend applies the name to the games at once and answers the one in use.
  useEffect(() => { let alive = true; void applyPlayerName().then((told) => { if (alive) setUsed(told.name); }); return () => { alive = false; }; }, [value]);
  const save = async () => {
    if (busy) return;
    setBusy(true);
    try { await persist({ player_name: draft.trim() }, draft.trim() ? said.ok(tr('Pseudo enregistré', 'Name saved')) : said.ok(tr('Pseudo effacé : le nom Steam est repris', 'Name cleared: your Steam name is used again'))); } finally { setBusy(false); }
  };
  return <div data-gd-player-name style={{ display: 'flex', flexDirection: 'column', gap: 10, width: '100%' }}>
    <div style={{ fontSize: gdFont.meta, opacity: .75, lineHeight: 1.5 }}>{tr('Le nom porté dans les jeux qui en gardent un (Call of Duty 2, Call of Duty 4, World at War, seuls ou par CB Launcher). Le Catalogue le leur donne avant le lancement : ils ne demandent plus de créer un profil au clavier. Les jeux lancés par Plutonium prennent le nom du compte Plutonium.', 'The name you go by in games that keep one (Call of Duty 2, Call of Duty 4, World at War, alone or through CB Launcher). The Catalog hands it to them before launch, so they no longer ask you to create a profile with the keyboard. Games started through Plutonium use the Plutonium account’s name.')}</div>
    {/* No keyboard needed to go back to the name Steam shows (one press). */}
    <SettingsControl aria-disabled={busy || !value || undefined} description={value ? undefined : tr('En service.', 'In use.')} onClick={async () => { if (busy || !value) return; setBusy(true); try { setDraft(''); await persist({ player_name: '' }, said.ok(tr('Pseudo effacé : le nom Steam est repris', 'Name cleared: your Steam name is used again'))); } finally { setBusy(false); } }}>{tr('Reprendre mon nom Steam', 'Use my Steam name')}</SettingsControl>
    <CxField><TextField label={tr('Pseudo dans les jeux', 'In-game name')} value={draft} onChange={(event: any) => setDraft(String(event.target.value))} /></CxField>
    {/* Above the button: below it, this line stood under the foot of the quick access panel. */}
    <div data-gd-player-name-used style={{ fontSize: gdFont.meta, opacity: .65 }}>{PLAYER_NAME_RULE}{used ? tr(` Nom utilisé en ce moment : « ${used} »${value ? '' : ', tiré du nom Steam'}.`, ` Name in use right now: “${used}”${value ? '' : ', taken from your Steam name'}.`) : ''}</div>
    <SettingsControl aria-disabled={busy || undefined} onClick={save}>{busy ? tr('Enregistrement…', 'Saving…') : tr('Enregistrer le pseudo', 'Save the name')}</SettingsControl>
  </div>;
}
