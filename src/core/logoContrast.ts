/** A logo drawn in black is lost on a dark game page. « Call of Duty: Modern Warfare 3 · Plutonium » showed no
 * title: Steam's own logo of that game is black text, and that shortcut's hero is dark. Such a logo
 * is not set (or is taken off), and Steam writes the game's name in white instead.
 * The hero decides. The base game « Modern Warfare 3 » has a white hero: there the black logo reads well, and
 * the white name Steam writes without a logo does not. A dark logo is left out only over a dark hero (or none). */
const KEY='gamedeck-dark-logo-v2',EARLIER_KEY='gamedeck-dark-logo-v1';
const MAX_SIDE=320;
type Picture={data:ArrayLike<number>;w:number;h:number};
const lum=(p:ArrayLike<number>,i:number)=>0.2126*p[i]+0.7152*p[i+1]+0.0722*p[i+2];

/** RGBA pixels → a logo too dark for a dark page. Measured on the Call of Duty logos of Steam's CDN: Modern Warfare 3
 * (mean 64, 70 % of solid pixels dark) and Advanced Warfare (34, 77 %) are dark; the six others are above 115. */
export function darkLogo(px:ArrayLike<number>):boolean{
  let weight=0,light=0,solid=0,dark=0;
  for(let i=0;i+3<px.length;i+=4){
    const a=px[i+3];if(!a)continue;
    const l=lum(px,i);weight+=a/255;light+=a/255*l;
    if(a>200){solid++;if(l<80)dark++;}
  }
  return weight>=1&&solid>=50&&light/weight<90&&dark/solid>=0.5;
}

/** The part of the hero a logo covers on Steam's page: its bottom-left. Modern Warfare 3: 247 (white); its Plutonium
 * shortcut: 42. */
export function darkHero(p:Picture|null):boolean{
  if(!p)return true;    // no hero: Steam's own dark background
  let sum=0,n=0;
  for(let y=Math.floor(p.h*0.6);y<p.h;y++)for(let x=0;x<Math.ceil(p.w*0.5);x++){sum+=lum(p.data,(y*p.w+x)*4);n++;}
  return !n||sum/n<110;
}

function picture(src:string):Promise<Picture|null>{
  return new Promise(resolve=>{
    try{
      const img=new Image();
      img.onload=()=>{try{
        const w0=img.naturalWidth||img.width,h0=img.naturalHeight||img.height;if(!w0||!h0)return resolve(null);
        const k=Math.min(1,MAX_SIDE/Math.max(w0,h0)),w=Math.max(1,Math.round(w0*k)),h=Math.max(1,Math.round(h0*k));
        const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d');if(!g)return resolve(null);
        g.drawImage(img,0,0,w,h);resolve({data:g.getImageData(0,0,w,h).data,w,h});
      }catch{resolve(null);}};
      img.onerror=()=>resolve(null);img.src=src;
    }catch{resolve(null);}
  });
}
const local=(appId:number,name:string)=>picture(`https://steamloopback.host/customimages/${appId}_${name}?v=${Date.now()}`);
async function hero(appId:number){return await local(appId,'hero.png')||await local(appId,'hero.jpg');}

function read(key:string):Record<string,string>{try{const j=JSON.parse(localStorage.getItem(key)||'{}');return j&&typeof j==='object'?j:{};}catch{return {};}}
function write(key:string,m:Record<string,string>){try{const keys=Object.keys(m);for(const k of keys.slice(0,Math.max(0,keys.length-4000)))delete m[k];localStorage.setItem(key,JSON.stringify(m));}catch{}}
function note(appId:number,sig:string){const m=read(KEY);m[String(appId)]=sig;write(KEY,m);}

async function takeOff(apps:any,appId:number){
  try{await Promise.resolve(apps.ClearCustomArtworkForApp?.(appId,2));}catch{}
  try{await Promise.resolve(apps.ReportLibraryAssetCacheMiss?.(appId,2));}catch{}
}

/** Before a logo is set: true when it is too dark for its page — it is then not set, and one set before is taken off. */
export async function refuseDarkLogo(apps:any,appId:number,ready:{base64?:string;image_type?:string},sig:string):Promise<boolean>{
  const logo=await picture(`data:image/${ready.image_type==='jpg'?'jpeg':ready.image_type||'png'};base64,${ready.base64||''}`);
  if(!logo||!darkLogo(logo.data)||!darkHero(await hero(appId)))return false;
  await takeOff(apps,appId);note(appId,sig||'dark');return true;
}

/** A logo Steam already has: looked at once per signature, taken off when too dark for its page. True when the logo
 * should be asked again: an earlier version took off, without looking at the hero, logos that read well (Modern Warfare 3). */
export async function settleKnownLogo(apps:any,appId:number,sig:string):Promise<boolean>{
  const key=sig||'unknown';if(read(KEY)[String(appId)]===key)return false;
  const logo=await local(appId,'logo.png');
  const before=read(EARLIER_KEY);
  if(!logo&&Object.prototype.hasOwnProperty.call(before,String(appId))){delete before[String(appId)];write(EARLIER_KEY,before);return true;}
  if(logo&&darkLogo(logo.data)&&darkHero(await hero(appId)))await takeOff(apps,appId);
  note(appId,key);return false;
}
