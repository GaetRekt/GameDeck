/** « Pendant une partie »: what goes on while a game runs, one section of the settings — the downloads (their speed), the files being
 * installed, the catalogue's update — and the same three choices one press away from Téléchargements, in Steam's own menu. */
import { Menu, MenuGroup, MenuItem, showContextMenu } from '@decky/ui';
import { FaCheck, FaGamepad } from 'react-icons/fa';
import { said } from '../ui/gd';
import { SettingChoice } from './settingChoice';
import { StoreAction } from './storeAction';
import { U } from './sizeUnits';
import { tr } from './i18n';

type Persist = (patch: Record<string, unknown>, message?: any) => Promise<any>;
export type PlayChoice = { name: string; label: string; value: string; options: { data: string; label: string }[]; description: string; patch: (value: string) => Record<string, unknown> };
export function playChoices(settings: any): PlayChoice[] {
  const s = settings || {}, wait = { data: 'wait', label: tr('Attendre la fin de la partie', 'Wait for the end of the game') }, on = { data: 'on', label: tr('Continuer, en priorité basse', 'Go on, at low priority') };
  return [
    { name: 'while_playing', label: tr('Téléchargements', 'Downloads'), value: s.pause_downloads_while_playing ? 'pause' : String(s.download_limit_while_playing || 0),
      options: [{ data: '0', label: tr('Continuer, à pleine vitesse', 'Go on, at full speed') }, ...[2, 5, 10].map((n) => ({ data: String(n), label: tr(`Limité à ${n} ${U[2]}/s`, `Limited to ${n} ${U[2]}/s`) })), { data: 'pause', label: tr('En pause', 'Paused') }],
      description: tr('Limité : ils ralentissent au débit choisi, pour un jeu en ligne fluide. En pause : ils s’arrêtent au lancement d’un jeu et reprennent à sa fin.','Limited: they slow down to the chosen rate, for smooth online play. Paused: they stop when a game starts and resume when it ends.'),
      patch: (v) => ({ pause_downloads_while_playing: v === 'pause', download_limit_while_playing: v === 'pause' ? 0 : Number(v) || 0 }) },
    { name: 'installs_while_playing', label: tr('Installation des fichiers', 'Installing files'), value: s.hold_installs_while_playing ? 'wait' : 'on', options: [on, wait],
      description: tr('Ne concerne que l’installation automatique : une installation commencée ou lancée à la main va à son terme.','Automatic installs only: one already started, or started by hand, goes to its end.'),
      patch: (v) => ({ hold_installs_while_playing: v === 'wait' }) },
    { name: 'sync_while_playing', label: tr('Mise à jour du catalogue', 'Catalog update'), value: s.catalog_sync_while_playing ? 'on' : 'wait', options: [wait, on],
      description: tr('Attendre : une mise à jour en cours s’arrête au lancement d’un jeu et reprend après la partie.', 'Wait: an update under way stops when a game starts and is taken up again after it.'),
      patch: (v) => ({ catalog_sync_while_playing: v === 'on' }) },
  ];
}
const chosenWord = (c: PlayChoice, value = c.value) => c.options.find((o) => o.data === value)?.label || value;
/** Inside a sentence: « Pendant une partie : continuer, à pleine vitesse ». */
const inLine = (c: PlayChoice) => chosenWord(c).replace(/^./, (x) => x.toLowerCase());
const choose = (c: PlayChoice, value: string, persist: Persist) => persist(c.patch(value), said.ok(tr(`Pendant une partie · ${c.label} : ${chosenWord(c, value)}`, `While a game runs · ${c.label}: ${chosenWord(c, value)}`)));
/** The lines of the settings' section. */
export const PlaySettings = ({ settings, persistSetting, Row }: { settings: any; persistSetting: Persist; Row: any }) => <>{playChoices(settings).map((c) =>
  <Row key={c.name}><SettingChoice name={c.name} label={c.label} value={c.value} options={c.options} description={c.description} persist={(v) => choose(c, v, persistSetting)} /></Row>)}</>;
/** The button of Téléchargements: it says what the downloads do during a game, and opens the three choices. */
export function PlaySettingsButton({ settings, persistSetting }: { settings: any; persistSetting: Persist }) {
  const all = playChoices(settings), entries = (c: PlayChoice) => c.options.map((o) => <MenuItem key={o.data} selected={o.data === c.value} onSelected={() => { if (o.data !== c.value) void choose(c, o.data, persistSetting); }}>
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}><span aria-hidden="true" style={{ width: 16, display: 'inline-flex' }}>{o.data === c.value ? <FaCheck /> : null}</span>{o.label}</span></MenuItem>);
  const open = (at?: EventTarget) => showContextMenu(<Menu label={tr('Pendant une partie', 'While a game runs')}>{all.map((c) => (MenuGroup ? <MenuGroup key={c.name} label={tr(`${c.label} : ${chosenWord(c)}`, `${c.label}: ${chosenWord(c)}`)}>{entries(c)}</MenuGroup>
    : <MenuItem key={c.name} onSelected={() => { setTimeout(() => showContextMenu(<Menu label={c.label}>{entries(c)}</Menu>, at), 0); }}>{tr(`${c.label} : ${chosenWord(c)}`, `${c.label}: ${chosenWord(c)}`)}</MenuItem>))}</Menu>, at);
  return <StoreAction data-gd-while-playing onOKActionDescription={tr('Choisir', 'Choose')} onClick={(e: any) => open(e?.currentTarget)}><FaGamepad aria-hidden="true" /> {tr(`Pendant une partie : ${inLine(all[0])}`, `While a game runs: ${inLine(all[0])}`)}</StoreAction>;
}
