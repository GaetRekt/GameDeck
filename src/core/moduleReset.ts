/** Decky reloads GameDeck by importing `index.js?t=…` anew, and the browser
 * never forgets a module it imported (the module map of the window keeps each one, with its chunk imported from a blob):
 * every top-level variable of the previous instance stays reachable for the life of Steam. Nothing can release that
 * module; what it holds can be emptied. A module whose state can grow (the catalogue, the sheets' metadata, the traces)
 * registers here how to empty it, and the plugin's onDismount calls `resetModuleState` after its handles.
 * Measured on a console over five reloads, each after a forced collection. */
const resets: Array<() => void> = [];
export function onModuleReset(reset: () => void) { resets.push(reset); }
export function resetModuleState() {
  for (const reset of resets.splice(0)) { try { reset(); } catch { /* a reset never stops the others */ } }
}
