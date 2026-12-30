import { gameTaxonomyLabels } from './core/gameTaxonomyLabels';
import { gamePlatformLabels, gameDateLabel } from './steamCatalogContextLabels';
import { useState } from 'react';
import { Focusable } from '@decky/ui';
import { SteamPageAction } from './core/storeAction';
import { NativeContextReader } from './steamCatalogContextSurface';
import { GameVersionDetails } from './core/gameVersionDetails';
import { playTogetherLabel } from './core/playTogether';
import { PlayersOnline } from './core/playersOnline';
import { deckNote } from './shared/storeText';
import { tr, isFrench } from './core/i18n';

const joined=(values:any[])=>values.filter(Boolean).join(' · ');
function rows(items:Array<[string,any]>){return <dl className="gd-game-info-facts">{items.filter(([,v])=>v!==''&&v!=null).map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;}
export function NativeGameInformation({game:g,data:d,open}:{game:any;data:any;open:(url:string,hint?:Element|null)=>void}){
  const [technical,setTechnical]=useState(false);
  const several=g.installed_splitdeck_many?tr('à plusieurs','more than two'):tr('à deux','two');
  const names=(values:string[],kind:string)=>gameTaxonomyLabels(values,kind,d.steamLanguage||'english');
  const hero=String(g.artwork?.hero||g.artwork?.header||d.shots[0]||'');
  const deck=deckNote(d.steamDeck,isFrench);   // Steam's own verdict, in the words of the store's sheet
  const core:Array<[string,any]>=[[tr('Développement','Developer'),joined(d.developers)],[tr('Édition','Publisher'),joined(d.publishers)],[tr('Sortie','Release date'),gameDateLabel(d.releaseDate,d.steamLanguage)],['Genres',joined(names(d.genres,'genres'))]];
  const play:Array<[string,any]>=[[tr('Modes de jeu','Game modes'),joined(names(d.gameModes,'modes'))],[tr('Joueurs','Players'),d.maxPlayers>0?tr(`Jusqu’à ${d.maxPlayers}`,`Up to ${d.maxPlayers}`):''],[tr('Coopération','Co-op'),d.coop?tr('Annoncée','Announced'):''],[tr('Multijoueur','Multiplayer'),d.multi?tr('Annoncé','Announced'):''],[tr('Écran partagé','Split screen'),d.splitscreen?tr('Annoncé','Announced'):''],[tr('Langues','Languages'),d.officialLanguages?.length?joined(d.officialLanguages):d.languages.length?joined(d.languages):d.languageCount?tr(`${d.languageCount} langues annoncées`,`${d.languageCount} languages announced`):''],[tr('Plateformes annoncées','Platforms announced'),joined(gamePlatformLabels(d.declaredPlatforms||d.platforms))]];
  const universe:Array<[string,any]>=[[tr('Thèmes','Themes'),joined(names(d.themes,'themes'))],['Perspectives',joined(names(d.perspectives,'perspectives'))],[tr('Séries','Series'),joined([...d.franchises,...d.collections])]];
  return <section data-gd-native-information>
    <div className="gd-game-info-banner">{/^https:\/\//.test(hero)&&<img src={hero} alt="" loading="lazy" decoding="async"/>}<div><small>{tr('Informations sur le jeu','About the game')}</small><h2>{g.title}</h2><p>{joined(names(d.genres,'genres').slice(0,3))}</p>{playTogetherLabel(d)&&<p data-gd-play-together>{playTogetherLabel(d)}</p>}{g.installed&&g.installed_splitdeck_photon&&<p data-gd-splitdeck-photon>{tr(`Peut se jouer ${several} avec SplitDeck (serveur Photon local)`,`Can be played by ${several} on this console with SplitDeck (local Photon server)`)}</p>}{g.installed&&!g.installed_splitdeck_photon&&(g as any).installed_splitdeck_two&&<p data-gd-splitdeck-two>{tr(`Peut se jouer ${several} avec SplitDeck`,`Can be played by ${several} on this console with SplitDeck`)}</p>}<PlayersOnline appid={d.aid}/></div>
      {d.rating>0&&<strong className="gd-game-info-score"><b>{Math.round(Math.min(100,d.rating))}</b><span>{tr('/ 100 · Métadonnées','/ 100 · Metadata')}</span></strong>}
    </div>
    <Focusable flow-children="row" className="gd-game-info-columns">
      <Focusable flow-children="column" className="gd-game-info-main">
        <NativeContextReader kind="about" title={tr('À propos du jeu','About the game')}>{d.steamLanguage&&d.steamLanguage!=='english'&&d.descriptionMatchesEnglish===true&&<p className="gd-steam-muted">{tr('Steam fournit ici le même texte que dans sa version anglaise.','Steam gives the same text here as in its English version.')}</p>}<p className="gd-game-info-description">{d.description||tr('La description de ce jeu n’a pas encore été renseignée.','This game has no description yet.')}</p></NativeContextReader>
        {universe.some(([,v])=>v)&&<NativeContextReader kind="universe" title={tr('L’univers du jeu','The game’s world')}>{rows(universe)}</NativeContextReader>}
        {(d.protondb?.tier||deck)&&<NativeContextReader kind="compatibility" title={tr('Compatibilité PC','PC compatibility')}>{deck&&<p data-gd-steam-deck={d.steamDeck}>{deck}</p>}{d.protondb?.tier&&<p>ProtonDB · {d.protondb.tier}</p>}<p className="gd-steam-muted">{tr('La compatibilité dépend de la version et de la méthode d’installation choisies.','Compatibility depends on the version and the install method chosen.')}</p></NativeContextReader>}
      </Focusable>
      <Focusable flow-children="column" className="gd-game-info-side">
        <NativeContextReader kind="essentials" title={tr('L’essentiel','Key facts')}>{core.some(([,v])=>v)?rows(core):<p>{tr('Informations non publiées.','No information published.')}</p>}</NativeContextReader>
        <NativeContextReader kind="installation" title={tr('Versions et installation','Versions and install')}><GameVersionDetails game={g} sources={d.sources} language={d.steamLanguage}
          availability={`${Number.isFinite(Number(g.source_count))&&g.source_count!=null?Math.max(0,Math.floor(Number(g.source_count))):(d.sources||[]).length} ${(Number.isFinite(Number(g.source_count))&&g.source_count!=null?Math.max(0,Math.floor(Number(g.source_count))):(d.sources||[]).length)>1?'versions':'version'}${tr(' dans le catalogue local',' in the local catalog')}`} /></NativeContextReader>
        <NativeContextReader kind="gameplay" title={tr('Comment jouer','How to play')}>{play.some(([,v])=>v)?rows(play):<p>{tr('Modes et langues non renseignés.','Modes and languages not listed.')}</p>}<p className="gd-steam-muted">{tr('Les modes annoncés ne garantissent pas le fonctionnement en ligne de chaque version.','Announced modes don’t guarantee that online play works in every version.')}</p></NativeContextReader>
        {!!d.aid&&<SteamPageAction data-gd-native-stop="official-store" onClick={(event:any)=>open(`https://store.steampowered.com/app/${d.aid}/`,event?.currentTarget)}>{tr('Page du Magasin Steam ↗','Steam Store page ↗')}</SteamPageAction>}
      </Focusable>
    </Focusable>
    <p className="gd-game-info-provenance">{d.metadataState==='loading'?tr('Fiche du catalogue en ligne en cours…','Adding the online catalog’s details…'):d.metadataState==='available'?tr('Informations de Steam, du catalogue en ligne et des sources.','Information from Steam, the online catalog and the sources.'):tr('Informations locales disponibles ; les champs absents ne sont pas inventés.','Local information available; missing fields are not made up.')}</p>
    <SteamPageAction data-gd-native-stop="technical-toggle" aria-expanded={technical} onClick={()=>setTechnical(v=>!v)}>{technical?tr('Masquer les détails techniques','Hide the technical details'):tr('Voir les détails techniques','Show the technical details')}</SteamPageAction>
    {technical&&<NativeContextReader kind="identity" title={tr('Identité et détails techniques','Identity and technical details')}>{rows([[tr('Numéro Steam officiel','Official Steam number'),d.aid||tr('Non associé','Not linked')],[tr('Build Steam','Steam build'),d.steamBuild||tr('Non renseigné','Not given')],['Sources',joined(d.sourceNames)],...Object.entries(d.ids).filter(([k])=>['igdb_id','gog_id','itch_id'].includes(k)).map(([k,v])=>[k,String(v)] as [string,string])])}</NativeContextReader>}
  </section>;
}
