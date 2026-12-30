import { tr } from './i18n';
import { cx, cxFont, cxSpace, CxSheetSection } from '../ui/gd';

/** « Amis qui possèdent ce jeu » drawn as the kit draws a section of a sheet (CxSheetSection): ONE title, whatever their state;
 * a line of counts (« 3 amis le possèdent · 1 en jeu maintenant »); the friends as the kit's people — a round avatar, the name,
 * the state in the dim colour, the one playing first in the accent; the line on editions in the meta size. Nothing at all when
 * Steam says nothing, or no friend owns the game: never a section that only says it does not know. Every colour a token of
 * the kit: the same drawing with and without the theme. */
export function FriendsSection({data}:{data:any}){
  if(!data?.available||!data.total)return null;
  const shown=(data.members||[]).slice(0,8),count=data.activity?.inGame;
  const counts=[tr(`${data.total} ${data.total>1?'amis le possèdent':'ami le possède'}`,`${data.total} ${data.total>1?'friends own it':'friend owns it'}`),
    count?tr(`${count} en jeu maintenant`,`${count} in game now`):'',data.activity?.recent?tr(`${data.activity.recent} ${data.activity.recent>1?'ont joué récemment':'a joué récemment'}`,`${data.activity.recent} played recently`):''].filter(Boolean).join(' · ');
  const meta={margin:0,fontSize:cxFont('meta'),color:cx.dim,lineHeight:1.35};
  return <CxSheetSection name="friends" title={tr('Amis qui possèdent ce jeu','Friends who own this game')}>
    <div data-gd-friends-panel="kit" style={{display:'flex',flexDirection:'column',gap:cxSpace('m')}}>
      <p data-gd-friend-counts style={meta}>{counts}</p>
      {shown.length>0&&<ul style={{listStyle:'none',margin:0,padding:0,display:'grid',gridTemplateColumns:'repeat(auto-fill, minmax(220px, 1fr))',gap:cxSpace('m')}}>
        {[...shown].sort((a:any,b:any)=>Number(!!b.playing)-Number(!!a.playing)).map((f:any)=><li key={f.key} data-gd-friend-state={f.playing?'playing':f.online?'online':'offline'}
          style={{display:'flex',alignItems:'center',gap:cxSpace('m'),minWidth:0}}>
          {f.avatar?<img src={f.avatar} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={(e:any)=>{e.currentTarget.style.visibility='hidden';}}
            style={{width:48,height:48,borderRadius:'50%',flex:'0 0 auto',objectFit:'cover',background:cx.surface,boxShadow:f.playing?`0 0 0 2px ${cx.accent}`:'none'}}/>
            :<span aria-hidden="true" style={{width:48,height:48,borderRadius:'50%',flex:'0 0 auto',background:cx.surface}}/>}
          <div style={{minWidth:0}}><div style={{fontSize:cxFont('body'),color:cx.text,whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis'}}>{f.name}</div>
            <div style={{...meta,color:f.playing?cx.accent:cx.dim}}>{f.playing?tr('Joue à ce jeu','Playing this game'):f.online?tr('En ligne','Online'):tr('Hors ligne','Offline')}</div></div>
        </li>)}
      </ul>}
      {data.total>shown.length&&shown.length>0&&<p style={meta}>{tr(`Et ${data.total-shown.length} ${(data.total-shown.length)>1?'autres':'autre'}`,`And ${data.total-shown.length} more`)}</p>}
      <p data-gd-friends-edition style={meta}>{tr('Jouer avec eux dépend de l’édition installée : une édition sans jeu en ligne Steam ne les rejoint pas.','Playing with them depends on the installed edition: one without Steam online play cannot join them.')}</p>
    </div>
  </CxSheetSection>;
}
