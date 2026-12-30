/** Preserve the declared edition; never infer bonus files or a release version. */
export function releaseEditionTitle(source:any,canonicalFallback=''):string {
  const text=(value:any)=>typeof value==='string'?value.replace(/\s+/g,' ').trim():'';
  const title=text(source?.title)||text(source?.release_title);
  const canonical=text(source?.canonical_title)||text(source?.identity_title)||text(canonicalFallback);
  // « Far Cry® 2 » and « Far Cry 2 » are one name: marks, case and punctuation aside, the edition is not said twice
  const same=(v:string)=>v.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  if(!title||canonical&&same(title)===same(canonical))return '';
  if(canonical&&title.slice(0,canonical.length).toLowerCase()===canonical.toLowerCase()){
    const rest=title.slice(canonical.length);
    if(/^\s*[:–—-]\s*/.test(rest))return rest.replace(/^\s*[:–—-]\s*/,'');
  }
  return title;
}
