/** Back from `game:<id>` focuses that row; when the game was removed, its next (else previous) neighbour. */
export function libraryReturnId(from: string, ids: string[], previous: string[]): string {
  const id = from.startsWith('game:') ? from.slice(5) : '';
  if (!id || ids.includes(id)) return id;
  const at = previous.indexOf(id), present = (x: string) => ids.includes(x);
  return at < 0 ? '' : previous.slice(at + 1).find(present) || previous.slice(0, at).reverse().find(present) || '';
}

/** Keeps one resolved target per Back origin: later renders no longer know the removed row. */
export function createLibraryReturn() {
  let order: string[] = [], last = { from: '', id: '' };
  return (from: string, ids: string[]) => {
    const id = from === last.from && ids.includes(last.id) ? last.id : libraryReturnId(from, ids, order);
    last = { from, id }; if (ids.length) order = ids;
    return id;
  };
}
