import { DialogButton } from '@decky/ui';

/**
 * A DialogButton that stays in Steam's gamepad focus graph while an action runs.
 *
 * `disabled={busy}` removes the node the user just pressed from the focus tree: Steam
 * then moves focus somewhere else (or nowhere) and the next D-pad press goes to an
 * unexpected place — the "Télécharger quand dispo" / "Gérer avec GameDeck" bugs. While
 * busy the button keeps its focus, is announced/dimmed as disabled and ignores A.
 * `disabled` stays available for genuinely unavailable actions that are never the
 * focused node when they switch state. Buttons that need a ref keep DialogButton with
 * the same aria-disabled + guarded onClick pattern.
 */
export function BusyButton({ busy, onClick, style, className, children, ...rest }: any) {
  const inert = !!busy;
  return <DialogButton
    {...rest}
    className={`${className || ''}${inert ? ' gd-busy-action' : ''}`.trim()}
    style={inert ? { ...(style || {}), opacity: 0.62 } : style}
    aria-disabled={inert || undefined}
    aria-busy={inert || undefined}
    onClick={(event: any) => { if (inert) return; onClick?.(event); }}
  >{children}</DialogButton>;
}

