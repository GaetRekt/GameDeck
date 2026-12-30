import { useMemo, useState } from 'react';
import { Focusable } from '@decky/ui';
import { BusyButton } from '../controllerBusyButton';
import { secondaryActionStyle } from '../steamCatalogStyles';
import { gameRepairMenuItems } from '../steamCatalogRepairMenu';
import type { CatalogGame } from '../steamCatalogState';

/** Uninstalled shortcuts keep image tools in Information, without stale install controls. */
export function SteamCapsuleControl({game}:{game:CatalogGame}) {
  const [busy,setBusy]=useState(''),[msg,setMsg]=useState('');
  const item=useMemo(()=>gameRepairMenuItems({g:game,setBusy,setMsg},[]).find(x=>x.id==='steam-capsule'),[game]);
  if(game.installed||!item)return null;
  return <Focusable flow-children="column" data-gd-capsule-control="1" style={{marginTop:12,marginBottom:12,minWidth:0}}>
    <BusyButton data-gd-capsule-restore="1" busy={!!busy} style={{...secondaryActionStyle,width:'100%',maxWidth:460,minWidth:0}} onClick={item.onSelected}>{item.label}</BusyButton>
    {msg&&<div role="status" style={{marginTop:8,lineHeight:1.35}}>{msg}</div>}
  </Focusable>;
}
