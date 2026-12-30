/** Steam's wide picture of a game at its fixed address, '' without a Steam number. */
export function steamHero(appid: unknown) {
  const id=Number(appid);return Number.isSafeInteger(id)&&id>0&&id<0x80000000?`https://steamcdn-a.akamaihd.net/steam/apps/${id}/library_hero.jpg`:'';
}
