/** A debrid service, TorBox or Real-Debrid, whose key the user gives from the
 * phone. Off without a key. The page says which service and when its key was given — never the key, which GameDeck keeps
 * in its own file and never sends back. A game the service already holds downloads directly from it; anything else goes
 * the way it always went (qBittorrent). */
import { useEffect, useState } from 'react';
import { tr, said, locale } from './core/i18n';
import { CxMessage } from './ui/gd';

type Status = { configured?: boolean; provider?: string; name?: string; set_at?: number };

export function DebridPanel({ ctx }: { ctx: any }) {
  const { ButtonItem, PanelSection, PanelSectionRow, openPairing, passiveRpc, actionRpc } = ctx;
  const [st, setSt] = useState<Status | null>(null);
  const [said_, setSaid] = useState('');
  const load = async () => { try { const r = await passiveRpc('get_debrid_status', [], 8000); if (r && typeof r === 'object') setSt(r); } catch { /* left as it was */ } };
  useEffect(() => { void load(); }, []);
  const give = async (provider: 'torbox' | 'realdebrid', name: string) => {
    const r = await openPairing('debrid', tr(`Clé ${name}`, `${name} key`), provider);
    if (r?.ok) setSaid(said.ok(tr(`Clé ${name} enregistrée`, `${name} key saved`)));
    await load();
  };
  const remove = async () => {
    const r = await actionRpc('clear_debrid_key', [], tr('Retrait de la clé', 'Removing the key'));
    setSaid(r?.ok ? said.ok(tr('Clé retirée : service coupé', 'Key removed: service off')) : said.error(r?.error || tr('Clé non retirée', 'Key not removed')));
    await load();
  };
  const on = !!st?.configured;
  let when = '';
  try { if (on && st?.set_at) when = new Date(st.set_at * 1000).toLocaleDateString(locale, { day: 'numeric', month: 'long', year: 'numeric' }); } catch { when = ''; }
  return (
    <PanelSection title={tr('Service debrid (facultatif)', 'Debrid service (optional)')}>
      <PanelSectionRow>
        <div data-gd-debrid-state style={{ width: '100%', fontSize: 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))', lineHeight: 1.4 }}>
          {on ? tr(`${st?.name} · clé donnée${when ? ' le ' + when : ''}`, `${st?.name} · key given${when ? ' on ' + when : ''}`)
            : tr('Coupé : aucune clé donnée', 'Off: no key given')}
          <div style={{ opacity: .72, marginTop: 4 }}>{tr('Un jeu que le service garde déjà se télécharge en direct depuis lui ; sinon, comme avant.', 'A game the service already holds downloads directly from it; otherwise, as before.')}</div>
        </div>
      </PanelSectionRow>
      <PanelSectionRow><ButtonItem layout="below" data-gd-debrid-give="torbox" onClick={() => void give('torbox', 'TorBox')}>{tr('Donner la clé TorBox depuis le téléphone', 'Give the TorBox key from the phone')}</ButtonItem></PanelSectionRow>
      <PanelSectionRow><ButtonItem layout="below" data-gd-debrid-give="realdebrid" onClick={() => void give('realdebrid', 'Real-Debrid')}>{tr('Donner la clé Real-Debrid depuis le téléphone', 'Give the Real-Debrid key from the phone')}</ButtonItem></PanelSectionRow>
      {on && <PanelSectionRow><ButtonItem layout="below" data-gd-debrid-remove onClick={() => void remove()}>{tr('Retirer la clé', 'Remove the key')}</ButtonItem></PanelSectionRow>}
      {said_ && <PanelSectionRow><CxMessage text={said_} /></PanelSectionRow>}
    </PanelSection>
  );
}
