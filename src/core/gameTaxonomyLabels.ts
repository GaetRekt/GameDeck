import { normalizeSteamLanguage, steamLanguageLocale } from './steamLanguage';

// Display only: canonical source/filter keys and unknown custom labels stay intact.
const FRENCH: Record<string, Record<string, string>> = {
  genres: {casual:'Détente',building:'Construction','point-and-click':'Pointer-cliquer',"hack and slash/beat 'em up":'Beat them all',adventure:'Aventure',indie:'Indépendant',puzzle:'Réflexion',shooter:'Tir',racing:'Course',strategy:'Stratégie',simulator:'Simulation',platform:'Plateformes',platformer:'Plateformes','free-to-play':'Gratuit',fighting:'Combat',music:'Musique',tactical:'Tactique','visual novel':'Roman visuel','turn-based strategy (tbs)':'Stratégie au tour par tour','real time strategy (rts)':'Stratégie en temps réel','role-playing (rpg)':'RPG','first person':'Première personne','third person':'Troisième personne','puzzle solving':'Réflexion',sport:'Sport','turn-based':'Tour par tour','card & board game':'Cartes et plateau','card game':'Jeu de cartes','tower defense':'Tower defense',management:'Gestion',managerial:'Gestion','story rich':'Narratif',isometric:'Vue isométrique',atmospheric:'Atmosphérique','free to play':'Gratuit','early access':'Accès anticipé','quiz/trivia':'Quiz',pinball:'Flipper',logic:'Logique',driving:'Conduite','top-down':'Vue de dessus',lifestyle:'Vie quotidienne','real-time':'Temps réel'},
  modes: {'single player':'Solo',singleplayer:'Solo',multiplayer:'Multijoueur','co-operative':'Coopération',cooperative:'Coopération','co-op':'Coopération','split screen':'Écran partagé','massively multiplayer online (mmo)':'MMO'},
  themes: {fantasy:'Fantastique','open world':'Monde ouvert',horror:'Horreur',survival:'Survie','science fiction':'Science-fiction',historical:'Historique',stealth:'Infiltration',comedy:'Comédie',kids:'Enfants',drama:'Drame',mystery:'Mystère',warfare:'Guerre',sandbox:'Bac à sable',educational:'Éducatif'},
  perspectives: {'first person':'Vue à la première personne','third person':'Vue à la troisième personne',"bird view / isometric":'Vue isométrique','side view':'Vue de côté','text':'Texte','virtual reality':'Réalité virtuelle'},
};

export function gameTaxonomyLabels(values: readonly string[], kind: string, language: string): string[] {
  const translations=steamLanguageLocale(normalizeSteamLanguage(language)).startsWith('fr')?(kind==='genres'?{...FRENCH.perspectives,...FRENCH.themes,...FRENCH.modes,...FRENCH.genres}:FRENCH[kind]):undefined;
  const result:string[]=[];
  for(const value of values){
    const label=translations?.[value.toLowerCase()]||value;
    if(!result.some(old=>old.toLocaleLowerCase()===label.toLocaleLowerCase()))result.push(label);
  }
  return result;
}
