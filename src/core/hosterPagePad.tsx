import { useEffect, useRef, useState } from 'react';
import { Focusable } from '@decky/ui';
import { GdButton } from '../ui/gd';   // the console's one button

/** The hoster page operated on the console itself: its picture, a cursor moved with the pad, A to press.
 * The same backend session as the
 * phone page: GameDeck shows what the page shows and repeats what the person does, nothing more. */
import { PAD_STEPS, movePad, tapPoint, type PadPoint, type PadSize } from './hosterPagePadMath';
import { take } from './inputBus';
import { tr } from './i18n';
import { Pad } from './padGlyph';
import { gx } from './gdLook';

export function HosterPagePad({ step, onDone, shownHeight = 440 }: { step: (values: any) => Promise<any>; onDone: (reply: any) => void; shownHeight?: number }) {
  const [view, setView] = useState<any>({ note: tr('Ouverture de la page sur la console…','Opening the page on the console…') });
  const [cursor, setCursor] = useState<PadPoint>({ x: 240, y: 240 });
  const [pace, setPace] = useState(0);
  const busy = useRef(false), alive = useRef(true);
  const image = view.image && Number(view.image.width) > 0 && Number(view.image.height) > 0 ? view.image : null;
  const size: PadSize = image ? { width: Number(image.width), height: Number(image.height) } : { width: 480, height: 800 };
  const scale = shownHeight / size.height;
  const send = async (values: any) => {
    if (busy.current) return;
    busy.current = true;
    setView((x: any) => ({ ...x, working: true }));
    try {
      const r = await step(values);
      if (!alive.current) return;
      if (r?.reply?.fill) { onDone(r.reply); return; }
      setView({ image: r?.form?.image || null, byHand: r?.form?.by_hand === true, other: r?.form?.other === true, scroll: r?.form?.scroll === true, plain: r?.form?.plain === true, password: r?.form?.password === true, note: String(r?.reply?.message || r?.error || r?.form?.intro || '').slice(0, 300) });
    } finally { busy.current = false; }
  };
  useEffect(() => { void send({ action: 'begin' }); return () => { alive.current = false; }; }, []);
  const press = (point: PadPoint) => void send({ 'tap.x': Math.round(point.x), 'tap.y': Math.round(point.y), mode: 'click' });
  const onButton = (event: any) => {
    const button = Number(event.detail?.button);
    if ([9, 10, 11, 12].includes(button)) {
      const next = movePad(cursor, button, size, PAD_STEPS[pace]);
      if (next.x === cursor.x && next.y === cursor.y) return false;  // At the edge the pad leaves the picture: the buttons below stay reachable.
      setCursor(next);
    }
    else if (button === 3) void send({ action: 'refresh' });        // X: a fresh picture
    else if (button === 4) setPace((p) => (p + 1) % PAD_STEPS.length); // Y: cursor pace
    else if (button === 6 && view.other) void send({ action: 'other' }); // the R1 button: the same file at the next hoster
    else if ((button === 7 || button === 8) && view.scroll) void send({ action: button === 8 ? 'down' : 'up' }); // the L2 and R2 buttons: the page is often taller than the picture
    else return false;
    take(event, 'hosterPagePad', null, false);
    return true;
  };
  return <div data-gd-hoster-pad style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
    <Focusable autoFocus tabIndex={0} role="application" aria-label={tr("Page de l’hébergeur : croix directionnelle pour viser, A pour appuyer","Host page: D-pad to aim, A to press")} onActivate={() => press(cursor)} onButtonDown={onButton}
      style={{ position: 'relative', width: Math.round(size.width * scale), height: shownHeight, background: `color-mix(in srgb,${gx.text} 4%,${gx.ink})`, borderRadius: 6, overflow: 'hidden' }}>
      {image && <img alt={tr("Page de l’hébergeur","Host page")} src={`data:${image.media || 'image/png'};base64,${image.data}`} style={{ width: '100%', height: '100%', display: 'block' }}
        onClick={(event: any) => { const box = event.currentTarget.getBoundingClientRect(); const point = tapPoint(event.clientX - box.left, event.clientY - box.top, { width: box.width, height: box.height }, size); if (point) { setCursor(point); press(point); } }} />}
      {image && <div data-gd-hoster-cursor aria-hidden="true" style={{ position: 'absolute', left: cursor.x * scale - 11, top: cursor.y * scale - 11, width: 22, height: 22, borderRadius: '50%', border: `3px solid ${gx.error}`, boxShadow: `0 0 0 2px ${gx.text}`, pointerEvents: 'none' }} />}
    </Focusable>
    <div data-gd-hoster-note style={{ fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))', opacity: 0.85, textAlign: 'center', maxWidth: 520 }}>{view.working ? tr('Un instant…','One moment…') : view.byHand ? tr('Cette page ne peut pas être montrée ici : passer par le téléphone.','This page cannot be shown here: use the phone.') : view.note}</div>
    <div style={{ fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))', opacity: 0.7, textAlign: 'center' }}>{tr('Croix : viser','D-pad: aim')} · <Pad b="a"/>{tr('appuyer','press')} · <Pad b="x"/>{tr('actualiser l’image','refresh the picture')} · <Pad b="y"/>{tr('pas du curseur','cursor step')} ({PAD_STEPS[pace]} px){view.scroll ? tr(' · L2 / R2 : monter / descendre',' · L2 / R2: up / down') : ''}{view.other ? tr(' · R1 : autre hébergeur',' · R1: other host') : ''}</div>
    <div data-gd-hoster-actions style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center', maxWidth: 460 }}>
      <GdButton onClick={() => void send({ action: 'refresh' })} style={{ width: 210, minWidth: 0 }}>{tr('Actualiser l’image','Refresh the picture')}</GdButton>
      {view.other && <GdButton data-gd-hoster-other onClick={() => void send({ action: 'other' })} style={{ width: 210, minWidth: 0 }}>{tr('Autre hébergeur','Other host')}</GdButton>}
      {view.scroll && <GdButton data-gd-hoster-up onClick={() => void send({ action: 'up' })} style={{ width: 210, minWidth: 0 }}>{tr('Monter','Up')}</GdButton>}
      {view.scroll && <GdButton data-gd-hoster-down onClick={() => void send({ action: 'down' })} style={{ width: 210, minWidth: 0 }}>{tr('Descendre','Down')}</GdButton>}
      {view.password && <GdButton data-gd-hoster-password onClick={() => void send({ action: 'password' })} style={{ width: 210, minWidth: 0 }}>{tr('Écrire le mot de passe','Type the password')}</GdButton>}
      {view.plain && <GdButton data-gd-hoster-plain onClick={() => void send({ action: 'plain' })} style={{ width: 210, minWidth: 0 }}>{tr('Sans filtre anti-pub','Without the ad filter')}</GdButton>}
    </div>
  </div>;
}
