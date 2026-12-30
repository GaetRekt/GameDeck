import { rpcWithTimeout } from './rpc';
import { sanitizeFrontendError } from './frontendError';
import { tr } from './i18n';

async function waitSteamApp(appId: number) {
  const store = (window as any).appStore;
  for (let i = 0; i < 50; i++) {
    try {
      if (store?.GetAppOverviewByAppID?.(appId)) return true;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  return false;
}

function quoteSteamExe(path: string) {
  const raw = String(path || '').replace(/^"|"$/g, '');
  return `"${raw.replace(/"/g, '\\"')}"`;
}

function normalizeSteamPath(value: any) {
  const text = String(value || '').trim();
  return text.length >= 2 && text.startsWith('"') && text.endsWith('"') ? text.slice(1, -1).replace(/\\"/g, '"') : text;
}

export async function readSteamShortcut(appId: number) {
  const apps = (window as any).SteamClient?.Apps;
  if (!apps?.RegisterForAppDetails) return null;
  return await new Promise<any>((resolve) => {
    let done = false;
    let subscription: any;
    let timer: any;
    const finish = (details: any = null) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      try { subscription?.unregister?.(); } catch {}
      resolve(details);
    };
    try {
      const registered = apps.RegisterForAppDetails(appId, (details: any) => finish(details));
      subscription = registered;
      if (done) {
        try { subscription?.unregister?.(); } catch {}
      }
    } catch {
      return finish(null);
    }
    if (!done) timer = setTimeout(() => finish(null), 1500);
  });
}

export async function syncSteamShortcut(game: any) {
  const apps = (window as any).SteamClient?.Apps;
  if (!apps?.AddShortcut) return { ok: false, error: tr('SteamClient.Apps indisponible','SteamClient.Apps unavailable') };
  let payload: any;
  try {
    payload = await rpcWithTimeout('get_steam_shortcut_payload', [game.id], 15000);
  } catch (error: any) {
    return { ok: false, error: sanitizeFrontendError(error?.message || error || tr('Steam ne répond pas','Steam is not answering')), rpc_error: true };
  }
  if (!payload?.ok) return payload;
  let appId = Number(game.steam_appid || payload.steam_appid || 0);
  const store = (window as any).appStore;
  if (appId && store?.GetAppOverviewByAppID) {
    try {
      if (!store.GetAppOverviewByAppID(appId)) {
        await rpcWithTimeout('clear_steam_appid', [game.id], 10000);
        appId = 0;
      }
    } catch {}
  }
  if (!appId) {
    appId = Number(await apps.AddShortcut(payload.title, quoteSteamExe(payload.launcher), '', ''));
    if (!appId) return { ok: false, error: tr('Steam n’a pas créé le raccourci','Steam did not create the shortcut') };
    await waitSteamApp(appId);
    await rpcWithTimeout('set_steam_appid', [game.id, appId], 10000);
  }
  try {
    apps.SetShortcutName?.(appId, payload.title);
    apps.SetShortcutExe?.(appId, quoteSteamExe(payload.launcher));
    apps.SetShortcutStartDir?.(appId, payload.start_dir);
    // Never reset the user's Steam launch options (mangohud/gamemoderun/gamescope/env
    // %command%…): new shortcuts are created with empty options by AddShortcut already.
    if (payload.icon) apps.SetShortcutIcon?.(appId, payload.icon);
  } catch (error: any) {
    return { ok: false, error: sanitizeFrontendError(error), app_id: appId };
  }
  const confirmed = await readSteamShortcut(appId);
  if (confirmed) {
    const exeOk = normalizeSteamPath(confirmed.strShortcutExe) === normalizeSteamPath(payload.launcher);
    const dirOk = normalizeSteamPath(confirmed.strShortcutStartDir) === normalizeSteamPath(payload.start_dir || '');
    if (!exeOk || !dirOk) {
      return {
        ok: false,
        app_id: appId,
        retryable: true,
        error: tr(`Steam n’a pas confirmé le raccourci (programme ${exeOk ? 'confirmé' : 'non confirmé'}, dossier ${dirOk ? 'confirmé' : 'non confirmé'}). Recharger Steam et le Catalogue puis réessayer.`,`Steam did not confirm the shortcut (program ${exeOk ? 'confirmed' : 'not confirmed'}, folder ${dirOk ? 'confirmed' : 'not confirmed'}). Reload Steam and the Catalog, then try again.`),
      };
    }
  }
  return { ok: true, app_id: appId };
}
