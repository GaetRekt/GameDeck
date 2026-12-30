import { tr } from './i18n';
/** The « Gérer » menu of a game listed up to fifteen entries in one column: the update, the removal, six pages of
 * sources, five actions on the files, three on the sheet. Entries that go together are put behind one entry that
 * opens them — when there are at least two; an entry alone of its kind stays where it was. Nothing is removed. */
export type ManageEntry = 'separator' | { label: string; onSelected: () => any; group?: string; tone?: string; disabled?: boolean; id?: string };
export const MANAGE_GROUPS: Record<string, string> = { sources: tr('Pages des sources…','Source pages…'), files: tr('Fichiers du jeu…','Game files…'), sheet: tr('Fiche et métadonnées…','Page and metadata…') };

export function groupManageItems(items: ManageEntry[], open: (title: string, entries: ManageEntry[]) => boolean, failed: () => void = () => {}): ManageEntry[] {
  const members: Record<string, ManageEntry[]> = {};
  for (const item of items) if (item !== 'separator' && item.group && MANAGE_GROUPS[item.group]) (members[item.group] ||= []).push(item);
  const out: ManageEntry[] = [], placed = new Set<string>();
  for (const item of items) {
    const group = item !== 'separator' ? item.group : undefined;
    if (!group || !MANAGE_GROUPS[group] || members[group].length < 2) { out.push(item); continue; }
    if (placed.has(group)) continue;
    placed.add(group);
    const title = MANAGE_GROUPS[group];
    out.push({ label: title, onSelected: () => { if (!open(title.replace(/…$/, ''), members[group])) failed(); } });
  }
  return out;
}
