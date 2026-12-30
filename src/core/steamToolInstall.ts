/**
 * Opens Steam's own installation window for one of its tools (« Proton 10.0 »): the player confirms there, as for any
 * game of the library. GameDeck installs nothing itself. Read on a console: Steam's interface
 * knows the tool under AppID 3658110 and offers both `Installs.OpenInstallWizard` and `URL.ExecuteSteamURL`.
 */
export function openToolInstall(appid: number, win: any = window): boolean {
  if (!Number.isInteger(appid) || appid <= 0 || appid >= 0x80000000) return false;
  const client = win?.SteamClient;
  try {
    if (typeof client?.Installs?.OpenInstallWizard === 'function') { client.Installs.OpenInstallWizard([appid]); return true; }
  } catch {}
  try {
    if (typeof client?.URL?.ExecuteSteamURL === 'function') { client.URL.ExecuteSteamURL(`steam://install/${appid}`); return true; }
  } catch {}
  return false;
}
