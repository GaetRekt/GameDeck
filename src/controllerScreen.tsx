import { useEffect, useRef } from 'react';
import { Focusable, GamepadButton } from '@decky/ui';
import { focusedIn } from './core/focusReturn';
import { steamWindowInFront } from './core/steamWindowFront';
import { sanitizeFrontendError } from './core/frontendError';
import { useBoundedScreenVisibility } from './core/boundedScreenVisibility';
import { useQamScreenTop } from './core/qamScreenTop';
import { take } from './core/inputBus';
import { hintText, tr } from './core/i18n';
import { CxStyle, GD_SURFACE, GdSurface, gdNoScrollbar, gdScreenVars, useLook } from './ui/gd'; import { GD_LOOK_PLUGIN, GD_PLACE } from './core/gdLook';

// Two independent, unambiguous sources for the L/R shortcuts — each with its own
// mapping, so nothing is "guessed":
//  1. SteamClient.Input.RegisterForControllerInputMessages (raw controller stream,
//     values 28/29 triggers, 30/31 shoulders). Its callback shape differs across Steam
//     builds (array of messages, a single message object, or positional args), so the
//     payload is normalised instead of assumed.
//  2. Focusable.onButtonDown, whose GamepadButton enum is exported and documented by
//     @decky/ui (BUMPER_LEFT=5, BUMPER_RIGHT=6, TRIGGER_LEFT=7, TRIGGER_RIGHT=8). It is
//     the navigation-event enum, not the raw one: an earlier version removed it as "ambiguous" and
//     left the shortcuts dependent on a single unverified signature.
// Both feed one handler with a short de-duplication window, so a build that delivers
// both events acts once.
const RAW_L2 = 28, RAW_R2 = 29, RAW_L1 = 30, RAW_R1 = 31;
const NAV_L1 = 5, NAV_R1 = 6, NAV_L2 = 7, NAV_R2 = 8;

/** Normalise any RegisterForControllerInputMessages payload to {button, pressed}[]. */
export function normalizeControllerInput(...args: any[]): { button: number; pressed: boolean }[] {
  const out: { button: number; pressed: boolean }[] = [];
  const push = (m: any) => {
    if (m == null) return;
    const button = Number(m.unButton ?? m.nButton ?? m.button ?? m.eButton ?? NaN);
    if (!Number.isFinite(button)) return;
    const raw = m.bPressed ?? m.pressed ?? m.bIsDown ?? m.down;
    out.push({ button, pressed: raw === undefined ? true : !!raw });
  };
  const first = args[0];
  if (Array.isArray(first)) first.forEach(push);
  else if (first && typeof first === 'object') push(first);
  else if (typeof first === 'number' || typeof args[1] === 'number') {
    // Positional (controller, button, pressed) — the shape an earlier version assumed.
    const button = Number(typeof args[1] === 'number' ? args[1] : first);
    const pressed = args[2] === undefined ? true : !!args[2];
    if (Number.isFinite(button)) out.push({ button, pressed });
  }
  return out;
}

/**
 * Controller screen. Shoulder shortcuts are wired only for our fullscreen route; the
 * Quick Access Menu deliberately leaves L/R buttons to Steam.
 */
export function ControllerScreen({ children, onBack, fullscreen = false, storeMode = false, inputSession, onBumper, onTrigger, bumperHint, bumperHints, triggerHint }: any) {
  const Root: any = Focusable;
  const rootRef = useRef<HTMLElement>(null);
  const bumperRef = useRef<any>(onBumper), triggerRef = useRef<any>(onTrigger);
  bumperRef.current = onBumper; triggerRef.current = onTrigger;
  const localLastFire = useRef<{ at: number; dir: number; kind: string }>({ at: 0, dir: 0, kind: '' });
  const lastFire = inputSession || localLastFire;
  const input = (window as any).SteamClient?.Input;
  const local = fullscreen && (onBumper || onTrigger);
  const fire = (kind: 'bumper' | 'trigger', dir: number) => {
    const root = rootRef.current, doc = root?.ownerDocument;
    if (root && doc) {
      if (!root.isConnected || Array.from(doc.querySelectorAll('[role="dialog"]')).some(el => el.getBoundingClientRect().width > 0)) return;
      const focused = focusedIn(doc);
      if (!focused || !root.contains(focused)) return;
      // Another CEF window may retain a stale DOM input, but Steam removes its
      // gamepad marker. Neither that input nor an inactive document owns R1/L1.
      if (!steamWindowInFront(doc)) return;
    }
    const now = Date.now();
    const last = lastFire.current;
    if (last.kind === kind && last.dir === dir && now - last.at < 220) return; // same press seen twice
    lastFire.current = { at: now, dir, kind };
    const cb = kind === 'bumper' ? bumperRef.current : triggerRef.current;
    cb?.(dir);
  };
  useEffect(() => {
    if (!local || !input?.RegisterForControllerInputMessages) return;
    let sub: any = null;
    try {
      sub = input.RegisterForControllerInputMessages((...args: any[]) => {
        for (const { button, pressed } of normalizeControllerInput(...args)) {
          if (!pressed) continue;
          if (bumperRef.current && (button === RAW_L1 || button === RAW_R1)) fire('bumper', button === RAW_L1 ? -1 : 1);
          else if (triggerRef.current && (button === RAW_L2 || button === RAW_R2)) fire('trigger', button === RAW_L2 ? -1 : 1);
        }
      });
    } catch (e) { console.warn('[GameDeck] controller shortcut registration', sanitizeFrontendError(e)); }
    return () => { try { sub?.unregister?.(); sub?.Unregister?.(); } catch {} };
  }, [!!local, input]);
  const onButtonDown = local
    ? (evt: any) => {
        const b = Number(evt?.detail?.button);
        let dir = 0;
        if (bumperRef.current && (b === NAV_L1 || b === NAV_R1)) { dir = b === NAV_L1 ? -1 : 1; fire('bumper', dir); }
        else if (triggerRef.current && (b === NAV_L2 || b === NAV_R2)) { dir = b === NAV_L2 ? -1 : 1; fire('trigger', dir); }
        if (dir) take(evt, 'controllerScreen', null, false);
      }
    : undefined;
  // Let Decky/Steam own the controller navigation tree.
  // An earlier recovery watched document.activeElement after *every* render
  // and called DOM focus() when it looked orphaned. Steam gamepad navigation does not
  // reliably mirror its focus into document.activeElement, so polling/state rerenders
  // repeatedly "recovered" focus to an earlier row and scrolled the screen upward.
  // autoFocus is mount-scoped by Focusable and therefore only bootstraps a newly
  // entered GameDeck view; normal D-pad navigation is never overridden afterwards.


  // Every screen of our full-screen route owns its scroll (only the dependencies screen did, by `scrollContent`).
  // Taller than the window without it, a screen made Steam scroll its own page as the focus went down: Steam's
  // footer in the middle of the screen, its header gone — seen on a console with the home after « Retour »
  // from the full-screen library.
  const ownedScroll = fullscreen && !storeMode, look = useLook(GD_LOOK_PLUGIN, GD_PLACE);   // palettes (23/12): GameDeck's look in its place on every screen's root, with and without a theme
  const visibility=useBoundedScreenVisibility(rootRef,ownedScroll,!fullscreen),panelTop=useQamScreenTop(rootRef,!fullscreen);
  // No « A · … B · … L1/R1 · … » line written under the screen; Steam's legend names them.
  const shoulders = local && GamepadButton ? { ...(onBumper ? { [GamepadButton.BUMPER_LEFT]: hintText(bumperHints?.[0] || bumperHint || tr('Filtre', 'Filter')), [GamepadButton.BUMPER_RIGHT]: hintText(bumperHints?.[1] || bumperHint || tr('Filtre', 'Filter')) } : {}),
    ...(onTrigger ? { [GamepadButton.TRIGGER_LEFT]: triggerHint || 'Page', [GamepadButton.TRIGGER_RIGHT]: triggerHint || 'Page' } : {}) } : undefined;
  return (
    <Root
      autoFocus
      ref={rootRef}
      data-gd-qam-screen={!fullscreen || undefined}
      data-gd-store-shell={storeMode || undefined}
      data-gd-screen-scroll={ownedScroll || undefined}
      {...(ownedScroll?visibility:fullscreen?{}:panelTop)}
      flow-children="column"
      onCancelButton={onBack} onCancelActionDescription={onBack ? tr('Retour', 'Back') : undefined}
      actionDescriptionMap={shoulders}
      onButtonDown={onButtonDown}
      style={{ ...look.vars, ...gdScreenVars(fullscreen), padding: storeMode ? 0 : fullscreen ? '20px 34px' : '4px 8px', width: '100%', boxSizing: 'border-box',
        // The page starts under Steam's top bar (40 px, drawn over it): the title and « B » were hidden behind it.
        ...(ownedScroll ? {...gdNoScrollbar,height:'100vh',minHeight:0,overflowY:'auto',overflowX:'hidden',overscrollBehavior:'contain',paddingTop:'calc(var(--basicui-header-height,40px) + 14px)',
          paddingBottom:'max(64px,calc(var(--gamepadui-current-footer-height,40px) + 20px))',scrollPaddingBlock:'calc(var(--basicui-header-height,40px) + 20px) 64px'} as const : {}) }}
    >
      <CxStyle /><GdSurface.Provider value={fullscreen ? GD_SURFACE.page : GD_SURFACE.panel}>{children}</GdSurface.Provider>
    </Root>
  );
}
