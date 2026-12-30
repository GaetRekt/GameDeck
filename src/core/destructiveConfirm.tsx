import { useEffect, useRef } from 'react';
import { GdButton } from '../ui/gd';
import { Focusable, ModalRoot } from '@decky/ui';
import { showModalWithFocusReturn } from './focusReturn';
import { beginPanelMenuReturn } from './settingsModalReturn';
import { sanitizeFrontendError } from './frontendError';
import { linearRowButton } from '../controllerLinearNav';
import { tr } from './i18n';

/** A question that throws something away. X then A stopped a 150 GiB transfer:
 * Steam's ConfirmModal opens on its OK button. This one follows the console charter v2 (ConsoleDeck's `ui/charter.ts`,
 * `CxDestructive` / `cxDestructivePlan`, the same shape): Steam's dialog marked destructive, what will be lost first,
 * the focus on the safe button (« Garder », or « Continuer » for an operation under way), B the safe button, X nothing;
 * only A on the destructive button destroys. */
export type CxDestructive = { title: string; loss?: string[]; body?: string; confirm: string; keep?: string; alternative?: string };
export type DestructivePlan = { title: string; lines: string[]; keep: string; confirm: string; alternative?: string };
/** A third way between keeping and destroying (« Copier puis désinstaller »), between the two buttons. */
export type DestructiveChoice = 'keep' | 'alternative' | 'confirm';

export function destructivePlan(q: CxDestructive, keepWord: string): DestructivePlan {
  const clean = (s: unknown) => String(s ?? '').replace(/[ \t\r\n]+/g, ' ').trim();   // never the no-break spaces of « … » and « ? »: a line ended on « «
  const lines = [...(q.loss || []).map(clean), clean(q.body)].filter(Boolean);
  const alternative = clean(q.alternative);
  return { title: clean(q.title), lines, keep: clean(q.keep) || keepWord, confirm: clean(q.confirm), ...(alternative ? { alternative } : {}) };
}

export function DestructiveModal({ closeModal, plan, onDone }: { closeModal?: () => void; plan: DestructivePlan; onDone: (choice: DestructiveChoice) => void }) {
  const Root: any = ModalRoot;
  const done = useRef(false);
  const finish = (value: DestructiveChoice) => { if (done.current) return; done.current = true; onDone(value); closeModal?.(); };
  useEffect(() => () => { if (!done.current) { done.current = true; onDone('keep'); } }, []);
  // Steam's legend names what each button does — A the button's own word, B the safe one (« B Garder »,
  // « B Continuer »): it said « B Retour », the charter's question says « B Annuler » (ui/console.tsx CxConfirm, the same).
  const legend = (word: string) => ({ onOKActionDescription: word, onCancelActionDescription: plan.keep });
  return (
    <Root closeModal={() => finish('keep')} onCancel={() => finish('keep')} bDestructiveWarning>
      <Focusable flow-children="column" data-gd-destructive-confirm style={{ display: 'flex', flexDirection: 'column', gap: 12, minWidth: 440, maxWidth: 'min(760px, 80vw)' }}>
        <div style={{ fontSize: 22, fontWeight: 700, lineHeight: 1.25 }}>{plan.title}</div>
        {plan.lines.map((line, n) => <div key={n} style={{ fontSize: n === 0 ? 18 : 16, lineHeight: 1.45, opacity: n === 0 ? 1 : 0.78 }}>{line}</div>)}
        <Focusable flow-children="row" style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }} onButtonDown={linearRowButton}>
          <GdButton preferredFocus data-gd-confirm="keep" onClick={() => finish('keep')} {...legend(plan.keep)} style={{ minWidth: '10em' }}>{plan.keep}</GdButton>
          {plan.alternative ? <GdButton data-gd-confirm="alternative" onClick={() => finish('alternative')} {...legend(plan.alternative)} style={{ minWidth: '10em' }}>{plan.alternative}</GdButton> : null}
          <GdButton kind="danger" data-gd-confirm="confirm" onClick={() => finish('confirm')} {...legend(plan.confirm)} style={{ minWidth: '10em' }}>{plan.confirm}</GdButton>
        </Focusable>
      </Focusable>
    </Root>
  );
}

/** True once A was pressed on the destructive button, false otherwise. Also called the way `confirmAction` is:
 * (title, what is lost, destructive word, safe word). */
export function confirmDestructive(q: CxDestructive | string, body?: string, confirm = tr('Supprimer', 'Delete'), keep?: string): Promise<boolean> {
  return chooseDestructive(typeof q === 'string' ? { title: q, body, confirm, keep } : q).then((choice) => choice === 'confirm');
}

/** The button A was pressed on; 'keep' for B, a closed question or a failure. */
export function chooseDestructive(q: CxDestructive): Promise<DestructiveChoice> {
  const plan = destructivePlan(q, tr('Garder', 'Keep'));
  return new Promise((resolve) => {
    const keepPage = beginPanelMenuReturn();
    let settled = false;
    const finish = (value: DestructiveChoice) => { if (settled) return; settled = true; keepPage(); resolve(value); };
    try { showModalWithFocusReturn(<DestructiveModal plan={plan} onDone={finish} />); }
    catch (e) { console.error('[GameDeck] destructive confirmation', sanitizeFrontendError(e)); finish('keep'); }
  });
}
