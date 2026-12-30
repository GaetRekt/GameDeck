import { steamDownloadLabels } from './steamDownloadLabels';

export function normText(v:string){
  return String(v||'')
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g,'')
    .toLowerCase()
    .replace(/\s+/g,' ')
    .trim();
}

const DOWNLOAD_SECTION_GROUPS:string[][]=[
  ['a suivre','up next','als nachstes','proximo','siguiente','successivi'],
  ['programme','programmé','scheduled','programmed','geplant','programado','programmato'],
  ['termine','terminé','completed','abgeschlossen','concluido','completado','completato'],
];

// When Steam itself has an active transfer, the fullscreen Downloads page changes
// shape: Programmé/Terminé may disappear and only "À suivre" stays visible.
// Detect that native header through several independent telemetry labels.
const ACTIVE_DOWNLOAD_MARKER_GROUPS:string[][]=[
  ['reseau','network','netzwerk','red','rede','rete'],
  ['vitesse max','max speed','peak speed','maximale geschwindigkeit','velocidad maxima','velocidade maxima'],
  ['stockage','storage','speicher','almacenamiento','armazenamento','archiviazione'],
  ['temps restant estime','estimated time remaining','time remaining','verbleibende zeit','tiempo restante','tempo restante'],
  ['telechargement termine','download complete','download completed','mise a jour des fichiers','updating files','finalisation','finalizing'],
  ['mettre le telechargement en pause','pause download','resume download','reprendre le telechargement'],
];

function visible(doc:Document,el:HTMLElement){
  const r=el.getBoundingClientRect();
  if(r.width<30||r.height<12)return false;
  const win=doc.defaultView;
  const cs=win?.getComputedStyle?.(el);
  return !cs||(cs.display!=='none'&&cs.visibility!=='hidden'&&Number(cs.opacity||1)>0);
}

// Word-boundary match: short localized markers ('red', 'rede', 'rete') must not
// hit 'featured', 'required', 'redeem', 'interest'...
const WORD_CHAR=/[a-z0-9]/;
function hasWord(text:string,word:string){
  if(!word)return false;
  let i=text.indexOf(word);
  while(i>=0){
    const before=i===0||!WORD_CHAR.test(text[i-1]);
    const end=i+word.length;
    const after=end>=text.length||!WORD_CHAR.test(text[end]);
    if(before&&after)return true;
    i=text.indexOf(word,i+1);
  }
  return false;
}

// Steam's own names for the sections, in its language, before the word lists (steamDownloadLabels.ts)
const WORD_SECTION_KEYS=DOWNLOAD_SECTION_GROUPS.map(g=>g.map(normText));
let SECTION_KEYS=WORD_SECTION_KEYS;
const MARKER_KEYS=ACTIVE_DOWNLOAD_MARKER_GROUPS.map(g=>g.map(normText));
// Whitespace-free keys: textContent has no separators between child elements,
// so the cheap prefilter compares compacted strings (superset of innerText hits).
let PREFILTER_KEYS:string[]=[];
function sectionKeys(){
  let steam:string[][]=[];try{steam=steamDownloadLabels();}catch{}
  const next=WORD_SECTION_KEYS.map((g,i)=>Array.from(new Set([...(steam[i]||[]).map(normText).filter(Boolean),...g])));
  if(!PREFILTER_KEYS.length||next.some((g,i)=>g.join('|')!==SECTION_KEYS[i].join('|'))){SECTION_KEYS=next;PREFILTER_KEYS=Array.from(new Set([...SECTION_KEYS.flat(),...MARKER_KEYS.flat()].map(k=>k.replace(/ /g,''))));}
}

/** Which of Steam's sections a heading names (0 up next, 1 scheduled, 2 completed), -1 for none. */
export function sectionGroupOf(label:string):number{
  sectionKeys();
  const text=normText(label);
  return SECTION_KEYS.findIndex(g=>g.some(x=>text===x||text.startsWith(x+' ')||text.startsWith(x+'(')||text.startsWith(x+'\u00a0')));
}

type DomScan={found:(HTMLElement|null)[];markers:boolean[]};

// One pass over the Steam DOM instead of 3 + 6 full scans. Layout-forcing calls
// (getBoundingClientRect, getComputedStyle, innerText) only run on the few nodes
// whose textContent already contains a keyword.
function scanDownloadsDom(doc:Document):DomScan{
  sectionKeys();
  const found:(HTMLElement|null)[]=SECTION_KEYS.map(()=>null);
  const best=SECTION_KEYS.map(()=>Number.POSITIVE_INFINITY);
  const markers=MARKER_KEYS.map(()=>false);
  const vw=Math.max(1,doc.defaultView?.innerWidth||1920);
  const nodes=doc.querySelectorAll<HTMLElement>('div,span,p,button,h1,h2,h3');
  for(let n=0;n<nodes.length;n++){
    const el=nodes[n];
    if(el.childElementCount>6)continue;
    const tc=el.textContent;
    if(!tc||tc.length>600)continue;
    const compact=normText(tc).replace(/ /g,'');
    if(!PREFILTER_KEYS.some(k=>compact.includes(k)))continue;
    if(!visible(doc,el))continue;
    const raw=(el.innerText||el.textContent||'').trim();
    if(!raw)continue;
    const text=normText(raw);
    const tag=el.tagName;
    if(tag!=='P'&&tag!=='BUTTON'&&el.childElementCount<=5&&raw.length<=150){
      for(let g=0;g<SECTION_KEYS.length;g++){
        if(!SECTION_KEYS[g].some(x=>text===x||text.startsWith(x+' ')||text.startsWith(x+' (')))continue;
        const score=raw.length+(el.getBoundingClientRect().left/vw)*50;
        if(score<best[g]){best[g]=score;found[g]=el;}
      }
    }
    if(tag!=='H1'&&tag!=='H2'&&tag!=='H3'&&raw.length<=180){
      for(let g=0;g<MARKER_KEYS.length;g++){
        if(!markers[g]&&MARKER_KEYS[g].some(x=>text===x||hasWord(text,x)))markers[g]=true;
      }
    }
  }
  return {found,markers};
}

function detectNativeActiveDownload(scan:DomScan){
  const matched=scan.markers.filter(Boolean).length;
  return {active:matched>=2,matched};
}

export function detectDownloadsPageWithRoute(doc:Document,routeHint=''){
  const scan=scanDownloadsDom(doc);
  const found=scan.found;
  const count=found.filter(Boolean).length;
  const docHref=normText(doc.defaultView?.location?.href||'');
  const route=normText(routeHint);
  const href=route||docHref;
  const urlHint=href.includes('/downloads')||href.includes('downloads');
  const nativeActive=detectNativeActiveDownload(scan);

  // Normal queue page: 2+ native queue sections.
  // Steam native active-download page: often only "À suivre" remains, so
  // combine that section with 2+ native telemetry markers.
  const activeQueueLayout=count>=2;
  const activeNativeLayout=!!found[0] && nativeActive.active;
  const activeUrlLayout=urlHint && (count>=1 || nativeActive.active);

  return {
    active:activeQueueLayout||activeNativeLayout||activeUrlLayout,
    found,
    count,
    href,
    nativeActive:nativeActive.active,
    nativeMarkers:nativeActive.matched,
  };
}

export function detectDownloadsPage(doc:Document){return detectDownloadsPageWithRoute(doc,'');}
