/** B in a rubric's content brings the focus
 * back to that rubric's line in the rail, as in Steam's settings and the console's hub; B in the rail leaves the Catalogue.
 * Only on a rubric's own page (StoreShell's `railBack`): a game's page or a client's profile opened inside it keeps its own B
 * (back where the player was). When the line cannot take the focus, B leaves as before. Pure: a test runs it as it is. */
export function railBackOf(sidebar: () => Element | null | undefined, onBack: (() => void) | undefined, focus: (el: HTMLElement | null) => boolean) {
  return () => {
    const line = (sidebar()?.querySelector('[aria-current="page"]') as HTMLElement | null) || null;
    if (!(line && focus(line))) onBack?.();
  };
}
