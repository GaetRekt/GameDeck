import { useReducer } from 'react';
import { SettingsControl } from './settingsControl';
import { tr } from './i18n';

// What is unfolded stays so for the session: a menu or a confirmation opened from the panel unmounts the panel.
const unfolded = new Set<string>();
export const sectionUnfolded = (id: string) => unfolded.has(id);
export function toggleSection(id: string) { if (!unfolded.delete(id)) unfolded.add(id); return unfolded.has(id); }

/** A part of a long screen behind its title: one stop for the controller instead of a dozen. The catalogue screen
 * of the settings had some thirty controls in one column — fifteen presses to reach its second part,
 * counted on a console. `forced` keeps a part unfolded while something it shows is running. */
export function FoldedSection({ id, title, summary, forced = false, children, PanelSection, PanelSectionRow }: any) {
  const [, again] = useReducer((count: number) => count + 1, 0);
  const open = forced || unfolded.has(id);
  return <>
    <PanelSection>
      <PanelSectionRow>
        <SettingsControl data-gd-folded-section={id} aria-expanded={open} aria-disabled={forced || undefined} layout="below" description={open ? (forced ? tr('Affiché tant qu’une opération est en cours.','Shown while an operation is under way.') : undefined) : summary}
          onClick={() => { if (forced) return; toggleSection(id); again(); }}>{open ? '▾ ' : '▸ '}{title}</SettingsControl>
      </PanelSectionRow>
    </PanelSection>
    {open && children}
  </>;
}
