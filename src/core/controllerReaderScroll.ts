import { take } from './inputBus';
/** Consume only a D-pad press that actually scrolls this owned reader. */
export function controllerReaderScroll(event:any):boolean {
  const body=event.currentTarget as HTMLElement|null,button=Number(event.detail?.button);
  if(!body||!event.target||!body.contains(event.target)||![9,10].includes(button))return false;
  const before=body.scrollTop;
  body.scrollBy({top:(button===10?1:-1)*Math.max(80,body.clientHeight*.7),behavior:'auto'});
  if(body.scrollTop===before)return false;
  take(event,'controllerReaderScroll');
  return true;
}
