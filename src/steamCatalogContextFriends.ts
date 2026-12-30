export type FriendActivity = { inGame: number | null; recent: number | null; ever: number | null };

export function parseFriendGameplayInfo(raw: any): FriendActivity {
  const info: any = raw?.body || raw?.result || raw?.response || raw;
  const count = (snake: string, camel: string) => Array.isArray(info?.[snake]) ? info[snake].length : Array.isArray(info?.[camel]) ? info[camel].length : null;
  return { inGame: count('in_game', 'inGame'), recent: count('played_recently', 'playedRecently'), ever: count('played_ever', 'playedEver') };
}

export async function loadFriendActivity(aid: number, apps: any, player: any): Promise<{ friends: number | null; activity: FriendActivity }> {
  // A Steam API that throws at once (instead of rejecting) must not cancel the other one.
  const fallbackPromise = typeof apps?.GetFriendsWhoPlay === 'function' ? (async () => apps.GetFriendsWhoPlay(aid))() : Promise.reject(new Error('Friends API unavailable'));
  const gameplayPromise = typeof player?.GetFriendsGameplayInfo === 'function'
    ? (async () => {
        try { return await player.GetFriendsGameplayInfo({ appid: aid, include_family_licenses: true }); }
        catch { try { return await player.GetFriendsGameplayInfo(aid); } catch { return null; } }
      })()
    : Promise.resolve(null);
  const [fallbackR, gameplayR] = await Promise.allSettled([fallbackPromise, gameplayPromise]);
  const activity = parseFriendGameplayInfo(gameplayR.status === 'fulfilled' ? gameplayR.value : null);
  const fallback = fallbackR.status === 'fulfilled' && Array.isArray(fallbackR.value) ? fallbackR.value.length : null;
  return { friends: fallback ?? activity.ever ?? activity.recent ?? activity.inGame, activity };
}
