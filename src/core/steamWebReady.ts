import { traceUi } from './uiTrace';

let requestGeneration=0;
/** Only a requested web navigation may initialise Steam's lazy browser.
 * Its initial blank request must finish before Steam's route consumes the URL. */
export function navigateSteamWebReady(main:any,navigate:()=>void,active=()=>true,cancel=()=>{},requestedURL='') {
  const generation=++requestGeneration,started=Date.now();let browser:any,attempts=0;
  if(!active()){cancel();return;}
  try{browser=main?.GetStoreBrowser?.();}catch{}
  const supported=browser&&'History' in browser&&'URL' in browser&&typeof browser.BIsLoadingURL==='function';
  const check=()=>{
    if(generation!==requestGeneration||!active()){cancel();return;}
    let ready=!supported;
    try{ready=ready||!!browser.History&&!!browser.URL&&!browser.BIsLoadingURL();}catch{ready=true;}
    if(ready||++attempts>=50){
      traceUi('navigateur Steam',`${ready?'prêt':'délai borné'} · ${Date.now()-started} ms`);
      navigate();
      repairInitialSteamWeb(main,browser,requestedURL,generation);return;
    }
    setTimeout(check,30);
  };
  check();
}

/** Steam can consume the first route while its initial blank URL remains visible.
 * Repair only that idle blank load, once; preserve the route/history and newer input. */
function repairInitialSteamWeb(main:any,browser:any,url:string,generation:number) {
  if(!/^https:\/\/(store\.steampowered\.com|steamcommunity\.com)\//.test(url)||typeof browser?.LoadURL!=='function')return;
  let blankSamples=0;
  const check=()=>{
    if(generation!==requestGeneration||main?.m_history?.location?.pathname!=='/steamweb')return;
    try{
      const current=String(browser.URL||'');
      if(browser.BIsLoadingURL()||!(current==='about:blank'||/^data:text\/html(?:[,;]|$)/i.test(current)))return;
      if(++blankSamples<2){setTimeout(check,40);return;}
      traceUi('navigateur Steam','reprise unique de la page initiale vide');
      browser.LoadURL(url);
    }catch{traceUi('navigateur Steam · reprise impossible','navigateur fermé ou API indisponible');}
  };
  setTimeout(check,80);
}
