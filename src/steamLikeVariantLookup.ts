import { call } from './steamLikeShared';
import { gameRunning } from './core/gameActivity';
import { tr } from './core/i18n';

const WARM_WAIT_MS=180_000;

/**
 * Interactive method lookup.  The first lookup of a GameSourceHub *index* release
 * needs the full catalogue; the backend answers ``warming`` at once and builds it in the
 * background, so the dialog polls instead of waiting on one RPC that the 30 s frontend
 * timeout used to cut (methods only showed after leaving and re-selecting the release).
 * A source that answered nothing in the backend's 45 s (code ``timeout``) is asked once more on its own,
 * under the same "first opening" notice, instead of showing an error the player had to retry by hand (ROMDeck nº 6).
 * GameSourceHub's ``index_preparing`` (index being built, 0.1.427) is waited for as well, after its own
 * ``retry_after`` (at most 30 s between asks); ``index_unavailable`` is shown at once, never asked again in a loop.
 */
export function lookupVariants(src:any, force:boolean, onWarming:(on:boolean)=>void){
  let cancelled=false,timer:any=null,timeouts=0;const t0=Date.now();
  const promise=new Promise<any>((resolve,reject)=>{
    const attempt=(again:boolean)=>{
      call('get_variants_detailed',String(src.provider),String(src.id),src,again).then((r:any)=>{
        if(cancelled)return;
        const slow=!!r&&r.code==='timeout'&&r.retryable!==false&&timeouts<1;
        const building=!!r&&r.code==='index_preparing';
        if(slow||(r&&(r.code==='warming'||building)&&Date.now()-t0<WARM_WAIT_MS)){
          if(slow)timeouts++;
          onWarming(true);
          timer=setTimeout(()=>{timer=null;if(cancelled)return;if(gameRunning())resolve({ok:false,items:[],error:tr('Chargement suspendu pendant le jeu · réessayer après la partie.','Loading paused while playing · try again after the game.')});else attempt(false);},Math.max(500,Math.min(Number(r.retry_after_ms||1500),building?30000:5000)));
          return;
        }
        onWarming(false);
        // Backend older than the frontend (update in progress): no detailed RPC yet.
        if(r&&r.rpc_error&&!again){call('get_variants',String(src.provider),String(src.id),src).then(resolve,reject);return;}
        resolve(r&&r.code==='warming'?{...r,error:tr('Le catalogue en ligne met trop de temps à répondre · réessayer.','The online catalog takes too long to answer · try again.')}:r);
      }).catch(reject);
    };
    attempt(force);
  });
  return {promise,cancel:()=>{cancelled=true;if(timer)clearTimeout(timer);}};
}
