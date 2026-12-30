import {declaredSourceDate,declaredVersionLabel} from './releasePresentationEvidence';
import { comparableReleaseVersions, compareReleaseVersions } from '../steamLikeVersion';
import { tr, versionWords } from './i18n';

const text = (value: unknown) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
const normalized = (value: string) => value.replace(/^v(?=\d)/i, '').toLowerCase();
/** A source's own label of a version when it reads as one (« 1.2 · Build 95163 »), else its number (« V 447 [43.0.-1.0] » → 447). */
const readable = (label: string) => label && label.length <= 40 && !/[[\]{}<>]/.test(label) && /\d/.test(label) ? label : versionWords(label);
/** The names a player knows the catalogue's sources by (« ankergames » → « AnkerGames »). */
const SOURCE_NAMES: Record<string, string> = { ankergames: 'AnkerGames', steamrip: 'SteamRIP', fitgirl: 'FitGirl', dodi: 'DODI', elamigos: 'ElAmigos',
  linuxrulez: 'LinuxRuleZ', gog: 'GOG', itch: 'itch.io', 'itch.io': 'itch.io', hydra: 'Hydra', onlinefix: 'Online-Fix', 'online-fix': 'Online-Fix',
  gamedrive: 'GameDrive', repacklab: 'RepackLab', kaoskrew: 'KaOsKrew', gload: 'gload', steamunlocked: 'SteamUnlocked', igggames: 'IGG Games',
  skidrow: 'Skidrow', codex: 'CODEX', rune: 'RUNE', tenoke: 'TENOKE', empress: 'EMPRESS', steam: 'Steam', epic: 'Epic Games', local: '' };
/** A source's name in a player's words: a known name as it is written, else the name without its web address and joining
 * marks, each word with its capital (« my-games.net » → « My Games »); '' for a number or an internal word. */
export function sourceWords(raw: unknown): string {
  const v = text(raw).slice(0, 80);
  if (!v || /^\d+$/.test(v)) return '';
  const low = v.toLowerCase().replace(/^https?:\/\//, '').replace(/^www\./, '');
  const key = low.replace(/\.(?:com|net|org|io|to|cc|ru|me|xyz|lol|app|site)(?:\/.*)?$/, '');
  if (['manifest', 'gamesourcehub', 'source', 'unknown', 'provider'].includes(key)) return '';
  if (key in SOURCE_NAMES) return SOURCE_NAMES[key];
  const bare = key.replace(/[^a-z0-9]/g, '');
  if (bare in SOURCE_NAMES) return SOURCE_NAMES[bare];
  // a name already written with capitals (« GameDrive », « CODEX ») is kept as its source writes it
  if (/[A-Z]/.test(v) && !/^https?:/i.test(v)) return v.replace(/[_]+/g, ' ').trim().slice(0, 40);
  return key.split(/[-_. ]+/).filter(Boolean).map((w) => w[0].toUpperCase() + w.slice(1)).join(' ').slice(0, 40);
}

/** Presentation only. Never changes update eligibility or picks an installation source. */
export function gameVersionModel(game: any = {}, sources?: any[]) {
  game = game || {};
  const rows: any[] = (Array.isArray(sources) ? sources : Array.isArray(game.sources) ? game.sources : []).filter((row: any) => row && typeof row === 'object');
  const installed = game.installed === true, known = typeof game.installed === 'boolean';
  // a version only when it looks like one (« From 16.8 GB », « 12 Go » are the source's size, never the game's version)
  const current = installed ? text(game.installed_version) : '';   // compared as the source wrote it, shown by versionWords
  const proposed = text(game.update_version);
  const target = proposed ? rows.find(row => text(row.version) === proposed &&
    (!game.update_provider || row.provider === game.update_provider) && (!game.update_source_id || row.id === game.update_source_id)) : rows.find(row => text(row.version));
  const detected = proposed || text(target?.version);
  const comparable = !!(current && detected && comparableReleaseVersions(current, detected));
  const identical = !!(current && detected && normalized(current) === normalized(detected));
  const newer = !!(installed && proposed && game.update_available && comparable && compareReleaseVersions(proposed, current) > 0);
  const status = !installed ? known ? tr('Non installé','Not installed') : tr('Installation non vérifiée','Install not checked')
    : !current ? tr('Version locale inconnue','Local version unknown') : newer ? tr('Mise à jour disponible','Update available')
    : identical ? tr('Version détectée identique','Detected version identical') : detected && !comparable ? tr('Versions à vérifier','Versions to check') : tr('Jeu installé','Game installed');
  return {
    installed, current: versionWords(current) || (installed ? tr('Inconnue','Unknown') : known ? tr('Non installé','Not installed') : tr('Non vérifiée','Not checked')),
    detected: readable(declaredVersionLabel(target,detected)) || versionWords(detected) || tr('Non renseignée','Not given'), rawDetected:detected, detectedLabel: proposed ? tr('Version proposée','Offered version') : tr('Référence du catalogue','Catalog reference'),
    status, newer, identical, uncertain: installed && (!current || !!detected && !comparable),
    source: sourceWords(target?.origin_source || target?.provider), store: sourceWords(target?.release_store), group: text(target?.release_group),
    date: declaredSourceDate(target)?.value ?? text(target?.release_date), dateLabel:declaredSourceDate(target)?.label||tr('Date déclarée','Declared date'),
    note: !detected ? tr('Aucune version de référence publiée dans les informations chargées.','No reference version published in the loaded information.')
      : !proposed ? tr('Cette version provient d’une source du catalogue ; elle ne garantit pas la version la plus récente pour chaque édition.','This version comes from a catalog source; it does not guarantee the latest version for each edition.')
      : !current && installed ? tr('La version locale doit être vérifiée avant de comparer ou d’appliquer une version.','The local version must be checked before comparing or applying a version.')
      : !comparable && installed ? tr('Les formats de version ne permettent pas une comparaison automatique fiable.','The version formats do not allow a reliable automatic comparison.') : '',
  };
}
