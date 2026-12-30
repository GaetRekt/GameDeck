import { registerTelemetrySource } from './frontendTelemetry';

/**
 * Steam's own objects GameDeck reads. None of them is documented: a Steam update can rename or drop one, and the
 * integration that used it then failed in silence. Looked at once when GameDeck opens; what is missing is named in
 * the diagnostic report, next to the `@decky/ui` exports. Nothing is called: only
 * whether the name is still there, and whether it is still a function where one is expected.
 */
export const STEAM_GLOBALS: [path: string, use: string, kind: 'function' | 'value'][] = [
  ['SteamClient.Apps.AddShortcut', 'raccourcis', 'function'],
  ['SteamClient.Apps.RemoveShortcut', 'raccourcis', 'function'],
  ['SteamClient.Apps.SetShortcutName', 'raccourcis', 'function'],
  ['SteamClient.Apps.SetShortcutExe', 'raccourcis', 'function'],
  ['SteamClient.Apps.SetShortcutStartDir', 'raccourcis', 'function'],
  ['SteamClient.Apps.SetShortcutLaunchOptions', 'raccourcis', 'function'],
  ['SteamClient.Apps.SetShortcutIcon', 'raccourcis', 'function'],
  ['SteamClient.Apps.SetCustomArtworkForApp', 'images', 'function'],
  ['SteamClient.Apps.ClearCustomArtworkForApp', 'images', 'function'],
  ['SteamClient.Apps.RegisterForAppDetails', 'fiche du jeu', 'function'],
  ['SteamClient.Apps.RunGame', 'lancement', 'function'],
  // `Apps.GetAvailableCompatTools` is not watched: absent from the Steam of a console since at least,
  // and no longer needed — the tool is set by name and confirmed through the app details.
  ['SteamClient.Apps.SpecifyCompatTool', 'outil Proton d’un raccourci direct', 'function'],
  ['SteamClient.Apps.ShowControllerConfigurator', 'manette', 'function'],
  ['SteamClient.GameSessions.RegisterForAppLifetimeNotifications', 'jeu en cours', 'function'],
  ['SteamClient.Settings.GetCurrentLanguage', 'langue', 'function'],
  ['SteamClient.Input.RegisterForControllerInputMessages', 'manette', 'function'],
  ['SteamUIStore.RunningApps', 'jeu en cours', 'value'],
  ['SteamUIStore.m_GamepadNavigationManager', 'navigation à la manette', 'value'],
  ['appStore.GetAppOverviewByAppID', 'bibliothèque', 'function'],
  ['appStore.m_mapApps', 'bibliothèque', 'value'],
  ['appDetailsStore.GetAppDetails', 'fiche du jeu', 'function'],
  ['collectionStore.GetCollection', 'collections', 'function'],
  ['g_PopupManager.AddPopupCreatedCallback', 'fenêtres de Steam', 'function'],
  ['g_PopupManager.m_mapPopups', 'fenêtres de Steam', 'value'],
];

/** The names that are no longer there, or no longer what GameDeck expects. */
export function missingSteamGlobals(scope: any, names = STEAM_GLOBALS): string[] {
  const gone: string[] = [];
  for (const [path, , kind] of names) {
    let value: any = scope;
    try { for (const part of path.split('.')) value = value == null ? undefined : value[part]; } catch { value = undefined; }
    if (value == null || (kind === 'function' && typeof value !== 'function')) gone.push(path);
  }
  return gone;
}

let missing: string[] | null = null;

export function steamGlobalsStatus(): { checked: number; missing: string[] } {
  if (missing === null) {
    try { missing = missingSteamGlobals(globalThis); } catch { missing = []; }
    if (missing.length) console.warn('[GameDeck] Objets de Steam introuvables (mise à jour de Steam ?) : ' + missing.join(', '));
  }
  return { checked: STEAM_GLOBALS.length, missing };
}

export function watchSteamGlobals(): void {
  registerTelemetrySource('steam_globals', steamGlobalsStatus);
  steamGlobalsStatus();
}
