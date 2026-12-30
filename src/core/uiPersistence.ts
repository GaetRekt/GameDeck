const LIBRARY_KEY='gamedeck-library-ui-v1';
const MAX_AGE=24*60*60*1000;

export type LibraryUiState={
  query:string;filter:string;sort:string;descending:boolean;provider:string;runner:string;
  category:string;page:number;grid:boolean;savedAt:number;
};

const DEFAULT:LibraryUiState={query:'',filter:'all',sort:'title',descending:false,provider:'all',runner:'all',category:'',page:0,grid:false,savedAt:0};
// The search is kept for the session only — the panel is unmounted and mounted again by menus and confirmations.
// Stored with the filters it outlived every limit: each visit renewed the date of the stored state, and a word typed
// one day filtered the library ever after (« Small Saga », one game listed out of
// 15 940). A search stored by an earlier version is no longer read, and the page it was on neither.
let sessionQuery:string|null=null;

export function loadLibraryUiState():LibraryUiState{
  try{
    const raw=localStorage.getItem(LIBRARY_KEY);const doc=raw?JSON.parse(raw):null;
    if(!doc||Date.now()-Number(doc.savedAt||0)>MAX_AGE)return {...DEFAULT,query:sessionQuery??''};
    const rawPage=sessionQuery===null&&String(doc.query||'')?0:Number(doc.page||0);
    return {
      query:sessionQuery??'',filter:String(doc.filter||'all').slice(0,40),sort:String(doc.sort||'title').slice(0,40),
      descending:!!doc.descending,provider:String(doc.provider||'all').slice(0,120),runner:String(doc.runner||'all').slice(0,40),
      category:String(doc.category||'').slice(0,120),page:Number.isFinite(rawPage)?Math.max(0,Math.min(100000,Math.floor(rawPage))):0,grid:!!doc.grid,savedAt:Number(doc.savedAt||0),
    };
  }catch{return {...DEFAULT,query:sessionQuery??''};}
}

export function saveLibraryUiState(value:Partial<LibraryUiState>){
  try{
    if('query' in value)sessionQuery=String(value.query||'').slice(0,180);
    const merged={...loadLibraryUiState(),...value};
    // Explicit whitelist: UI continuity must never become an accidental secret store.
    const doc={query:'',filter:String(merged.filter||'all').slice(0,40),sort:String(merged.sort||'title').slice(0,40),descending:!!merged.descending,provider:String(merged.provider||'all').slice(0,120),runner:String(merged.runner||'all').slice(0,40),category:String(merged.category||'').slice(0,120),page:Math.max(0,Math.min(100000,Math.floor(Number(merged.page)||0))),grid:!!merged.grid,savedAt:Date.now()};
    localStorage.setItem(LIBRARY_KEY,JSON.stringify(doc));
  }catch{}
}
