import { tr } from './i18n';
/** Display source claims without changing version comparison, identifiers or disk budgets. */
const text=(value:any,limit=512)=>typeof value==='string'&&value.length<=limit&&!/[\x00-\x1f\x7f]/.test(value)?value.trim():'';
const dates=[['published_at','source_publication',tr('Publication source','Source publication')],['upload_date','source_upload',tr('Ajout source','Added to the source')],['updated_at','source_update',tr('Mise à jour source','Source update')],['package_published_at','package_publication',tr('Publication du paquet','Package publication')],['source_added_at','catalog_first_seen',tr('Ajout au catalogue','Added to the catalog')],['release_date','game_release',tr('Sortie du jeu','Game release')]];
export function declaredVersionLabel(source:any,raw:any):string {
 const evidence=source?.version_display;
 return evidence&&text(evidence.raw)===text(raw)&&['source_label','parsed_source_label'].includes(evidence.provenance)?text(evidence.label,256):'';
}
export function declaredSourceDate(source:any):{value:string;label:string}|null {
 const evidence=source?.date_evidence;if(evidence?.contract_version!==1||!evidence.dates||typeof evidence.dates!=='object')return null;
 for(const [field,kind,label] of dates){const row=evidence.dates[field],value=text(row?.value,64);if(row?.kind===kind&&row.provenance==='catalogue.'+field&&value&&Number.isFinite(Date.parse(value)))return {value,label};}
 return {value:'',label:tr('Date source','Source date')};
}

/** The one date of a release card (dates of different natures side by side do not
 * compare): when the release was published; else, last, when the catalogue first saw it (`seen`). A game's own release
 * date says nothing of the release. `null`: no evidence block, the caller keeps its older reading. */
export function declaredCardDate(source:any):{value:string;seen:boolean}|null {
 const evidence=source?.date_evidence;if(evidence?.contract_version!==1||!evidence.dates||typeof evidence.dates!=='object')return null;
 for(const [field,kind] of dates){if(kind==='game_release')continue;const row=evidence.dates[field],value=text(row?.value,64);if(row?.kind===kind&&row.provenance==='catalogue.'+field&&value&&Number.isFinite(Date.parse(value)))return {value,seen:kind==='catalog_first_seen'};}
 return {value:'',seen:false};
}

export function declaredMethodSize(source:any):{bytes:number;approximate:boolean}|null {
 const e=source?.method_size_evidence;if(!e||e.verified!==false||e.usable_as_verified_disk_budget!==false||!['approximate','declared'].includes(e.precision))return null;
 const bytes=e.download_bytes;return typeof bytes==='number'&&Number.isSafeInteger(bytes)&&bytes>0&&bytes<16*1024**4?{bytes,approximate:e.precision==='approximate'}:null;
}

const bonusBlock=(s:any)=>s?.bonus_evidence&&typeof s.bonus_evidence==='object'?s.bonus_evidence:null;
const bonusAnnounced=(s:any)=>{const e=bonusBlock(s),n=Number(s?.bonus_count);return e?e.contract_version===1&&e.announced===true:s?.has_bonus===true||(typeof s?.bonus_count!=='boolean'&&Number.isSafeInteger(n)&&n>0&&n<=10000);};
export function declaredBonusBadge(source:any):string{return bonusAnnounced(source)?tr('Bonus annoncés','Bonuses announced'):'';}
export function declaredBonusLabel(source:any):string {
 const e=bonusBlock(source);
 if(e)return bonusAnnounced(source)?tr('Bonus annoncés · inventaire non vérifié','Bonuses announced · inventory not checked'):tr('Bonus non renseignés · inventaire non vérifié','Bonuses not given · inventory not checked');
 const count=Number(source?.bonus_count||0);return bonusAnnounced(source)?tr(`Bonus annoncés${Number.isSafeInteger(count)&&count>0?' : '+count:''}`,`Bonuses announced${Number.isSafeInteger(count)&&count>0?': '+count:''}`):'';
}
export function declaredBonusRows(source:any):Array<[string,string]>|null {
 const e=bonusBlock(source);if(!e)return null;
 const names=(Array.isArray(e.announcements)?e.announcements:[]).slice(0,12).map((x:any)=>text(x?.label,160)).filter(Boolean);
 const rows:Array<[string,string]>=[[tr('Détail bonus annoncés','Announced bonus details'),bonusAnnounced(source)?names.join(', ')||tr('Détails non fournis','Details not provided'):tr('Non renseignés','Not given')],[tr('Inventaire bonus','Bonus inventory'),tr('Non vérifié · présence et nombre inconnus','Not checked · presence and number unknown')]];
 if(e.source_declaration_conflict===true)rows.push([tr('Déclarations bonus','Bonus declarations'),tr('Contradictoires · titre/liste et indicateurs historiques','Contradictory · title/list and historical indicators')]);
 return rows;
}
/** What a release runs on here: its runtime when the source states it, else what its files are for (`payload_platforms`)
 * when they name only one of Linux and Windows. The catalogue's `platforms` mix in the game's own (RE4
 * Remake « Linux » with Windows files): an index's or a torrent's list never makes a release Linux — only the direct
 * download of a build (a developer's release: SuperTux's official Linux build) is taken at its word; a list that names
 * Windows alone still means Proton, as for any Windows game. '' when it is not known. */
/** Whether Steam sells the game of the installation open now for Linux (its store page's systems), told by the
 * installation question once Steam answered (setGameSoldForLinux); undefined while it is not known. */
let soldForLinux:boolean|undefined;
export function setGameSoldForLinux(value:boolean|undefined){soldForLinux=typeof value==='boolean'?value:undefined;}
/** `wine`: a release « for Linux » of a game Steam sells for Windows only — the Windows game, packaged with its own Wine
 * (LinuxRuleZ: the .exe, a « winetools » folder, winecfg and wineregedit scripts beside it, read on the console), never a
 * Linux port. */
export function releaseRunsOn(source:any,gameOnLinux:boolean|undefined=soldForLinux):'linux'|'windows'|'wine'|'' {
 const native=releaseRunsOnDeclared(source);
 return native==='linux'&&gameOnLinux===false?'wine':native;
}
function releaseRunsOnDeclared(source:any):'linux'|'windows'|'' {
 const kind=source?.execution_context?.runtime_kind;if(kind==='linux_native')return 'linux';if(kind==='windows_application')return 'windows';
 const said=(list:any)=>(Array.isArray(list)?list:[]).map((x:any)=>String(x||'').trim().toLowerCase());
 const linuxIn=(names:string[])=>names.some((x:string)=>/^(linux|steamos|steam deck)$/.test(x)),windowsIn=(names:string[])=>names.some((x:string)=>/^(windows|microsoft windows|pc \(microsoft windows\)|win(32|64)?)$/.test(x));
 const files=said(source?.payload_platforms);
 if(files.length){const linux=linuxIn(files),windows=windowsIn(files);return linux&&!windows?'linux':windows&&!linux?'windows':'';}
 const listed=said(source?.platforms),sort=String(source?.kind||'').toLowerCase(),way=String(source?.transport||'').toLowerCase();
 const direct=!/torrent|magnet|index|deferred/.test(sort+' '+way)&&(['http','https','direct','github','gitea','gitlab','manifest'].includes(sort)||['http','https','direct'].includes(way));
 return windowsIn(listed)&&!linuxIn(listed)?'windows':direct&&linuxIn(listed)&&!windowsIn(listed)?'linux':'';
}
export function releaseRunsOnLabel(source:any,gameOnLinux?:boolean):string {const on=arguments.length>1?releaseRunsOn(source,gameOnLinux):releaseRunsOn(source);
 return on==='linux'?'Linux':on==='windows'?'Windows · Proton':on==='wine'?tr('Windows · Wine fourni','Windows · Wine included'):'';}
