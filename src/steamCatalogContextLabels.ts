import { steamLanguageLocale } from './core/steamLanguage';
export function gamePlatformLabels(values:unknown):string[]{
  if(!Array.isArray(values))return [];
  const raw=values.filter((v):v is string=>typeof v==='string').map(v=>v.trim()).filter(Boolean);
  const windows=raw.some(v=>/^(windows|microsoft windows|pc \(microsoft windows\))$/i.test(v));
  const out:string[]=[];
  for(const value of raw){if(windows&&/^pc$/i.test(value))continue;
    const label=/^(windows|microsoft windows|pc \(microsoft windows\))$/i.test(value)?'PC (Windows)':/^linux$/i.test(value)?'Linux':/^(macos|mac os|mac os x|os x)$/i.test(value)?'macOS':value;
    if(!out.some(old=>old.toLowerCase()===label.toLowerCase()))out.push(label);
  }return out;
}
export function gameDateLabel(raw:any,language='french'):string{
  const text=String(raw||'').trim();if(!/^\d{4}-\d{2}-\d{2}/.test(text))return text;
  const date=new Date(text);return Number.isFinite(date.getTime())?date.toLocaleDateString(steamLanguageLocale(language),{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'}):text;
}
