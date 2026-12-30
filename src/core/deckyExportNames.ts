/** Names GameDeck imports from `@decky/ui`, and the check made of them when the plugin loads.
 *
 * A Steam client update can leave one of these exports undefined: the screen that uses it then fails where it is
 * drawn, far from the cause. The absence is said once, at load, in the diagnostic report (review of the DeckyHub
 * rules: idea noted then, written). Pure: tested without Steam. */
export const DECKY_UI_NAMES = [
  'ButtonItem', 'ConfirmModal', 'DialogButton', 'DialogHeader', 'Dropdown', 'Field', 'Focusable', 'GamepadButton', 'Menu', 'MenuGroup', 'MenuItem',
  'MenuSeparator', 'ModalRoot', 'NavEntryPositionPreferences', 'Navigation', 'PanelSection', 'PanelSectionRow',
  'ProgressBar', 'Router', 'Spinner', 'Tabs', 'TextField', 'afterPatch', 'appDetailsClasses', 'appDetailsHeaderClasses',
  'basicAppDetailsSectionStylerClasses', 'createReactTreePatcher', 'findInReactTree', 'findSP', 'gamepadDialogClasses', 'gamepadTabbedPageClasses',
  'getGamepadNavigationTrees', 'playSectionClasses', 'quickAccessControlsClasses', 'showContextMenu', 'showModal', 'staticClasses',
];

/** The names that are missing (undefined or null) in what the library exports. */
export function missingExports(source: Record<string, unknown> | null | undefined, names: string[] = DECKY_UI_NAMES): string[] {
  return names.filter((name) => source == null || source[name] === undefined || source[name] === null);
}

/** One line for the report, or '' when nothing is missing. */
export function missingExportsLine(missing: string[]): string {
  return missing.length ? `[GameDeck] exports @decky/ui absents (client Steam mis à jour ?) : ${missing.slice(0, 40).join(', ')}` : '';
}

/** What GameDeck finds of Steam's insides through the library it is built with
 * (`@decky/ui`'s static tables of class names and its patch helpers), for the report's `steam_internals` beside the
 * searches of `ui/steamInternals` — empty on the new client until then, because GameDeck reaches Steam that static way.
 * A table of class names counts as found when it holds at least one name; anything else when it is defined. */
export function staticLookups(source: Record<string, unknown> | null | undefined, names: string[] = DECKY_UI_NAMES): Record<string, { via: 'export' | 'none'; ms: number }> {
  const out: Record<string, { via: 'export' | 'none'; ms: number }> = {};
  for (const name of names) {
    let value: unknown;
    try { value = source == null ? undefined : source[name]; } catch { value = undefined; }
    let found = value !== undefined && value !== null;
    if (found && /Classes$/.test(name)) {
      try { found = typeof value === 'object' && Object.keys(value as object).length > 0; } catch { found = false; }
    }
    out['static:' + name] = { via: found ? 'export' : 'none', ms: 0 };
  }
  return out;
}
