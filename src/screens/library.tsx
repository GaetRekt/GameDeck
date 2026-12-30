import {providerLabel,runnerLabel} from '../core/sourceLabel';
import {readableSourceName} from '../steamLikeSourceIdentity';
import type { ScreenCtx } from '../app';
import { prefetchCatalogMedia, scheduleCatalogMediaPrefetch } from '../core/progressiveMedia';
import {LocalLibraryReturnFocus} from '../core/settingsReturnFocus';
import { createLibraryReturn } from '../core/libraryReturn';
import { useState } from 'react';
import { lang, tr } from '../core/i18n'; import { rowGone } from '../core/filesGone';
import { cx, gdFont } from '../ui/gd';
import { FaGamepad, FaUsb } from 'react-icons/fa';
import { LOCAL_FILE_HINT, LOCAL_FILE_LABEL, openLocalFileInstall } from '../core/localFileInstall';
import { libraryArtworkCandidates, libraryArtworkFailedRecently, rememberLibraryArtworkFailure } from '../core/managedLibraryArtwork';

/** QAM row thumbnail: same finite candidates as the library tiles, neutral slot when all fail. */
function QamCover({game}:{game:any}) {
  const [failed,setFailed]=useState<string[]>([]);
  const image=libraryArtworkCandidates(game,true).find(x=>!failed.includes(x.url)&&!libraryArtworkFailedRecently(x.url));
  return <span data-gd-qam-cover={image?'image':'fallback'} aria-hidden="true" style={{width:42,height:58,flex:'0 0 auto',borderRadius:4,overflow:'hidden',display:'inline-flex',alignItems:'center',justifyContent:'center',background:cx.surface}}>
    {image?<img key={image.url} src={image.url} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" style={{width:'100%',height:'100%',objectFit:'cover'}}
      onError={()=>{rememberLibraryArtworkFailure(image.url);setFailed(previous=>previous.includes(image.url)?previous:[...previous,image.url]);}}/>:<FaGamepad/>}
  </span>;
}

const resolveLibraryReturn = createLibraryReturn();

export function renderLibrary(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, PanelSection, PanelSectionRow, fullscreen, goBack, header, library, setSelectedGame, setView } = ctx;
  // By name, as people look for a game — the order of the installs read as no order at all
  const games=[...library].sort((a:any,b:any)=>String(a?.display_title||a?.title||'').localeCompare(String(b?.display_title||b?.title||''),lang,{numeric:true,sensitivity:'base'}));
  const returnId=resolveLibraryReturn(String(ctx.lastBackView||''),games.map((x:any)=>String(x?.id||'')));
return (
      <LocalLibraryReturnFocus from={ctx.lastBackView}><ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Jeux installés','Installed games'))}{/* The advanced library is « Library » too */}
        <PanelSection>
          {!games.length && <PanelSectionRow>{tr('Bibliothèque vide.','Your library is empty.')}</PanelSectionRow>}
          {games.map((x: any) => {
            const mediaId=String(x?.catalog_id||'');
            return <PanelSectionRow key={x.id}>
              <ButtonItem layout="below" data-gd-local-game-id={x.id} data-gd-local-return={(!!returnId&&String(x.id)===returnId)||undefined}
                onFocus={()=>mediaId&&scheduleCatalogMediaPrefetch(mediaId,['hero','header','logo'],400)}
                description={[rowGone(x)&&tr('Fichiers introuvables','Files missing'),runnerLabel(x.runner),readableSourceName({origin_source:x.origin_source,provider:providerLabel(x.source||x.catalog_provider,ctx.providers)})].filter(Boolean).join(' · ')}
                onClick={() => {
                  if(mediaId)void prefetchCatalogMedia(mediaId,['hero','header','logo'],'detail');
                  setSelectedGame(x);
                  setView('game:' + x.id);
                }}
              >
                <span style={{display:'flex',alignItems:'center',gap:10,minWidth:0}}><QamCover game={x}/><span>{x.display_title||x.title}</span></span>
              </ButtonItem>
            </PanelSectionRow>;
          })}
        </PanelSection>
        <PanelSection>{/* A game the user already has as a file */}
          <PanelSectionRow>
            <ButtonItem layout="below" data-gd-local-file-install description={<span style={{ fontSize: gdFont.meta }}>{LOCAL_FILE_HINT}</span>}   /* The screen's meta size, 16 px full screen */ onClick={() => void openLocalFileInstall(ctx)}>
              <span style={{display:'flex',alignItems:'center',gap:10}}><FaUsb/><span>{LOCAL_FILE_LABEL}</span></span>
            </ButtonItem>
          </PanelSectionRow>
        </PanelSection>
      </ControllerScreen></LocalLibraryReturnFocus>
    );
}
