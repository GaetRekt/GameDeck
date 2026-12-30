import {useLayoutEffect,useRef} from 'react';
import {useFocusHandoff} from './focusHandoff';
import {steamWindowInFront} from './steamWindowFront';
import {onCapture} from './inputBus';

let sequence=0;
let intent:{id:string;owner:number;at:number;departed:boolean}|null=null;

/** Details -> Store -> B: restore the exact transfer once, after the feed mounts. */
export function useNativeDownloadsReturn(ref:{current:HTMLElement|null},exactOnly=false){
  const owner=useRef(0),generation=useRef(0);
  if(!owner.current)owner.current=++sequence;
  const returning=useRef(intent?.departed&&Date.now()-intent.at<120000?intent.id:'');
  const handoff=useFocusHandoff(sample=>{
    if(ref.current)ref.current.dataset.gdDownloadsReturnFocus=JSON.stringify(sample);
  });
  useLayoutEffect(()=>{
    const root=ref.current,doc=root?.ownerDocument;
    if(!root||!doc)return;
    const current=++generation.current;
    if(returning.current){
      if(!exactOnly)intent=null;
      handoff(()=>{
        if(generation.current!==current||!root.isConnected||!steamWindowInFront(doc))return null;
        const rows=Array.from(root.querySelectorAll<HTMLElement>('[data-gd-transfer-id]'));
        const row=rows.find(el=>el.dataset.gdTransferId===returning.current)||(!exactOnly?rows[0]:undefined);
        if(row&&intent?.id===returning.current)intent=null;
        return row?.matches('[data-gd-transfer-details]')?row:row?.querySelector<HTMLElement>('[data-gd-transfer-details]')||null;
      });
    }
    const cancel=()=>{generation.current++;};
    const off=onCapture(doc,['keydown','vgp_onbuttondown','pointerdown'],cancel,'nativeDownloadsReturn');
    return()=>{
      generation.current++;
      off();
      if(intent?.owner===owner.current)intent.departed=true;
    };
  },[ref]);
  const remember=(id:string)=>{
    if(/^[A-Za-z0-9:_-]{1,180}$/.test(id))intent={id,owner:owner.current,at:Date.now(),departed:false};
  };
  return {returnId:returning.current,remember};
}
