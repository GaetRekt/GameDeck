import React, { useEffect, useRef, useState } from 'react';
import { ConfirmModal, Focusable, ModalRoot, TextField } from '@decky/ui';
import { GdButton } from './ui/gd';
import { showModalWithFocusReturn } from './core/focusReturn';
import { beginPanelMenuReturn } from './core/settingsModalReturn';
import { sanitizeFrontendError } from './core/frontendError';

import { linearRowButton } from './controllerLinearNav';
import { tr } from './core/i18n';
export function confirmAction(
  title: string,
  description: string,
  okText = tr('Confirmer','Confirm'),
  cancelText = tr('Annuler','Cancel'),
): Promise<boolean> {
  return new Promise((resolve) => {
    let settled = false;
    // A confirmation asked from the Storage page of the panel brought GameDeck back to its home — Decky
    // unmounts the panel under the dialog, and only the settings pages were given back. Any page of the panel is now
    // kept for the time of the dialog; a page that stayed mounted, or a return another flow already holds, is untouched.
    const keepPage = beginPanelMenuReturn();
    const finish = (value: boolean) => {
      if (settled) return;
      settled = true;
      keepPage();
      resolve(value);
    };
    const Modal: any = ConfirmModal;
    try {
      showModalWithFocusReturn(
        <Modal
          strTitle={title}
          strDescription={description}
          strOKButtonText={okText}
          strCancelButtonText={cancelText}
          onOK={() => finish(true)}
          onCancel={() => finish(false)}
        />,
      );
    } catch (e) {
      console.error('[GameDeck] ConfirmModal', sanitizeFrontendError(e));
      finish(false);
    }
  });
}



function ControllerPanelModal({ closeModal, title, children }: any) {
  const Root: any = ModalRoot;
  return (
    <Root closeModal={closeModal} onCancel={closeModal}>
      <Focusable autoFocus flow-children="column" style={{ display: 'flex', flexDirection: 'column', gap: 10, minWidth: 480, maxWidth: 860, maxHeight: '78vh', overflowY: 'auto', padding: 4 }}>
        <div style={{ fontSize: 18, fontWeight: 700 }}>{title}</div>
        {children}
        <GdButton onClick={() => closeModal?.()} style={{ width: 180, marginTop: 6 }}>{tr('Fermer','Close')}</GdButton>
      </Focusable>
    </Root>
  );
}

/** Controller-first modal shell for game-specific advanced panels. */
export function openControllerPanel(title: string, children: React.ReactNode): boolean {
  try {
    showModalWithFocusReturn(<ControllerPanelModal title={title}>{children}</ControllerPanelModal>);
    return true;
  } catch (e) {
    console.error('[GameDeck] controller panel modal', sanitizeFrontendError(e));
    return false;
  }
}

function TextPromptModal({ closeModal, title, description, initial, placeholder, onDone }: any) {
  const Root: any = ModalRoot;
  const [value, setValue] = useState(String(initial || ''));
  const done = useRef(false);
  const finish = (v: string | null) => {
    if (done.current) return;
    done.current = true;
    onDone?.(v);
    closeModal?.();
  };
  useEffect(() => () => { if (!done.current) { done.current = true; onDone?.(null); } }, []);
  return (
    <Root closeModal={() => finish(null)} onCancel={() => finish(null)}>
      <Focusable autoFocus flow-children="column" style={{ display: 'flex', flexDirection: 'column', gap: 10, minWidth: 440 }}>
        <div style={{ fontSize: 18, fontWeight: 700 }}>{title}</div>
        {description && <div style={{ fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))', opacity: .75 }}>{description}</div>}
        <TextField value={value} description={placeholder || ''} onChange={(e: any) => setValue(typeof e === 'string' ? e : String(e?.target?.value ?? ''))} />
        <Focusable flow-children="row" style={{ display: 'flex', gap: 8 }} onButtonDown={linearRowButton}>
          <GdButton onClick={() => finish(value.trim() || null)}>{tr('Valider','OK')}</GdButton>
          <GdButton onClick={() => finish(null)}>{tr('Annuler','Cancel')}</GdButton>
        </Focusable>
      </Focusable>
    </Root>
  );
}

/** Steam-style controller text prompt used instead of inline keyboard fields on app-details pages. */
export function promptControllerText(title: string, description = '', initial = '', placeholder = ''): Promise<string | null> {
  return new Promise((resolve) => {
    try { showModalWithFocusReturn(<TextPromptModal title={title} description={description} initial={initial} placeholder={placeholder} onDone={resolve} />); }
    catch (e) { console.error('[GameDeck] text prompt modal', sanitizeFrontendError(e)); resolve(null); }
  });
}
