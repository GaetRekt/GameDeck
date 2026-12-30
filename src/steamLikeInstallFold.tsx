import type { ReactNode } from 'react';
import { DialogButton, Focusable } from '@decky/ui';
import { FaChevronDown, FaChevronRight } from 'react-icons/fa';
import { tr } from './core/i18n';

/** A part of the install window behind its title (« Autres versions et méthodes », « Détails techniques »), one
 * stop for the controller while it is folded. The chevron is the charter's icon, never « ▸ » written in the text.
 * `forced` keeps it open while the window waits for a choice made inside it (a method to pick, a phone step). */
export function InstallFold({ id, title, open, forced = false, onToggle, children }: { id: string; title: string; open: boolean; forced?: boolean; onToggle: () => void; children: ReactNode }) {
  const shown = open || forced;
  const Chevron = shown ? FaChevronDown : FaChevronRight;
  return <Focusable flow-children="column" className="gd-install-fold" data-gd-install-fold-part={id}>
    <DialogButton className="gd-dialog-control gd-install-fold-toggle" data-gd-install-fold={id} aria-expanded={shown}
      onOKActionDescription={shown ? (forced ? '' : tr('Replier', 'Fold')) : tr('Déplier', 'Unfold')}
      onClick={() => { if (!forced) onToggle(); }}><Chevron aria-hidden="true" /><span>{title}</span></DialogButton>
    {shown && <div className="gd-install-fold-body">{children}</div>}
  </Focusable>;
}
