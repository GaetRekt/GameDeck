import { cloneElement, isValidElement } from 'react';
import { basicAppDetailsSectionStylerClasses, playSectionClasses } from '@decky/ui';
import { GD_STEAM_CLASSES, steamClassOf } from './core/steamClassNames';

export function classOf(x:any){return typeof x?.props?.className==='string'?x.props.className:'';}
export function isNativePlayNode(x:any){
  // DFL's table first, Steam's alias on the new client after (core/steamClassNames)
  const c=classOf(x);if(!c)return false;
  const play=steamClassOf(playSectionClasses,'Container',GD_STEAM_CLASSES.playSection),styler=steamClassOf(basicAppDetailsSectionStylerClasses,'PlaySection',GD_STEAM_CLASSES.playStyler);
  return (!!play&&c.includes(play))||(!!styler&&c.includes(styler));
}

/** Steam occasionally wraps the real Play section one or two React levels deeper.
 * Locate the *local* children array that owns it instead of falling back to a distant
 * InnerContainer sibling. This keeps GameDeck physically adjacent to Steam's Play row. */
type PlayAnchor={children:any[];indexes:number[];depth:number};
function playAnchorIn(value:any,depth=0):PlayAnchor|null{
  if(depth>10||value==null)return null;
  const children=Array.isArray(value)?value:value?.props?.children;
  if(Array.isArray(children)){
    const indexes:number[]=[];children.forEach((x:any,i:number)=>{if(isNativePlayNode(x))indexes.push(i);});
    if(indexes.length)return {children,indexes,depth};
    for(const child of children){const found=playAnchorIn(child,depth+1);if(found)return found;}
    return null;
  }
  return playAnchorIn(children,depth+1);
}
export function nativePlayAnchor(children:any[]):PlayAnchor|null{return playAnchorIn(children);}
export function nativePlayIndexes(children:any[]){return nativePlayAnchor(children)?.indexes||[];}
export function nativePlayIndex(children:any[]){
  for(let i=0;i<children.length;i++)if(isNativePlayNode(children[i])||playAnchorIn(children[i],1))return i;
  return -1;
}

/** Preserve Steam's real Play subtree byte-for-byte; only annotate its local wrapper. */
export function nativePlayHost(native:any){
  if(!isValidElement(native))return native;
  const props:any=(native as any).props||{};const cls=String(props.className||'');
  const className=cls.includes('gamedeck-native-play-host')?cls:`${cls} gamedeck-native-play-host`.trim();
  return cloneElement(native as any,{className,'data-gamedeck-native-play-host':'1'});
}
export function installAtNativePlay(children:any[], el:any):boolean{
  const found=nativePlayAnchor(children);if(!found)return false;
  const {children:owner,indexes}=found;
  // Keep every Steam wrapper. Some Gaming Mode builds render responsive/hidden variants.
  for(const i of indexes)owner[i]=nativePlayHost(owner[i]);
  const anchor=indexes[indexes.length-1];
  owner.splice(Math.min(anchor+1,owner.length),0,el);
  return true;
}
