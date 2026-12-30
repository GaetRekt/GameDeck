/** The full-screen Catalogue's frame — the controller screen, the rail of its rubrics — stays on screen from one
 * rubric to the next: LB / RB, or a line of the rail, change the page inside it only. (Each rubric used to be a component of
 * its own kind around the whole: React threw the frame away and drew it again at every change.)
 *
 * A screen goes on drawing `<ControllerScreen onBack=…>` around its content. In the Catalogue that is
 * `StoreScreen`: it draws the content where it is and says the rest to the frame above it, which redraws itself only when
 * something it shows changed; what a button does is read at the press, never kept. */
import { createContext, useContext, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { ControllerScreen } from '../controllerScreen';
import { StoreShell } from './storeShell';
import { screenBumper, STORE_TABS } from './storeNavigation';
import { CX_RUBRIC_LEGEND } from '../ui/charter';
import { tr } from './i18n';

/** What the frame shows of the screen in it. */
type Said = { sheet: boolean; back: boolean; trigger: boolean; triggerHint: string; railBack: boolean };
type Slot = { say: (props: any) => void };
const Frame = createContext<Slot | null>(null);
const QUIET: Said = { sheet: false, back: true, trigger: false, triggerHint: '', railBack: false };
const same = (a: Said, b: Said) => (Object.keys({ ...a, ...b }) as (keyof Said)[]).every((k) => a[k] === b[k]);

/** The ControllerScreen of a screen of the full-screen Catalogue. */
export function StoreScreen(props: any) {
  const frame = useContext(Frame);
  // before the frame's own effects of the same commit (a child's run first), so that they read this screen
  useLayoutEffect(() => { frame?.say(props); });
  return <>{props.children}</>;
}

export function StoreFrame({ view, setView, selectedTab, inputSession, ownBacks, children }: {
  view: string; setView: (view: string) => void; selectedTab: number; inputSession: any;
  /** The backs of a rubric's own page (never a sheet's nor a profile's): B then goes to the rail first. */ ownBacks: WeakSet<() => void>; children: ReactNode;
}) {
  const now = useRef<any>({}), shown = useRef<Said>(QUIET), place = useRef(view), step = useRef<((direction: number) => void) | null>(null);
  place.current = view;
  const [said, setSaid] = useState<Said>(QUIET);
  const slot = useRef<Slot>({ say: (props) => {
    now.current = props;
    const next: Said = { sheet: !!props.sheet, back: !!props.onBack, trigger: !!props.onTrigger, triggerHint: String(props.triggerHint || ''),
      railBack: props.railBack ?? (!!props.onBack && ownBacks.has(props.onBack) && STORE_TABS.some((tab) => tab.view === place.current)) };
    if (same(shown.current, next)) return;
    shown.current = next; setSaid(next);
  } }).current;
  const acts = useRef({
    back: () => now.current.onBack?.(),
    trigger: (direction: number) => now.current.onTrigger?.(direction),
    // A game's sheet is no rubric (kit 4.1 CxSheet, as Découvrir's): LB / RB are taken there and do nothing — they never
    // leave it for the next rubric nor empty the history of the page under it
    bumper: (direction: number) => {
      if (document.querySelector('[role="dialog"][aria-modal="true"]')) return;
      step.current?.(direction);
    },
  }).current;
  // Steam draws two buttons of the same words together: « LB RB Rubriques », « LT RT Page »
  return <ControllerScreen fullscreen storeMode inputSession={inputSession} onBack={said.back ? acts.back : undefined}
    onBumper={screenBumper(said.sheet, true, acts.bumper, undefined)} bumperHint={screenBumper(said.sheet, true, tr(...CX_RUBRIC_LEGEND.lb), undefined)}
    onTrigger={said.trigger ? acts.trigger : undefined} triggerHint={said.triggerHint || undefined}>
    <StoreShell step={step} view={view} setView={setView} selectedTab={selectedTab} railBack={said.railBack} onBack={said.back ? acts.back : undefined}>
      <Frame.Provider value={slot}>{children}</Frame.Provider>
    </StoreShell>
  </ControllerScreen>;
}
