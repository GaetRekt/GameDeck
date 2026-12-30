import {useMemo,useState} from 'react';
import {useKept} from '../core/keptState';
import {loadLiveReplay} from '../core/liveStateReplay';

/** Persisted presentation is provisional until both live transfer streams respond. */
export function useTransferViewState(){
  const replay=useMemo(()=>loadLiveReplay(true),[]);
  const [downloads,setDownloads]=useKept<any[]>(replay.downloads);
  const [torrentJobs,setTorrentJobs]=useKept<any[]>(replay.torrentJobs);
  const [transfersReady,setTransfersReady]=useState(false);
  return {downloads,setDownloads,torrentJobs,setTorrentJobs,transfersReady,setTransfersReady};
}
