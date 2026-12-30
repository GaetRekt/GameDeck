import { useEffect, useState } from 'react';
import { DialogButton } from '@decky/ui';
import { tr, said } from './i18n';

type Opener = (provider: string, release: string, variant: string, source?: any) => Promise<any>;
// The QR modal registers itself here when the plugin loads: the install sheet stays free of the pairing code.
let opener: Opener | null = null;
export function registerPhoneLinkOpener(open: Opener) { opener = open; }

/** The phone route is offered beside any link that still has to be resolved (a human step may only show up at install
 * time); a method already known to need one stays blocked until its links came back, a dead one stays blocked. */
export function phoneStep(state: string, kind: unknown, chosen: boolean, links: number): { offered: boolean; blocked: boolean } {
  return { offered: chosen && (state === 'interactive' || String(kind || '').startsWith('resolver')), blocked: state === 'broken' || (state === 'interactive' && !(links > 0)) };
}

/** Direct links received from the phone for the chosen method; forgotten as soon as the method changes. */
export function usePhoneLinks(variantId: string): [number, (count: number) => void] {
  const [count, setCount] = useState(0);
  useEffect(() => setCount(0), [variantId]);
  return [count, setCount];
}

/** A hoster that wants a human action: GameDeck never automates it, the user does it on a phone and sends the links back.
 * One compact control in the method header: the preparation step must still fit its window without scrolling. */
export function PhoneDownloadStep({ provider, release, variant, source, count, onReceived }: { provider: string; release: string; variant: string; source?: any; count: number; onReceived: (count: number) => void }) {
  const [busy, setBusy] = useState(false);
  const open = async () => {
    if (busy) return;
    setBusy(true);
    try {
      // A refusal or an expired session is shown by the QR window itself and on the phone page.
      const result = opener ? await opener(provider, release, variant, source) : null;
      const received = Number(result?.fill?.count || 0);
      if (result?.ok && received > 0) onReceived(received);
    } finally { setBusy(false); }
  };
  const label = count > 0 ? tr(`${count} lien${count > 1 ? 's' : ''} direct${count > 1 ? 's' : ''} obtenu${count > 1 ? 's' : ''} par le téléphone, valable${count > 1 ? 's' : ''} un quart d’heure au plus. Refaire l’étape`,`${count} direct link${count > 1 ? 's' : ''} got from the phone, valid for a quarter of an hour at most. Do the step again`) : tr('Faire l’étape humaine (CAPTCHA ou page d’hébergeur) sur le téléphone avec un QR code','Do the human step (CAPTCHA or host page) on the phone with a QR code');
  return <div className="gd-install-retry gd-method-phone" title={label} data-gd-phone-step data-gd-phone-links={count || undefined}>
    <DialogButton className="gd-dialog-control" aria-label={label} onClick={() => void open()}>{busy ? tr('QR ouvert…','QR open…') : count > 0 ? said.ok(tr(`${count} lien${count > 1 ? 's' : ''}`,`${count} link${count > 1 ? 's' : ''}`)) : tr('QR téléphone','Phone QR')}</DialogButton>
  </div>;
}
