import { useEffect, useRef, useState } from 'react';
import { socketCallable as callable } from './core/socketText';
import { Focusable, ModalRoot } from '@decky/ui';
import { GdButton } from './ui/gd';
import qrcode from 'qrcode-generator';
import { sanitizeFrontendError } from './core/frontendError';
import { collectFrontendTelemetry } from './core/frontendTelemetry';
import { showModalWithFocusReturn } from './core/focusReturn';
import { registerPhoneLinkOpener } from './core/phoneDownload';
import { HosterPagePad } from './core/hosterPagePad';
import { tr } from './core/i18n';
import { gx } from './core/gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';

export function qrSvg(text: string): string {
  const qr = qrcode(0, 'M');
  qr.addData(text);
  qr.make();
  return qr.createSvgTag({ cellSize: 6, margin: 3, scalable: true } as any);
}

const pairingRpc = (n: string) => callable<any, any>(n);
async function pairingCall(name: string, args: any[] = [], timeoutMs = 10000): Promise<any> {
  let timer: any = null;
  let timedOut = false;
  try {
    const call = Promise.resolve(pairingRpc(name)(...args)).then((result: any) => {
      // Racing a timeout does not cancel the backend. Close only the session
      // created by this abandoned request, never a newer pairing/share session.
      if (timedOut && (name === 'pairing_start' || name === 'diagnostic_share_start' || name === 'phone_download_start')
          && result?.ok === true && typeof result.id === 'string' && result.id) {
        void pairingCall('pairing_stop', [result.id], 5000);
      }
      return result;
    });
    const timeout = new Promise((_, reject) => { timer = setTimeout(() => {
      timedOut = true;
      reject(new Error(tr('Le Catalogue n’a pas répondu : délai dépassé', 'The Catalog did not answer: timed out')));
    }, timeoutMs); });
    return await Promise.race([call, timeout]);
  } catch (e: any) {
    return { ok: false, rpc_error: true, error: sanitizeFrontendError(e?.message || e || tr('Le Catalogue n’a pas répondu','The Catalog did not answer')) };
  } finally { if (timer) clearTimeout(timer); }
}

function PairingModal({ closeModal, purpose, providerId, title, onDone, startRpc, startArgs, minutes = 5, startTimeout = 15000 }: any) {
  const [state, setState] = useState<any>({ status: 'starting' });
  const [pad, setPad] = useState(false);
  const done = useRef(false);
  useEffect(() => {
    let alive = true;
    let timer: any;
    let sessionId = '';
    const finish = (r: any) => { if (done.current) return; done.current = true; onDone?.(r); };
    (async () => {
      const r = await pairingCall(startRpc || 'pairing_start', Array.isArray(startArgs) ? startArgs : [purpose, providerId || ''], startTimeout);
      sessionId = String(r?.id || '');
      if (!alive) {
        if (sessionId) void pairingCall('pairing_stop', [sessionId], 5000);
        return;
      }
      if (!r?.ok) {
        const error=r?.error || tr('Impossible d’ouvrir la session','Could not open the session');
        setState({ status: 'error', error });
        finish({ ok: false, error });
        return;
      }
      setState({ status: 'waiting', ...r });
      const poll = async () => {
        const st: any = await pairingCall('pairing_status', [r.id], 5000);
        if (!alive) return;
        if (st?.rpc_error) {
          setState((x: any) => ({ ...x, lastError: st.error || tr('Le Catalogue ne répond pas encore','The Catalog is not answering yet') }));
          timer = setTimeout(poll, 1500);
          return;
        }
        if (st?.status === 'done') {
          finish({ ok: true, ...(st.result || {}) });
          closeModal?.();
          return;
        }
        if (st && st.status !== 'waiting') {
          setState((x: any) => ({ ...x, status: st.status, error: st.error }));
          finish({ ok: false, status: st.status, error: st.error || '' });
          return;
        }
        if (st?.error) setState((x: any) => ({ ...x, lastError: st.error }));
        timer = setTimeout(poll, 1500);
      };
      timer = setTimeout(poll, 1500);
    })();
    return () => {
      alive = false;
      clearTimeout(timer);
      if (!done.current) { done.current = true; onDone?.({ ok: false, cancelled: true }); }
      if (sessionId) void pairingCall('pairing_stop', [sessionId], 5000);
    };
  }, []);
  const Root: any = ModalRoot;
  const svg = state.url ? qrSvg(state.url) : '';
  const label: any = { starting: tr('Ouverture de la session…','Opening the session…'), expired: tr('Session expirée','Session expired'), cancelled: tr('Session fermée','Session closed'), error: state.error || tr('Erreur','Error') };
  // The same step without a phone: the page's picture on the console, operated with the pad.
  if (pad && state.status === 'waiting') return <Root closeModal={closeModal} onCancel={closeModal}>
    <HosterPagePad step={(values: any) => pairingCall('phone_download_step', [values], 70000)} onDone={(reply: any) => { if (!done.current) { done.current = true; onDone?.({ ok: true, ...reply }); } closeModal?.(); }} />
    <GdButton onClick={() => setPad(false)} style={{ width: 220, margin: '8px auto 0' }}>{tr('Revenir au QR','Back to the QR')}</GdButton>
  </Root>;
  return (
    <Root closeModal={closeModal} onCancel={closeModal}>
      <Focusable autoFocus flow-children="column" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}>
        <div style={{ fontSize: 18, fontWeight: 700 }}>{title}</div>
        {state.status === 'waiting' && state.kind === 'captcha' && <GdButton data-gd-hoster-pad-open onClick={() => setPad(true)} style={{ width: 260 }}>{tr('Faire ici, à la manette','Do it here, with the controller')}</GdButton>}
        {state.status === 'waiting' && svg && (
          <>
            <div style={{ background: gx.paper, padding: 8, borderRadius: 8, width: 220, height: 220 }} dangerouslySetInnerHTML={{ __html: svg }} />
            <div style={{ fontSize:FS_META, opacity: 0.8, textAlign: 'center' }}>{typeof state.hint === 'string' && state.hint ? state.hint : tr('Scanner avec le téléphone (même réseau Wi-Fi), coller la valeur puis « Envoyer ».','Scan with your phone (same Wi-Fi network), paste the value, then “Send”.')}</div>
            <div style={{ fontSize:FS_META, opacity: 0.55, textAlign: 'center' }}>{state.kind === 'captcha' ? tr('Session locale','Local session') : tr('Usage unique','Single use')} {tr('· expire dans','· expires in')} {minutes} {tr('min · réseau local non chiffré : à utiliser à la maison.','min · unencrypted local network: use it at home.')}</div>
            {state.lastError && <div style={{ fontSize:FS_META, color: gx.error }}>{tr('Refusé :','Refused:')} {state.lastError}</div>}
          </>
        )}
        {state.status !== 'waiting' && <div style={{ fontSize:FS_META, opacity: 0.8 }}>{label[state.status] || state.status}</div>}
        <GdButton onClick={() => closeModal?.()} style={{ width: 200 }}>{tr('Fermer','Close')}</GdButton>
      </Focusable>
    </Root>
  );
}

function ShareQrModal({ closeModal, title, startRpc, startArgs, onDone }: any) {
  const [state,setState]=useState<any>({status:'starting'});
  const done=useRef(false);
  useEffect(()=>{
    let alive=true;
    let sessionId='';
    (async()=>{
      const r=await pairingCall(startRpc,Array.isArray(startArgs)?startArgs:[],20000);
      sessionId=String(r?.id||'');
      if(!alive){if(sessionId)void pairingCall('pairing_stop',[sessionId],5000);return;}
      if(!r?.ok){setState({status:'error',error:r?.error||tr('Partage impossible','Sharing failed')});if(!done.current){done.current=true;onDone?.(r);}return;}
      setState({status:'waiting',...r});
    })();
    return()=>{alive=false;if(sessionId)void pairingCall('pairing_stop',[sessionId],5000);if(!done.current){done.current=true;onDone?.({ok:true,closed:true});}};
  },[]);
  const svg=state.url?qrSvg(state.url):'';
  const Root:any=ModalRoot;
  return <Root closeModal={closeModal} onCancel={closeModal}>
    <Focusable autoFocus flow-children="column" style={{display:'flex',flexDirection:'column',alignItems:'center',gap:10,minWidth:360}}>
      <div style={{fontSize:18,fontWeight:700}}>{title}</div>
      {state.status==='starting'&&<div style={{fontSize:FS_META,opacity:.8}}>{tr('Préparation du diagnostic…','Preparing the diagnostic…')}</div>}
      {state.status==='waiting'&&svg&&<>
        <div style={{background:gx.paper,padding:8,borderRadius:8,width:220,height:220}} dangerouslySetInnerHTML={{__html:svg}}/>
        <div style={{fontSize:FS_META,opacity:.82,textAlign:'center'}}>{tr('Scanner le QR avec le téléphone puis télécharger le ZIP de diagnostic. Pour un signalement : joindre RAPPORT_DIAGNOSTIC.md (dans le ZIP).','Scan the QR with your phone, then download the diagnostic ZIP. For a report: attach RAPPORT_DIAGNOSTIC.md (in the ZIP).')}</div>
        <div style={{fontSize:FS_META,opacity:.55,textAlign:'center'}}>{tr('Lien temporaire · LAN uniquement · le ZIP est expurgé des secrets.','Temporary link · LAN only · secrets are removed from the ZIP.')}</div>
      </>}
      {state.status==='error'&&<div style={{fontSize:FS_META,color:gx.error,textAlign:'center'}}>{state.error||tr('Partage impossible','Sharing failed')}</div>}
      <GdButton onClick={()=>closeModal?.()} style={{width:200}}>{tr('Fermer','Close')}</GdButton>
    </Focusable>
  </Root>;
}

/** Read-only QR share: the phone downloads a backend-generated redacted artifact. */
export function openDiagnosticShare(title=tr('Diagnostic du Catalogue sur téléphone','Catalog diagnostic on the phone')):Promise<any>{
  return new Promise((resolve)=>{
    // The ZIP now carries RAPPORT_DIAGNOSTIC.md, built with this interface's telemetry.
    try{showModalWithFocusReturn(<ShareQrModal title={title} startRpc="diagnostic_share_start" startArgs={[collectFrontendTelemetry()]} onDone={resolve}/>);}
    catch(e){const safe=sanitizeFrontendError(e);console.error('[GameDeck] diagnostic share modal',safe);resolve({ok:false,error:safe});}
  });
}

/** Show a QR code; resolves when the phone submitted a valid value or the modal closed. */
/** Human step of a download method, done on the phone: its hoster pages out, the direct links back. */
export function openPhoneLinks(providerId: string, releaseId: string, variantId: string, release?: any): Promise<any> {
  return new Promise((resolve) => {
    // The release goes along only as the lookup hint the method list already uses; the backend re-reads the method itself.
    try { showModalWithFocusReturn(<PairingModal title={tr("Étape sur le téléphone","Step on the phone")} startRpc="phone_download_start" startArgs={[providerId, releaseId, variantId, release || null]} minutes={15} startTimeout={50000} onDone={resolve} />); }
    catch (e) { resolve({ ok: false, error: sanitizeFrontendError(e) }); }
  });
}
registerPhoneLinkOpener(openPhoneLinks);

export function openPairing(purpose: string, title: string, providerId = ''): Promise<any> {
  return new Promise((resolve) => {
    try {
      showModalWithFocusReturn(<PairingModal purpose={purpose} providerId={providerId} title={title} onDone={resolve} />);
    } catch (e) {
      const safe = sanitizeFrontendError(e);
      console.error('[GameDeck] pairing modal', safe);
      resolve({ ok: false, error: safe });
    }
  });
}
