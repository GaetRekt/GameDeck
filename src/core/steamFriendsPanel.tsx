import { Focusable } from '@decky/ui';
import { FaUsers } from 'react-icons/fa';
import { useSteamFriends } from './useSteamFriends';
import { STEAM_FRIENDS_CSS } from './steamFriendsStyles';
import { tr } from './i18n';
import { FriendsSection } from './storeFriendsSection';

/** Same real Steam information in the Store and the linked native library sheet.
 * The friends « own » the game (Steam's list is of owners, not of players who could
 * join): a line says that playing together depends on the edition; and A does nothing on it, so the panel takes no focus
 * in the Store, and holds it on the library sheet only as a stop to read it (its tab has nothing else), A saying nothing. */
export function SteamFriendsPanel({appId,interactive,native=false,kit=false}:{appId:any;interactive?:boolean;native?:boolean;
  /** a game's sheet of the Catalogue: the kit's section (its title, a line of counts, the friends as the kit's people) */ kit?:boolean}) {
  interactive=interactive??native;
  const {aid,data}=useSteamFriends(appId);
  if(!aid)return null;
  if(kit)return <FriendsSection data={data}/>;
  const count=data?.activity.inGame,shown=data?.members||[];
  const heading=count!=null&&count>0 ? tr(`${count} ami${count>1?'s':''} en jeu maintenant`,`${count} friend${count>1?'s':''} in game now`) : tr('Amis qui possèdent ce jeu','Your friends who own this game');
  const Root=interactive?Focusable:'section';
  return <><style>{STEAM_FRIENDS_CSS}</style><Root data-gd-native-stop={native?'friends':undefined} data-gd-friends-panel tabIndex={interactive?0:undefined} role="group" aria-label={heading}
    {...(interactive?{noFocusRing:true,onActivate:()=>{},onOKActionDescription:''}:{})} onFocus={(e:any)=>{try{e.currentTarget?.scrollIntoView?.({block:'nearest'});}catch{}}}>
    <header><FaUsers/><div><h3>{heading}</h3><p>{!data?tr('Lecture des informations Steam…','Reading Steam information…'):!data.available?tr('Informations des amis indisponibles pour ce compte ou ce jeu.','Friends information unavailable for this account or this game.'):data.total==null?tr('Liste complète des amis indisponible.','Full friends list unavailable.'):data.total===0?tr('Aucun ami ne possède ce jeu, d’après Steam.','None of your friends owns this game, according to Steam.'):tr(`${data.total??'—'} ${data.total==null||data.total>1?'amis le possèdent':'ami le possède'}`,`${data.total??'—'} ${data.total==null||data.total>1?'friends own it':'friend owns it'}`)}</p></div></header>
    {data?.available&&(!!count||!!data.activity.recent||!!data.activity.ever)&&<div data-gd-friend-counts>
      {!!count&&<span><b>{count}</b> {tr('en jeu actuellement','in game right now')}</span>}
      {!!data.activity.recent&&<span><b>{data.activity.recent}</b> {tr('ont joué récemment','played recently')}</span>}
      {!!data.activity.ever&&<span><b>{data.activity.ever}</b> {tr('ont déjà joué','have played')}</span>}
    </div>}
    {!!shown.length&&<ul>{shown.map(friend=><li key={friend.key} data-gd-friend-state={friend.playing?'playing':friend.online?'online':'offline'}>
      {friend.avatar?<img src={friend.avatar} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={e=>{e.currentTarget.style.visibility='hidden';}}/>:<span data-gd-friend-placeholder aria-hidden="true"><FaUsers/></span>}
      <div><b>{friend.name}</b><small>{friend.playing?tr('Joue à ce jeu','Playing this game'):friend.online?tr('En ligne','Online'):tr('Hors ligne','Offline')}</small></div>
    </li>)}</ul>}
    {data?.total!=null&&data.total>shown.length&&shown.length>0&&<p>{tr(`Et ${data.total-shown.length} ${(data.total-shown.length)>1?'autres amis le possèdent':'autre ami le possède'}.`,`And ${data.total-shown.length} other ${(data.total-shown.length)>1?'friends own':'friend owns'} it.`)}</p>}
    {data?.total!==0&&<p data-gd-friends-edition>{tr('Jouer avec eux dépend de l’édition installée : une édition sans jeu en ligne Steam ne les rejoint pas.','Playing with them depends on the installed edition: one without Steam online play cannot join them.')}</p>}
    <footer>{tr('Informations Steam · un état privé ou indisponible reste inconnu.','Steam information · a private or unavailable state stays unknown.')}</footer>
  </Root></>;
}

