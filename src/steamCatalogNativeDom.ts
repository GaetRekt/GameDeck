import { useEffect, useRef } from 'react';
import { registerTelemetrySource } from './core/frontendTelemetry';
import { onCapture, take } from './core/inputBus';
import { tr } from './core/i18n';
import { GD_STEAM_CLASSES, steamClassOf } from './core/steamClassNames';

const PLAY_LABEL=/^(jouer|play|lancer|launch|stream|spielen|jugar|gioca|jogar)$/i;
const PLAY_TEXT=/\b(jouer|play|lancer|launch|stream|spielen|jugar|gioca|jogar)\b/i;
// Steam's primary action on a game that is not ready to play: « Installer », « Mettre à jour », « Reprendre »… Found as Play
// is (a game not installed had no anchor: the panel went after Steam's top bar), never relabelled.
const PRIMARY_LABEL=/^(installer|install|installieren|instalar|installa|mettre à jour|update|aktualisieren|actualizar|aggiorna|reprendre|resume|fortsetzen|reanudar|riprendi|retomar)$/i;

function asElement(value:any):HTMLElement|null{
  return value&&typeof value==='object'&&value.nodeType===1&&typeof value.getBoundingClientRect==='function'?value as HTMLElement:null;
}
function visible(el:HTMLElement):boolean{
  try{const r=el.getBoundingClientRect();const s=el.ownerDocument.defaultView?.getComputedStyle(el);return r.width>20&&r.height>16&&s?.display!=='none'&&s?.visibility!=='hidden'&&Number(s?.opacity||1)>0;}catch{return true;}
}
function labelsOf(el:HTMLElement):string[]{
  return [el.getAttribute('aria-label'),el.getAttribute('title'),el.textContent].map((x)=>String(x||'').trim()).filter(Boolean);
}
function hasPlayLabel(el:HTMLElement):boolean{return labelsOf(el).some((v)=>PLAY_LABEL.test(v)||PLAY_TEXT.test(v)||PRIMARY_LABEL.test(v));}
/** Where the status stands on the page. The portal's bridge is a hidden span whose box is (0,0): measured from there, the
 * top bar of Steam was the nearest « button ». Its first parent with a box is measured instead. */
function placedBox(status:HTMLElement):DOMRect{
  let el:HTMLElement|null=status;
  for(let i=0;el&&i<6;i++,el=el.parentElement){const r=el.getBoundingClientRect();if(r.width>0||r.height>0)return r;}
  return status.getBoundingClientRect();
}
/** The game's page that holds the status (Steam's InnerContainer), when the class is known: nothing outside it is its Play. */
function pageOf(status:HTMLElement):HTMLElement|null{
  const name=steamClassOf(undefined,'InnerContainer',GD_STEAM_CLASSES.innerContainer,status.ownerDocument);
  return name?status.closest<HTMLElement>('.'+name):null;
}
function distanceScore(el:HTMLElement,status:HTMLElement):number{
  try{
    const a=el.getBoundingClientRect(),b=placedBox(status);
    const ax=a.left+a.width/2,ay=a.top+a.height/2,bx=b.left+b.width/2,by=b.top+b.height/2;
    const d=Math.hypot(ax-bx,ay-by);let score=Math.max(-70,70-Math.round(d/8));
    const overlap=Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left));
    if(overlap>0)score+=20;if(a.bottom<=b.top+140)score+=12;return score;
  }catch{return 0;}
}
function candidateScore(el:HTMLElement,status:HTMLElement):number{
  if(!visible(el)||el.closest('.gd-managed-details-root,[data-gamedeck-play-portal-host="1"],#header,header'))return -999;
  const page=pageOf(status);if(page&&!page.contains(el))return -999;
  const labels=labelsOf(el);let score=0;
  if(labels.some((v)=>PLAY_LABEL.test(v)||PRIMARY_LABEL.test(v)))score+=150;else if(labels.some((v)=>PLAY_TEXT.test(v)))score+=85;
  if(el.tagName==='BUTTON'||el.getAttribute('role')==='button')score+=28;
  const tabindex=el.getAttribute('tabindex');if(tabindex!=null&&Number(tabindex)>=0)score+=14;
  const cls=String(el.className||'');if(/play|primary|action|button|focus/i.test(cls))score+=14;
  const r=el.getBoundingClientRect();score+=Math.min(20,Math.round((r.width*r.height)/4500));
  if(el.hasAttribute('disabled')||el.getAttribute('aria-disabled')==='true')score-=45;
  // A Steam container whose text includes « Jouer » (the whole play section, the
  // page body…) is not the button. Picking it put the companion action after the whole
  // container, out of the viewport (Options GameDeck at y=877 on 845 px).
  try{if(el.querySelectorAll('button,[role="button"],[tabindex]').length>2)score-=220;}catch{}
  score+=distanceScore(el,status);return score;
}
function actionableAncestor(raw:HTMLElement):HTMLElement{
  let el:HTMLElement|null=raw;
  for(let i=0;el&&i<5;i++,el=el.parentElement){
    if(el.tagName==='BUTTON'||el.getAttribute('role')==='button'||el.hasAttribute('tabindex'))return el;
  }
  return raw;
}
function rootsNearStatus(status:HTMLElement):HTMLElement[]{
  const roots:HTMLElement[]=[];
  const host=status.previousElementSibling as HTMLElement|null;
  if(host?.matches?.('.gamedeck-native-play-host,[data-gamedeck-native-play-host="1"]'))roots.push(host);
  const marked=status.parentElement?.querySelectorAll<HTMLElement>('.gamedeck-native-play-host,[data-gamedeck-native-play-host="1"]')||[];
  for(const el of Array.from(marked))if(!roots.includes(el))roots.push(el);
  let p=status.parentElement;for(let i=0;p&&i<9;i++,p=p.parentElement)if(!roots.includes(p))roots.push(p);
  return roots;
}

/** Find Steam's actually rendered primary action; score all labels + geometry. */
export function findRenderedNativePrimary(status:HTMLElement):HTMLElement|null{
  let best:HTMLElement|null=null,bestScore=90;
  const seen=new Set<HTMLElement>();
  const consider=(raw:HTMLElement)=>{
    const el=actionableAncestor(raw);if(seen.has(el))return;seen.add(el);
    const score=candidateScore(el,status);if(score>bestScore){best=el;bestScore=score;}
  };
  for(const root of rootsNearStatus(status)){
    for(const raw of Array.from(root.querySelectorAll<HTMLElement>('button,[role="button"],[tabindex],a')))consider(raw);
    if(bestScore>=190)return best;
  }
  // Gaming Mode can keep the real Play node in a sibling React subtree. Search only
  // inside the Steam document that actually owns our rendered status marker.
  for(const raw of Array.from(status.ownerDocument.querySelectorAll<HTMLElement>('button,[role="button"],[tabindex],a'))){
    if(!hasPlayLabel(raw))continue;consider(raw);
  }
  return best;
}

type ReactBinding={holder:any;key:string;original:any;wrapper:any};
type Saved={el:HTMLElement;aria:string|null;title:string|null;textNodes:Array<[Text,string]>;off:()=>void;reactBindings:ReactBinding[]};
function relabel(el:HTMLElement,label=tr('Installer','Install')):Array<[Text,string]> {
  const saved:Array<[Text,string]>=[];const nf=el.ownerDocument.defaultView?.NodeFilter?.SHOW_TEXT??4;const walker=el.ownerDocument.createTreeWalker(el,nf);let n:Node|null;
  while((n=walker.nextNode())){const t=n as Text;const raw=t.data;if(PLAY_TEXT.test(raw)){saved.push([t,raw]);t.data=raw.replace(PLAY_TEXT,label);}}
  if(!saved.length&&el.children.length===0&&String(el.textContent||'').trim()){const first=el.firstChild;if(first?.nodeType===3){const t=first as Text;saved.push([t,t.data]);t.data=label;}}
  return saved;
}
/** Write only real changes. setAttribute/classList.add with the current value
 * still queue a MutationObserver record; an earlier observer watched those very
 * attributes, so every pass re-triggered itself (runaway loop on the Installer page). */
function setAttr(el:HTMLElement,name:string,value:string){if(el.getAttribute(name)!==value)el.setAttribute(name,value);}
function addClass(el:HTMLElement,name:string){if(!el.classList.contains(name))el.classList.add(name);}
function stopActivation(event:any){take(event,'steamCatalogNativeDom');}
function privateReactProps(el:HTMLElement):any[]{
  const out:any[]=[];try{for(const key of Object.getOwnPropertyNames(el)){if(!/^__react(?:Props|EventHandlers|Events)\$.+/.test(key))continue;const holder=(el as any)[key];if(holder&&typeof holder==='object')out.push(holder);}}catch{}return out;
}
function patchReactActivation(saved:Saved,invoke:()=>void){
  let el:HTMLElement|null=saved.el;
  for(let depth=0;el&&depth<7;depth++,el=el.parentElement){
    for(const holder of privateReactProps(el)){
      for(const key of ['onClick','onActivate','onOKButton','onGamepadActivate','onSubmit']){
        const current=holder?.[key];if(typeof current!=='function')continue;
        if(saved.reactBindings.some((b)=>b.holder===holder&&b.key===key&&holder[key]===b.wrapper))continue;
        const binding:ReactBinding={holder,key,original:current,wrapper:null};binding.wrapper=(...args:any[])=>{stopActivation(args[0]);invoke();};
        try{holder[key]=binding.wrapper;saved.reactBindings.push(binding);}catch{}
      }
    }
  }
}
/** The label follows the GameDeck state (Installer → Téléchargement · 42 % →
 * Finaliser…). Text nodes are rewritten from their saved Steam original, so changing
 * the label never needs the word "Jouer" to still be on screen. */
function applyLabel(saved:Saved,label:string){
  for(const [node,raw] of saved.textNodes){
    if(!node.isConnected)continue;
    const want=PLAY_TEXT.test(raw)?raw.replace(PLAY_TEXT,label):label;
    if(node.data!==want)node.data=want;
  }
}
function ensureInstallerLabel(saved:Saved,invoke:()=>void,label=tr('Installer','Install')){
  try{
    setAttr(saved.el,'aria-label',label);setAttr(saved.el,'title',label);
    applyLabel(saved,label);
    const visibleText=String(saved.el.textContent||'');
    if(!visibleText.includes(label)&&PLAY_TEXT.test(visibleText)){const fresh=relabel(saved.el,label);for(const row of fresh)if(!saved.textNodes.some(([node])=>node===row[0]))saved.textNodes.push(row);}
    patchReactActivation(saved,invoke);
  }catch{}
}
function restore(saved:Saved|null){
  if(!saved)return;try{
    saved.off();saved.el.classList.remove('gamedeck-native-install-action');saved.el.removeAttribute('data-gamedeck-native-install');
    if(saved.aria==null)saved.el.removeAttribute('aria-label');else saved.el.setAttribute('aria-label',saved.aria);if(saved.title==null)saved.el.removeAttribute('title');else saved.el.setAttribute('title',saved.title);
    for(const [node,text] of saved.textNodes)if(node.isConnected)node.data=text;for(const b of saved.reactBindings){try{if(b.holder?.[b.key]===b.wrapper)b.holder[b.key]=b.original;}catch{}}
  }catch{}
}
function eventElement(event:Event):HTMLElement|null{
  const path=typeof (event as any).composedPath==='function'?(event as any).composedPath():[];
  for(const x of path){const el=asElement(x);if(el)return actionableAncestor(el);}
  const target=asElement(event.target);return target?actionableAncestor(target):null;
}
function likelyCurrentPlay(el:HTMLElement|null,status:HTMLElement|null,saved:Saved|null):boolean{
  if(!el||!status)return false;if(saved?.el===el||el.closest?.('[data-gamedeck-native-install="1"]'))return true;
  return hasPlayLabel(el)&&candidateScore(el,status)>=120;
}
/** Periodic safety pass (observers catch real changes much sooner). */
export const NATIVE_DOM_PERIOD_MS=1000;
export const NATIVE_DOM_COALESCE_MS=60;
/** Live counters for the diagnostic report (runaway = huge passes/min). */
export const nativeInstallBridgeStatus={enabled:0,passes:0,targetFound:false,label:'',lastPassAt:0,startedAt:0};
registerTelemetrySource('native_install_bridge',()=>{const s=nativeInstallBridgeStatus;const minutes=Math.max(1/60,(Date.now()-(s.startedAt||Date.now()))/60000);return {...s,passes_per_minute:s.startedAt?Math.round(s.passes/minutes):0};});
export type NativeInstallStatusRef={current:HTMLElement|null};

function localMutationRoot(marker:HTMLElement,target?:HTMLElement|null):HTMLElement {
  if(target){
    let root:HTMLElement|null=marker.parentElement;
    while(root&&root!==marker.ownerDocument.body){if(root.contains(target))return root;root=root.parentElement;}
  }
  let root=marker.parentElement||marker.ownerDocument.body;
  for(let i=0;i<4&&root.parentElement&&root.parentElement!==marker.ownerDocument.body;i++)root=root.parentElement;
  return root;
}

/**
 * Keep Steam's native focus node and repurpose only its semantics. Every DOM lookup
 * is performed in statusRef.current.ownerDocument (Steam's realm), never the Decky
 * plugin document. No focus(), tabindex mutation, scroll steering or navigation API.
 */
export function useNativeInstallDomBridge(appId:number,enabled:boolean,busy:boolean,onInstall:()=>void,statusRef:NativeInstallStatusRef,label=tr('Installer','Install')){
  const savedRef=useRef<Saved|null>(null),busyRef=useRef(busy),actionRef=useRef(onInstall),lastInvokeRef=useRef(0);busyRef.current=busy;actionRef.current=onInstall;
  const labelRef=useRef(label),kickRef=useRef<null|(()=>void)>(null);labelRef.current=label||tr('Installer','Install');
  // A new label (download progress, finalisation…) is applied on the next coalesced pass.
  useEffect(()=>{kickRef.current?.();},[label]);
  useEffect(()=>{
    if(!enabled||!appId)return;
    // Exactly one periodic timer and at most one coalesced pass. An earlier version re-armed a
    // 300 ms timer on every pass (one more endless chain per mutation-driven pass) and
    // observed class/aria-label/title on the whole Steam document while writing them.
    let alive=true,timer:any=null,pending:any=null;let observer:any=null,targetObserver:any=null,watched:HTMLElement|null=null,watchedRoot:HTMLElement|null=null,boundDoc:Document|null=null,offDocument=()=>{};
    const status=()=>{const marker=statusRef.current;return marker?.isConnected?marker:null;};
    const invoke=()=>{const now=Date.now();if(now-lastInvokeRef.current<220)return;lastInvokeRef.current=now;if(!busyRef.current)void actionRef.current();};
    const schedule=()=>{if(pending||!alive)return;pending=setTimeout(attach,NATIVE_DOM_COALESCE_MS);};
    const captureClick=(event:Event)=>{const marker=status(),el=eventElement(event);if(likelyCurrentPlay(el,marker,savedRef.current)){stopActivation(event);invoke();schedule();}};
    const captureKey=(event:KeyboardEvent)=>{if(event.key!=='Enter'&&event.key!==' ')return;const marker=status(),el=asElement(marker?.ownerDocument.activeElement);if(likelyCurrentPlay(el,marker,savedRef.current)){stopActivation(event);invoke();schedule();}};
    const unwatchTarget=()=>{try{targetObserver?.disconnect();}catch{}targetObserver=null;watched=null;};
    const watchTarget=(el:HTMLElement)=>{
      if(watched===el)return;unwatchTarget();watched=el;
      // Steam re-rendering its own label/aria on the Play node: watch that node only.
      try{const Mutation=el.ownerDocument.defaultView?.MutationObserver;if(Mutation){targetObserver=new Mutation(schedule);targetObserver.observe(el,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['aria-label','title']});}}catch{}
    };
    const unbindStructure=()=>{try{observer?.disconnect();}catch{}observer=null;watchedRoot=null;};
    const bindStructure=(root:HTMLElement)=>{
      if(watchedRoot===root)return;unbindStructure();watchedRoot=root;
      try{const Mutation=root.ownerDocument.defaultView?.MutationObserver;if(Mutation){observer=new Mutation(schedule);observer.observe(root,{subtree:true,childList:true});}}catch{}
    };
    const unbindDocument=()=>{if(!boundDoc)return;unbindStructure();offDocument();offDocument=()=>{};boundDoc=null;};
    const bindDocument=(doc:Document)=>{
      if(boundDoc===doc)return;unbindDocument();boundDoc=doc;const offClick=onCapture(doc,'click',captureClick,'steamCatalogNativeDom'),offKey=onCapture(doc,'keydown',captureKey,'steamCatalogNativeDom');offDocument=()=>{offClick();offKey();};
    };
    const dropOwnRecords=()=>{try{observer?.takeRecords?.();}catch{}try{targetObserver?.takeRecords?.();}catch{}};
    const attach=()=>{
      if(pending){clearTimeout(pending);pending=null;}
      if(!alive)return;
      const st=nativeInstallBridgeStatus;st.passes++;st.lastPassAt=Date.now();if(!st.startedAt)st.startedAt=st.lastPassAt;st.label=labelRef.current;st.targetFound=!!savedRef.current?.el?.isConnected;
      clearTimeout(timer);timer=null;
      const marker=status(),current=savedRef.current;
      const hidden=(marker?.ownerDocument as any)?.visibilityState==='hidden';
      if(!hidden){
        if(marker)bindDocument(marker.ownerDocument);
        if(current?.el?.isConnected&&marker&&current.el.ownerDocument===marker.ownerDocument){ensureInstallerLabel(current,invoke,labelRef.current);watchTarget(current.el);bindStructure(localMutationRoot(marker,current.el));}
        else{
          if(current){restore(current);savedRef.current=null;unwatchTarget();}
          const target=marker?findRenderedNativePrimary(marker):null;
          if(target){
            const click=(event:Event)=>{stopActivation(event);invoke();};const keydown=(event:KeyboardEvent)=>{if(event.key==='Enter'||event.key===' '){stopActivation(event);invoke();}};
            const saved:Saved={el:target,aria:target.getAttribute('aria-label'),title:target.getAttribute('title'),textNodes:[],off:()=>{},reactBindings:[]};
            const label=labelRef.current;saved.textNodes=relabel(target,label);setAttr(target,'aria-label',label);setAttr(target,'title',label);addClass(target,'gamedeck-native-install-action');setAttr(target,'data-gamedeck-native-install','1');const offClick=onCapture(target,'click',click,'steamCatalogNativeDom'),offKey=onCapture(target,'keydown',keydown,'steamCatalogNativeDom');saved.off=()=>{offClick();offKey();};
            savedRef.current=saved;patchReactActivation(saved,invoke);watchTarget(target);if(marker)bindStructure(localMutationRoot(marker,target));
          } else if(marker) bindStructure(localMutationRoot(marker));
        }
        dropOwnRecords();
      }
      timer=setTimeout(attach,NATIVE_DOM_PERIOD_MS);
    };
    kickRef.current=schedule;nativeInstallBridgeStatus.enabled++;
    attach();
    return()=>{alive=false;nativeInstallBridgeStatus.enabled=Math.max(0,nativeInstallBridgeStatus.enabled-1);kickRef.current=null;clearTimeout(timer);clearTimeout(pending);unwatchTarget();unbindDocument();restore(savedRef.current);savedRef.current=null;};
  },[appId,enabled,statusRef]);
}
