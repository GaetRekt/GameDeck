/* GameDeck's own layer over the console's shared charter.
 * `./console.tsx` and `./charter.ts` are the SAME files as ConsoleDeck's, NovaHome's and MediaDeck's (a test
 * compares them when those repositories sit beside this one): never change them here — change them in ConsoleDeck, then copy.
 * Everything they give is given here too (`export *`), so that a GameDeck module imports one place: `ui/gd`.
 * What follows is GameDeck's own, because GameDeck's screens open in the Quick Access menu and full screen alike:
 * - `gdFont`, `gdScreenVars`: the screen's text sizes as variables (`--gd-fs-*`) the screen sets — 13 px in the Quick Access
 *   menu, the charter's full-screen sizes (never under 16 px, times « Taille du texte ») in a full-screen page;
 * - `CxStatus` with its layout written on it (not every GameDeck screen carries <CxStyle />), at the screen's meta size;
 * - `CxMore` that can fold into a button of the caller's (`Control`), `CxMessage`/`toneOf`/`said` (a message's mark becomes
 *   the charter's icon), `CxField`;
 * - `GdButton`: the button of a GameDeck screen — the kit's CxButton in a full-screen page, Steam's own in the Quick Access
 *   panel (`GdSurface`, given by the screen). */
import { Children, createContext, isValidElement, useContext, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { DialogButton } from '@decky/ui';
import { said, tr } from '../core/i18n';
import { cx, cxFont, CxButton, CxMore as SharedMore, CxStatus as SharedStatus, CxStyle, type CxTone } from './console';

export * from './console';

/** The size of a full-screen page by its role (meta 16, body 18, title 22, h1 32 at Steam's 844 lines, times « Taille du
 * texte »): the shared charter's own (`cxFont(role)`, never under 16 px). */
export const gdPageSize = cxFont;
/** Text sizes. `--gd-fs-*` are set by the screen (`gdScreenVars`); outside a screen the fallback is the panel's.
 * `full`: meta text that also shows outside GameDeck's screens — Steam's pages, the Store, an install window, a dialog —,
 * which are all full screen: the screen's size inside a screen (13 px in the Quick Access menu), the page's meta size
 * (16 px at least) elsewhere. Pills take the screen's meta size: 16 px at least full screen, 13 px in the Quick Access menu. */
export const gdFont = { meta: 'var(--gd-fs-meta, 13px)', body: 'var(--gd-fs-body, 14px)', chip: 'var(--gd-fs-meta, 16px)', full: `var(--gd-fs-meta, ${cxFont('meta')})` } as const;
/** The Quick Access panel: 13 px. A full-screen page: the charter's sizes, never under 16 px. */
export const gdScreenVars = (fullscreen: boolean): Record<string, string> => fullscreen
  ? { '--gd-fs-meta': cxFont('meta'), '--gd-fs-body': cxFont('body'), '--gd-fs-title': cxFont('title'), '--gd-fs-h1': cxFont('h1') }
  : { '--gd-fs-meta': '13px', '--gd-fs-body': '14px' };
/** No scroll bar: the list follows the focus, as Steam's own lists do. */
export const gdNoScrollbar: CSSProperties = { scrollbarWidth: 'none' };

/** One state: the shared charter's, with its line's layout written on it, at the screen's meta size. */
export function CxStatus(props: { tone?: CxTone; label?: ReactNode; detail?: ReactNode; children?: ReactNode; style?: CSSProperties }) {
  return <SharedStatus {...props} style={{ display: 'flex', alignItems: 'flex-start', gap: 8, width: '100%', minWidth: 0, fontSize: gdFont.meta, lineHeight: 1.4, overflowWrap:'break-word', ...props.style }} />;
}

/** « Détails » folded: the shared charter's row in the Quick Access menu; `Control` folds into a button of the caller's
 * (a DialogButton, a ButtonItem already inside a row). */
export function CxMore({ Control, title, children }: { Control?: any; title?: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  if (!Control) return <SharedMore title={title}>{children}</SharedMore>;
  const name = title || tr('Détails', 'Details');
  return <>
    <Control layout="below" data-cx-more aria-expanded={open} onClick={() => setOpen(!open)}
      onOKActionDescription={open ? tr('Replier', 'Fold') : tr('Déplier', 'Unfold')}>
      <span style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '1em', width: '100%', textAlign: 'left' }}>
        <span style={{ minWidth: 0 }}>{name}</span><span aria-hidden="true" style={{ flex: '0 0 auto', opacity: 0.8 }}>{open ? '▴' : '▾'}</span>
      </span></Control>
    {open ? children : null}
  </>;
}
const MARKS: [string, CxTone][] = [['✓', 'ok'], ['✕', 'error'], ['⚠', 'warn'], ['⏳', 'busy']];
/** A message of the interface is a sentence; the mark the code puts in front only carries its tone, and is never shown. */
export { said };   // core/i18n.ts: beside `tr`, the same marks as MARKS
/** The tone of a message and its sentence without the mark. A sentence that ends with « … » is under way. */
export function toneOf(text: unknown): { tone: CxTone; label: string } {
  const value = String(text ?? '').trim();
  for (const [mark, tone] of MARKS) if (value.startsWith(mark)) return { tone, label: value.slice(mark.length).trim() };
  return { tone: value.endsWith('…') ? 'busy' : 'info', label: value };
}

/** The feedback line of a screen (`msg`): its mark becomes the icon of the state. */
export function CxMessage({ text, style }: { text: unknown; style?: CSSProperties }) {
  if (text === null || text === undefined || text === '' || text === false) return null;
  if (typeof text !== 'string') return <CxStatus tone="info" style={style}>{text as ReactNode}</CxStatus>;
  const { tone, label } = toneOf(text);
  return <CxStatus tone={tone} label={label} style={{ marginTop: 8, ...style }} />;
}

/** A text field of the charter: a pill (surface, thin line, accent in focus), its name over it in the size and the case of every
 * other text (Steam writes it in capitals of 13 px), its effect in one sentence under it.
 * Only our own attribute is aimed at, and the text input inside it; the field itself stays Steam's (keyboard, focus). */
const FIELD_CSS = `[data-cx-field]{width:100%;min-width:0}
[data-cx-field] input{box-sizing:border-box;border-radius:999px!important;background:${cx.surface}!important;color:${cx.text}!important;border:1px solid ${cx.line}!important;font-size:var(--gd-fs-body,14px)!important;padding:10px 20px!important}
[data-cx-field] input:focus{border-color:${cx.accent}!important;box-shadow:${cx.ring};outline:none}
[data-cx-field] .DialogLabel{font-size:var(--gd-fs-meta,13px)!important;text-transform:none!important;letter-spacing:0!important}
[data-cx-field-effect]{font-size:var(--gd-fs-meta,13px);opacity:.7;line-height:1.45;margin-top:6px}`;
export function CxField({ effect, children }: { effect?: ReactNode; children: ReactNode }) {
  return <div data-cx-field><style>{FIELD_CSS}</style>{children}{effect ? <div data-cx-field-effect>{effect}</div> : null}</div>;
}

/** Where a GameDeck control is drawn. `panel`: where Steam's own controls are kept — inside the Quick Access menu, where
 * Decky's and Steam's controls carry Steam's look and scale (the charter), and in the launch's dialogs, drawn as Steam's
 * own; otherwise a full-screen page or a dialog over one. `styled`: the kit's rules
 * (<CxStyle />) are already in the tree. The screen gives it (ControllerScreen); a dialog has none: a page, unstyled. */
export const GdSurface = createContext<{ panel: boolean; styled: boolean }>({ panel: false, styled: false });
/** What a screen gives: the Quick Access panel, or a full-screen page — both carry <CxStyle />. */
export const GD_SURFACE = { panel: { panel: true, styled: true }, page: { panel: false, styled: true } } as const;

/** The button of a GameDeck screen, with Steam's DialogButton's props (`onClick`, `disabled` or `aria-disabled`,
 * `onOKActionDescription`, `className`, `style`, `data-*`…). Full screen, it is the kit's CxButton: an outline at rest, the
 * accent's fill under the focus, the same with and without a theme — never Steam's grey square. `gd-primary-install` in
 * its classes makes it the screen's main button (CxButton `kind="main"`); `aria-pressed` a choice in place (`on`). In the
 * Quick Access panel it stays Steam's DialogButton. `onClick` gets an event-like object whose `currentTarget` is the
 * button (a page gives the focus back to it after a viewer it opened). */
export function GdButton({ children, onClick, disabled, onOKActionDescription, className, style, kind, ...rest }: Record<string, any>) {
  const surface = useContext(GdSurface), el = useRef<HTMLElement | null>(null);
  if (surface.panel) return <DialogButton {...rest} disabled={disabled} className={className} style={style} onOKActionDescription={onOKActionDescription} onClick={onClick}>{children}</DialogButton>;
  const off = !!disabled || rest['aria-disabled'] === true || rest['aria-disabled'] === 'true';
  const pressed = rest['aria-pressed'];
  const main = kind || (/(^|\s)gd-primary-install(\s|$)/.test(String(className || '')) ? 'main' : 'plain');
  // An icon written before the words (<FaPlay /> Jouer) becomes the button's icon: the kit's gap between them
  const parts = Children.toArray(children), lead = parts[0];
  const text = (p: unknown) => typeof p === 'string' || typeof p === 'number' || (isValidElement(p) && p.type === 'span');
  const icon = parts.length > 1 && isValidElement(lead) && typeof lead.type !== 'string' && parts.slice(1).every(text) ? lead : undefined;
  const after = parts.slice(1);
  const words = !icon ? children : after.every((p) => typeof p === 'string' || typeof p === 'number') ? after.join('').trim() : after;
  const seen = (handler?: (e: any) => void) => (e: any) => { if (e?.currentTarget) el.current = e.currentTarget; handler?.(e); };
  const button = <CxButton {...rest} kind={main} disabled={off} on={pressed === undefined ? undefined : pressed === true || pressed === 'true'}
    icon={icon} className={className} style={style} legend={onOKActionDescription === undefined ? undefined : { ok: onOKActionDescription }}
    onGamepadFocus={seen(rest.onGamepadFocus)} onFocus={seen(rest.onFocus)}
    onClick={() => onClick?.({ currentTarget: el.current, target: el.current, preventDefault() {}, stopPropagation() {} })}>{words}</CxButton>;
  return surface.styled ? button : <><CxStyle />{button}</>;
}
