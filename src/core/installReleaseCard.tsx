import {declaredBonusBadge,declaredCardDate,releaseRunsOnLabel} from './releasePresentationEvidence';
import { releaseEditionTitle } from './releaseEditionTitle';
import { installSourcePlatformError } from './payloadPlatform';
import { gamePlatformLabels } from '../steamCatalogContextLabels';
import { DialogButton } from '@decky/ui';
import { FaCheckCircle, FaCircle } from 'react-icons/fa';
import { CONTENT_UPDATE_ONLY, gib, sourceVersionLabel, readableProviderName, sourceCapabilityBadges, sourceContentLabel, sourceDateLabel, sourceDlcLabel, sourceLanguageLabel } from '../steamLikeMetadata';
import { hypervisorBadges, sourceReadinessState } from '../steamLikeHypervisor';
import { tr } from './i18n';

// A card shows what is known. A value that only says « unknown » is left out.
const SAYS_NOTHING = /^(inconnue?s?|non précisée?s?|transport à déterminer|mode de téléchargement à déterminer|méthode à vérifier|unknown|not specified|transport to determine|download mode to determine|method to check)(\s|·|$)/i;
/** One « Date » column: the publication; the catalogue's first sighting only as a last resort, said so (« vue le »). */
function cardDate(s: any): string {
  const declared = declaredCardDate(s); if (!declared) return sourceDateLabel(s);
  const shown = declared.value ? sourceDateLabel({ published_at: declared.value }) : '';
  return shown && declared.seen ? tr(`vue le ${shown}`,`seen on ${shown}`) : shown;
}
const known = (value: unknown): string => { const text = String(value ?? '').trim(); return text && !SAYS_NOTHING.test(text) ? text : ''; };

/** One controller stop per release; no installation until the confirmation step. */
export function InstallReleaseCard({ s, i, selected, confirmed, installable, onClick, onDetails, preferredFocus, recommended, installedVersion = '', methodTitle = tr('Mode de téléchargement à déterminer','Download mode to determine') }: any) {
  const provider = readableProviderName(s), usable = installable(s), chosen = selected && confirmed;
  const same = !!installedVersion && String(s?.version || '').trim().replace(/^v(?=\d)/i, '').toLowerCase() === String(installedVersion).trim().replace(/^v(?=\d)/i, '').toLowerCase();
  const edition=releaseEditionTitle(s);
  const subtitle = Array.from(new Set([s?.release_store, s?.release_group].map((value: any) => String(value || '').trim()).filter((value: string) => value && value.toLowerCase() !== provider.toLowerCase()))).join(' · ');
  const platforms=releaseRunsOnLabel(s)||gamePlatformLabels(s?.platforms).join(' · ');
  const dlc = sourceDlcLabel(s).replace(/^DLC\s*:\s*/i, '').trim();
  const version = known(sourceVersionLabel(s?.version,s));
  const facts = ([[tr('Taille','Size'), gib(s?.size_bytes)], ['Date', cardDate(s)], [tr('Contenu','Content'), sourceContentLabel(s)], [tr('Langues','Languages'), sourceLanguageLabel(s)], [tr('Méthode','Method'), methodTitle], ['DLC', dlc]] as Array<[string, unknown]>)
    .map(([label, value]) => [label, known(value)] as [string, string]).filter(([, value]) => value);
  const bonus=declaredBonusBadge(s);
  const badges = Array.from(new Set([...sourceCapabilityBadges([s]), ...hypervisorBadges(s),...(bonus?[bonus]:[])]));
  const readiness = ({ready:tr('Prête à télécharger','Ready to download'),runtime:tr('Lien actualisé à l’installation','Link refreshed at install'),resolver:tr('Lien à vérifier','Link to check'),interactive:tr('Vérification sur la page de l’hébergeur','Check on the host’s page'),broken:tr('Lien indisponible','Link unavailable')} as Record<string,string>)[sourceReadinessState(s)] || '';
  const platformError=installSourcePlatformError(s);
  const unavailable = platformError ? tr('macOS uniquement','macOS only') : String(s?.kind || '').toLowerCase() === 'metadata' ? tr('Lien non installable','Link not installable') : sourceContentLabel(s) === CONTENT_UPDATE_ONLY ? tr('Jeu installé requis','Installed game required') : tr('Indisponible','Unavailable');
  return <DialogButton data-gd-source-choice={i} data-gd-edition-current={same || undefined} preferredFocus={preferredFocus}
    className={`gd-dialog-control gd-release-card gd-edition-card${chosen ? ' gd-release-selected' : ''}`} aria-pressed={chosen} aria-disabled={!usable || undefined} disabled={!usable}
    onClick={() => { if (usable) onClick?.(); }} onOKActionDescription={usable ? tr('Choisir','Choose') : undefined}
    {...(onDetails ? { onSecondaryButton: onDetails, onSecondaryActionDescription: tr('Détails','Details') } : {})}>
    <div className="gd-release-card-inner gd-edition-inner">
      <div className="gd-edition-heading"><span className="gd-release-provider-mark" aria-hidden="true">{provider.slice(0, 2).toUpperCase()}</span>
        <div className="gd-edition-identity"><span className="gd-edition-provider">{provider}{recommended && <span className="gd-edition-recommendation">{tr('Recommandée','Recommended')}</span>}</span>
          {version && <div className="gd-edition-version" data-gd-version-known><span>Version</span><strong>{version}</strong></div>}
          {edition && <span className="gd-edition-name" data-gd-release-edition>{edition}</span>}
          {subtitle && <span className="gd-edition-subtitle">{subtitle}</span>}
        </div><span className="gd-edition-selection">{chosen ? <FaCheckCircle aria-hidden="true" /> : <FaCircle aria-hidden="true" />}{!usable && <span>{unavailable}</span>}</span>
      </div>
      {facts.length > 0 && <div className="gd-edition-facts">{facts.map(([label, value]) => <div className="gd-edition-fact" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>}
      <div className="gd-edition-notes">{platforms && <span data-gd-release-platform>{tr('Plateforme : ','Platform: ')}{platforms}</span>}{(platformError||readiness) && <span>{platformError||readiness}</span>}{same && <span className="gd-edition-current">{tr('Version installée identique','Same as the installed version')}</span>}{badges.map(value => <span key={value}>{value}</span>)}</div>
    </div>
  </DialogButton>;
}
