/** In-memory source form. A native modal may unmount QAM while its result is pending.
 * The same session then belongs to the remounted form; never persist URLs or credentials. */
export type SourceFormState = {
  srcId: string; srcName: string; srcLocation: string; srcAux: string; srcType: string;
  sourceBusy: string; sourceActionResult: any; message: string; nextView: string;
};
export function createSourceFormSession() {
  let generation=0;
  let state: SourceFormState = {srcId:'',srcName:'',srcLocation:'',srcAux:'',srcType:'auto',sourceBusy:'',sourceActionResult:null,message:'',nextView:''};
  const listeners = new Set<() => void>();
  const set = <K extends keyof SourceFormState>(key: K, value: SourceFormState[K]) => {
    state = {...state, [key]:value}; for (const listener of listeners) listener();
  };
  return {get:()=>state, set, token:()=>generation, current:(token:number)=>token===generation,
    reset:()=>{generation++;set('message','');set('nextView','');set('sourceBusy','');set('sourceActionResult',null);},
    subscribe:(listener:()=>void)=>{listeners.add(listener);return ()=>{listeners.delete(listener);};}};
}
export type SourceFormSession = ReturnType<typeof createSourceFormSession>;
