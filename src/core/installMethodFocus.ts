import {useState} from 'react';
import {useScopedBackFocus} from './scopedBackFocus';

/** A native selector can disappear when the chosen transport has a single method. */
export function useInstallMethodFocus(root:{current:HTMLElement|null}) {
  const [request,setRequest]=useState({serial:0,enabled:false});
  useScopedBackFocus(root,String(request.serial),'.gd-method-transport[aria-pressed="true"]',request.enabled);
  return (collapsed:boolean)=>setRequest(previous=>({serial:previous.serial+1,enabled:collapsed}));
}
