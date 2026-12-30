import { useCallback, useEffect, useRef } from 'react';

/** Settle a Decky modal only after its React tree has actually unmounted.
 *
 * Requesting closeModal() is not proof that Gamescope/Decky has already released
 * the gamepad focus tree. Resuming the underlying game page from a timeout can
 * therefore race the overlay teardown. Keep the result pending and deliver it
 * from the component cleanup, which is the first point where this modal is known
 * to be gone. React StrictMode/replay cleanup is harmless because `closing` is
 * false until a real close was requested.
 */
export function useModalSettlement(onDone: ((value:any)=>void)|undefined, closeModal: (()=>void)|undefined) {
  const settled=useRef(false), closing=useRef(false), pending=useRef<any>(null);
  const doneRef=useRef(onDone), closeRef=useRef(closeModal);
  doneRef.current=onDone; closeRef.current=closeModal;

  useEffect(()=>()=>{
    if(!closing.current)return;
    closing.current=false;
    try{doneRef.current?.(pending.current);}catch{/* caller may already be gone */}
  },[]);

  return useCallback((value:any)=>{
    if(settled.current)return;
    settled.current=true;
    pending.current=value;
    closing.current=true;
    const close=closeRef.current;
    if(!close){
      closing.current=false;
      try{doneRef.current?.(value);}catch{/* caller may already be gone */}
      return;
    }
    try{close();}
    catch{
      closing.current=false;
      try{doneRef.current?.(value);}catch{/* caller may already be gone */}
    }
  },[]);
}
