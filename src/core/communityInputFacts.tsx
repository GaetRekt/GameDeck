import { tr } from './i18n';
type InputFact = { mode: string; scheme: string; client?: string };
type Metadata = { status?: string; facts?: InputFact[]; runtime_verified?: boolean; automatic_configuration?: boolean };
const MODES: Record<string,string> = { singleplayer: tr('Solo','Single-player'), multiplayer: tr('Multijoueur','Multiplayer') };
const own=(values:Record<string,string>, key:unknown)=>typeof key==='string'&&Object.prototype.hasOwnProperty.call(values,key);
const SCHEMES: Record<string,string> = { keyboard_mouse_emulation: tr('Clavier/souris à émuler','Keyboard/mouse to emulate'), native_gamepad: tr('Manette annoncée','Controller announced') };

/** Supplier documentation is descriptive; it cannot change Steam Input or a launcher. */
export function CommunityInputFacts({ metadata }: { metadata?: Metadata }) {
  if (metadata?.status !== 'documented' || metadata.runtime_verified !== false || metadata.automatic_configuration !== false) return null;
  const facts = Array.isArray(metadata.facts) ? metadata.facts.slice(0,2).filter(f=>f&&own(MODES,f.mode)&&own(SCHEMES,f.scheme)) : [];
  if (!facts.length) return null;
  return <aside data-gd-launcher-input>
    <strong>{tr('Commandes annoncées','Announced controls')}</strong>
    <dl>{facts.map((fact,index)=>{
      const client=typeof fact.client==='string'&&/^[\p{L}\p{N}_ .()+-]{1,60}$/u.test(fact.client)?fact.client:'';
      return <div key={fact.mode+':'+index}><dt>{MODES[fact.mode]}{client?' · '+client:''}</dt><dd>{SCHEMES[fact.scheme]}</dd></div>;
    })}</dl>
    <small>{tr('Documentation du client · comportement sur cette installation à vérifier.','Client documentation · behaviour on your install still to be checked.')}</small>
  </aside>;
}
