/** « Succès » on the Steam page of a GameDeck game, under « Ton activité »: what its Steam emulator unlocked
 * (`core/gameDeckAchievements`), read at the end of each session. Unlocked over total with a bar, then the list, folded
 * until asked: one stop per achievement, so ↑ ↓ read it with the controller. Nothing is shown for a game without such a
 * file. A hidden achievement still locked keeps its secret, as on Steam. */
import { useEffect, useState } from 'react';
import { Focusable } from '@decky/ui';
import { EVENT, getAchievements, loadAchievements, type AchievementItem, type AchievementRecord } from './core/gameDeckAchievements';
import { formatNewsDate } from './steamCatalogContextData';
import { tr, lang } from './core/i18n';
import { gx } from './core/gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';

// The emulator's name (« EMPRESS », « Goldberg ») is no word for a player: the achievements are « saved on the console »
export const ACHIEVEMENTS_CSS = `
.gd-ach{display:flex;flex-direction:column;gap:10px;margin-top:22px;min-width:0}
.gd-ach-head{display:flex;flex-wrap:wrap;align-items:center;gap:8px 18px;padding:16px 18px;border-radius:var(--cx-radius,4px);background:${gx.surface}}
.gd-ach-count{font-size:28px;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}.gd-ach-count small{font-size:16px;opacity:.6;font-weight:500}
.gd-ach-meter{flex:1;min-width:0;display:flex;flex-direction:column;gap:6px}.gd-ach-meter span{font-size:${FS_META};opacity:.7}
.gd-ach-bar{height:8px;border-radius:999px;overflow:hidden;background:${gx.line}}.gd-ach-bar>i{display:block;height:100%;background:${gx.accent}}
.gd-ach-row{display:grid;grid-template-columns:48px minmax(0,1fr) auto;align-items:center;gap:14px;padding:10px 14px;border-radius:var(--cx-radius,4px);background:${gx.surface};scroll-margin:110px 0 30px}
.gd-ach-row img,.gd-ach-row .gd-ach-blank{width:48px;height:48px;border-radius:4px;object-fit:cover;background:${gx.line}}
.gd-ach-row[data-locked] img{filter:grayscale(1);opacity:.55}.gd-ach-row[data-locked] b{opacity:.75}
.gd-ach-row b{display:block;font-size:16px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.gd-ach-row p{margin:2px 0 0;font-size:${FS_META};opacity:.7;line-height:1.4}
.gd-ach-row>span{font-size:${FS_META};opacity:.7;text-align:right;white-space:nowrap}
`;
const pct = (n: number) => `${n.toFixed(1).replace('.', tr(',', '.'))}${tr(' %', '%')}`;
/** Unlocked first, the latest on top; then the locked ones, the most common first. */
export function achievementOrder(items: AchievementItem[]): AchievementItem[] {
  return [...items].sort((a, b) => Number(b.unlocked) - Number(a.unlocked) || (a.unlocked ? b.time - a.time : (b.percent ?? -1) - (a.percent ?? -1)));
}
export function achievementState(item: AchievementItem): string {
  if (item.unlocked) return item.time ? tr(`Débloqué le ${formatNewsDate(item.time, lang === 'fr' ? 'french' : 'english')}`, `Unlocked ${formatNewsDate(item.time, 'english')}`) : tr('Débloqué', 'Unlocked');
  if (item.progress && item.progress.max > 0) return `${item.progress.current}/${item.progress.max}`;
  return item.percent != null ? tr(`${pct(item.percent)} des joueurs`, `${pct(item.percent)} of players`) : tr('Verrouillé', 'Locked');
}
const scroll = (event: any) => { try { event?.currentTarget?.scrollIntoView?.({ block: 'nearest' }); } catch { /* focus stays */ } };

export function AchievementsView({ record, open, toggle }: { record: AchievementRecord; open: boolean; toggle: () => void }) {
  const share = record.total ? Math.round(record.unlocked * 100 / record.total) : 0;
  return <section className="gd-ach" data-gd-achievements={record.appid}>
    <style>{ACHIEVEMENTS_CSS}</style>
    <h3 className="gd-steam-context-title">{tr('Succès', 'Achievements')}</h3>
    <Focusable className="gd-ach-head" data-gd-native-stop="achievements" tabIndex={0} role="button" aria-expanded={open} onActivate={toggle} onGamepadFocus={scroll}
      onOKActionDescription={open ? tr('Replier la liste', 'Fold the list') : tr('Voir la liste', 'See the list')}
      aria-label={tr(`Succès ${record.unlocked} sur ${record.total}`, `Achievements ${record.unlocked} of ${record.total}`)}>
      <div className="gd-ach-count">{record.unlocked}<small> / {record.total}</small></div>
      <div className="gd-ach-meter"><div className="gd-ach-bar" aria-hidden="true"><i style={{ width: `${share}%` }}/></div>
        <span>{record.all_unlocked ? tr('Tous les succès sont débloqués', 'Every achievement is unlocked') : tr(`${share} % débloqués`, `${share}% unlocked`)} · {tr('enregistrés sur la console', 'saved on the console')}</span></div>
      <span>{open ? tr('Replier la liste', 'Fold the list') : tr(`Voir les ${record.total} succès`, `See the ${record.total} achievements`)}</span>
    </Focusable>
    {open && achievementOrder(record.items).map((item) => {
      const icon = item.unlocked ? item.icon || item.icon_locked : item.icon_locked || item.icon;
      return <Focusable key={item.id} className="gd-ach-row" data-gd-native-stop={'achievement-' + item.id} data-locked={item.unlocked ? undefined : ''}
        tabIndex={0} role="group" onActivate={() => {}} onGamepadFocus={scroll} aria-label={`${item.name} · ${achievementState(item)}`}>
        {icon ? <img src={icon} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer"/> : <span className="gd-ach-blank" aria-hidden="true"/>}
        <div><b>{item.name}</b>{item.description ? <p>{item.description}</p> : item.hidden && !item.unlocked ? <p>{tr('Succès caché', 'Hidden achievement')}</p> : null}</div>
        <span>{achievementState(item)}</span>
      </Focusable>;
    })}
  </section>;
}

export function NativeGameAchievements({ appId }: { appId: number }) {
  const [record, setRecord] = useState<AchievementRecord | null>(() => getAchievements(appId));
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let alive = true;
    const again = () => { if (alive) setRecord(getAchievements(appId)); };
    if (appId > 0) void loadAchievements(appId).then((r) => { if (alive) setRecord(r); });
    window.addEventListener(EVENT, again);
    return () => { alive = false; window.removeEventListener(EVENT, again); };
  }, [appId]);
  return record && record.total > 0 ? <AchievementsView record={record} open={open} toggle={() => setOpen(!open)}/> : null;
}
