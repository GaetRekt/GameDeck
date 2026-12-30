/** Compatibility for Decky's append-only tab reconciliation, observed on a console.
 * Only Decky-owned entries are reconciled; native tabs and other plugins' unique
 * objects retain their identity. Newer/unknown implementations are left alone. */
type Tab = {id?: number; key?: number; decky?: boolean; [key:string]: any};
type Hook = {tabs?: Tab[]; render?: (...args:any[])=>any};
const MARK=Symbol.for('GameDeck.deckyTabsCompatibility');
type State={leases:number;release:()=>void};
export function protectDeckyTabs(hook:Hook):()=>void {
  // DeckyHub wraps Decky's render too. Once it sat above ours, a plugin reloaded hot found
  // neither our state on the render it saw nor Decky's source: no protection, and each hot update left a stale tab. The
  // state is kept on the hook as well, so the wrapper still in the chain takes a lease again.
  const render=hook.render as any,installed=(render?.[MARK]||(hook as any)[MARK]) as State|undefined;
  if(installed){installed.leases++;return once(()=>{installed.leases--;installed.release();});}
  if(typeof render!=='function'||!Array.isArray(hook.tabs))return()=>{};
  const source=Function.prototype.toString.call(render);
  if(!source.includes('deckyTabAmount')||!source.includes('existingTabs.push(tab)'))return()=>{};
  const arrays=new Map<Tab[],Map<number,Tab>>();
  const initial=new Map((hook.tabs||[]).map(tab=>[tab.id!,tab]));
  const known=new Set(initial.keys());
  const reconcile=(tabs:Tab[],previous?:Map<number,Tab>)=>{
    const registry=new Map((hook.tabs||[]).map(tab=>[tab.id!,tab])),seen=new Set<number>();
    for(const id of registry.keys())known.add(id);
    for(let i=0;i<tabs.length;){
      const tab=tabs[i],key=tab?.key;
      if(tab?.decky===true && key!==undefined && known.has(key) && (!registry.has(key) || seen.has(key)
          || (previous?.has(key) && previous.get(key)!==registry.get(key)))){tabs.splice(i,1);continue;}
      if(tab?.decky===true && key!==undefined)seen.add(key);
      i++;
    }
    return registry;
  };
  const state:State={leases:1,release:()=>{
    if(state.leases>0)return;
    for(const tabs of arrays.keys())reconcile(tabs);
    arrays.clear();
    // Another plugin may have wrapped us: never overwrite its newer patch.
    if(hook.render===wrapped){hook.render=render;delete (hook as any)[MARK];}
  }};
  function wrapped(this:Hook,...args:any[]){
    const tabs=args[0];
    if(state.leases===0||!Array.isArray(tabs)||!Array.isArray(hook.tabs))return render.apply(this,args);
    const registry=reconcile(tabs,arrays.get(tabs)||initial);
    const result=render.apply(this,args);
    reconcile(tabs);
    if(state.leases>0){
      if(!arrays.has(tabs)&&arrays.size>=4)arrays.delete(arrays.keys().next().value!);
      arrays.set(tabs,registry);
    }
    return result;
  }
  (wrapped as any)[MARK]=state;(hook as any)[MARK]=state;hook.render=wrapped;
  return once(()=>{state.leases--;state.release();});
}
function once(fn:()=>void){let active=true;return()=>{if(active){active=false;fn();}};}
