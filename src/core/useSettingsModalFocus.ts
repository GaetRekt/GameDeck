import { useLayoutEffect, useRef } from 'react';
import { useFocusHandoff } from './focusHandoff';
import { steamWindowInFront } from './steamWindowFront';
import { consumeSettingsModalFocus } from './settingsModalReturn';
import { onCapture } from './inputBus';

export function useSettingsModalFocus(root: {current: HTMLElement | null}, view: string) {
  const initial = useRef<string | null>(null), handoff = useFocusHandoff();
  if (initial.current === null) initial.current = consumeSettingsModalFocus(view);
  useLayoutEffect(() => {
    const el = root.current, label = initial.current;
    if (!el || !label) return;
    let active = true;
    const doc = el.ownerDocument, cancel = () => { active = false; };
    const off = onCapture(doc, ['keydown', 'vgp_onbuttondown', 'pointerdown'], cancel, 'useSettingsModalFocus');
    handoff(() => active && el.isConnected && steamWindowInFront(doc)
      ? Array.from(el.querySelectorAll<HTMLElement>('button,[role="button"]')).find(button => button.textContent?.trim() === label) || null
      : null);
    return () => { active = false; off(); };
  }, [view]);
}
