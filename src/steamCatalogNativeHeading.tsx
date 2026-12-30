import {useEffect,useRef,useState} from 'react';
import {onCapture} from './core/inputBus';
import {appDetailsClasses,appDetailsHeaderClasses} from '@decky/ui';
import {GD_STEAM_CLASSES,steamClassOf} from './core/steamClassNames';
import {HEADING_CSS,headingVersion} from './steamCatalogNativeHeadingText';
export const COMPANION_PLACED='gd-companion-placed'; // sent by the companion host each time it is put (back) beside Play
/** Owned, non-interactive identity above Steam's unchanged Play row. Under a light theme (Catppuccin Latte): the version
 * line, white and bare, could not be read across the hero and a light Play row; alone above Play it carries its own dark backing.
 * « Borderlands 2 » written under the game's own logo. The companion host is first placed out of Steam's page
 * container, then put back inside it; looked up once at the first render, the container was missing for good. Now at each placement. */
export function NativeGameHeading({title,installed,version,account}:{title:string;installed:boolean;version?:string;account?:string}){
  const ref=useRef<HTMLHeadingElement|null>(null),[nativeTitle,setNativeTitle]=useState(false);
  useEffect(()=>{
    const node=ref.current,doc=node?.ownerDocument,win=doc?.defaultView,inner=node&&doc?steamClassOf(appDetailsClasses,'InnerContainer',GD_STEAM_CLASSES.innerContainer,doc):''; // DFL's table, else the new client's alias
    if(!node||!doc||!win||!inner)return;
    let root:Element|null=null,offRoot=()=>{},frame=0,alive=true,titles:Element[]=[];
    const names=[steamClassOf(appDetailsHeaderClasses,'SVGTitle',GD_STEAM_CLASSES.svgTitle,doc),steamClassOf(appDetailsHeaderClasses,'TitleLogo',GD_STEAM_CLASSES.titleLogo,doc)].filter(Boolean);
    const scan=()=>{
      frame=0;if(!alive)return;attach();const page=root;
      // The heading never runs past the window — its width is bounded by the room left of where it starts
      const room=Math.max(160,Math.round(win.innerWidth-node.getBoundingClientRect().left-24))+'px';
      if(node.style.getPropertyValue('--gd-native-title-room')!==room)node.style.setProperty('--gd-native-title-room',room);
      if(!page){titles=[];setNativeTitle(false);return;}
      titles=names.flatMap(name=>Array.from(page.querySelectorAll('.'+name)));
      const found=titles.some(el=>{
        const r=el.getBoundingClientRect();if(r.width<=8||r.height<=8)return false;
        for(let parent:Element|null=el;parent;parent=parent.parentElement){
          const style=win.getComputedStyle(parent);
          if(style.visibility==='hidden'||style.display==='none'||Number(style.opacity)===0)return false;
          if(parent===page)break;
        }
        return           (el instanceof win.HTMLImageElement?el.complete&&el.naturalWidth>0:!!el.textContent?.trim()&&!/^catalog-gd-[a-f0-9]{16}\.sh"?$/.test(el.textContent.trim()));
      });
      setNativeTitle(previous=>previous===found?previous:found);
    };
    const schedule=()=>{if(!frame)frame=win.requestAnimationFrame(scan);};
    // Audit: Steam changes a class somewhere on the page at each move of the focus. Only a class or a
    // style of the title, or of what holds it, can show or hide it; elements added or removed and an image's address always count.
    const about=(node:EventTarget|null)=>node instanceof win.Element&&(names.some(name=>node.classList.contains(name))||titles.some(el=>node.contains(el)));
    const observer=new win.MutationObserver(records=>{if(records.some(r=>r.type!=='attributes'||r.attributeName==='src'||about(r.target)))schedule();});
    function attach(){
      const page=node!.closest('.'+inner);if(page===root)return;observer.disconnect();offRoot();offRoot=()=>{};root=page;if(!page)return;
      observer.observe(page,{subtree:true,childList:true,attributes:true,attributeFilter:['src','class','style']});offRoot=onCapture(page,['load','transitionend'],(event:Event)=>{if(event.type==='load'||about(event.target))schedule();},'steamCatalogNativeHeading');
    }
    const offPlaced=onCapture(node.closest('[data-gamedeck-native-companion-host]'),COMPANION_PLACED,schedule,'steamCatalogNativeHeading');win.addEventListener('resize',schedule);scan();
    return()=>{alive=false;observer.disconnect();win.cancelAnimationFrame(frame);offRoot();offPlaced();win.removeEventListener('resize',schedule);};
  },[title]);
  const line=headingVersion(version,account);return <><style>{HEADING_CSS}</style><h1 ref={ref} className="gd-native-game-heading" data-gd-native-title-present={nativeTitle||undefined}><span hidden={nativeTitle} title={title}>{title}</span>{installed&&<small data-gd-native-heading-version aria-label={line.aria}><span className={line.rest?'gd-native-heading-brand':undefined}>{line.brand}</span>{line.rest}</small>}</h1></>;
}
