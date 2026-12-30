import { FaArrowCircleUp, FaCalendarAlt, FaCheckCircle, FaHdd, FaLayerGroup, FaLink, FaQuestionCircle, FaTag } from 'react-icons/fa';
import { gameDateLabel } from '../steamCatalogContextLabels';
import { gameVersionModel } from './gameVersionModel';
import { GAME_VERSION_CSS } from './gameVersionStyles';
import { tr } from './i18n';

/** Inside the sheet's existing controller-readable group; no nested action or extra RPC. */
export function GameVersionDetails({ game, sources, availability, language = 'french' }: { game: any; sources?: any[]; availability?: string; language?: string }) {
  const model = gameVersionModel(game, sources);
  const Status = model.newer ? FaArrowCircleUp : model.identical ? FaCheckCircle : model.uncertain ? FaQuestionCircle : FaHdd;
  const origin = [...new Set([model.source, model.store, model.group].filter(Boolean))].join(' · ');
  return <div data-gd-version-details>
    <style>{GAME_VERSION_CSS}</style>
    <div className="gd-version-status" data-update={model.newer}><Status aria-hidden="true" /><span>{model.status}</span></div>
    <div className="gd-version-comparison">
      <div className="gd-version-fact" data-current><small><FaHdd aria-hidden="true" />{tr('Version installée','Installed version')}</small><strong>{model.current}</strong></div>
      <div className="gd-version-fact"><small><FaTag aria-hidden="true" />{model.detectedLabel}</small><strong>{model.detected}</strong></div>
    </div>
    {(origin || model.date) && <div className="gd-version-source">
      {origin && <span><FaLink aria-hidden="true" />{tr('Source de la référence :','Source of the reference:')} {origin}</span>}
      {model.date && <span><FaCalendarAlt aria-hidden="true" />{model.dateLabel} : {gameDateLabel(model.date, language)}</span>}
    </div>}
    {model.note && <p className="gd-version-note">{model.note}</p>}
    {availability && <div className="gd-version-availability"><FaLayerGroup aria-hidden="true" /><span>{availability}</span></div>}
    <p className="gd-version-note">{tr('La version et la source se choisissent au moment d’installer ou de mettre à jour le jeu.','The version and the source are chosen when installing or updating the game.')}</p>
  </div>;
}
