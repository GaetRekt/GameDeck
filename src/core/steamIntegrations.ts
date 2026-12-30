/** What GameDeck adds to Steam's own pages — each follows its setting live — and one switch above them all.
 *
 * Each integration had its switch; in a conflict with another plugin one had to guess which. « Intégrations dans
 * Steam » cuts them all at once, without a reload, and leaves each one's own setting as it was: switched back on,
 * those that were on come back, those that were off stay off. */
export type SteamIntegration = [key: string, enabled: (settings: any) => boolean, apply: () => { remove: () => void } | null | undefined | void];

export const integrationsCut = (s: any) => s?.steam_integrations === false;

export function integrationSync(list: SteamIntegration[], report: (step: 'init' | 'remove', key: string, error: unknown) => void = () => {}) {
  const active = new Map<string, { remove: () => void }>();
  return {
    sync(settings: any) {
      if (!settings || typeof settings !== 'object') return;
      const cut = integrationsCut(settings);
      for (const [key, enabled, apply] of list) {
        const on = !cut && enabled(settings), current = active.get(key);
        if (on && !current) {
          try { const handle = apply(); if (handle) active.set(key, handle); } catch (error) { report('init', key, error); }
        } else if (!on && current) {
          active.delete(key);
          try { current.remove(); } catch (error) { report('remove', key, error); }
        }
      }
    },
    stop() {
      for (const handle of Array.from(active.values()).reverse()) { try { handle.remove(); } catch {} }
      active.clear();
    },
    active: () => Array.from(active.keys()),
  };
}
