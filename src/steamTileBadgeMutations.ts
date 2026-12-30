/** Skip unrelated Steam animations/React commits. A badge only needs a rescan when
 * a tile appears, its app id changes, or Steam removes GameDeck's badge node. */
export function tileBadgeMutationRelevant(records: ReadonlyArray<MutationRecord>, selector: string): boolean {
  const tile = (node: Node) => node.nodeType === 1 &&
    (Boolean((node as Element).matches?.(selector)) || Boolean((node as Element).querySelector?.(selector)));
  const badge = (node: Node) => node.nodeType === 1 &&
    (Boolean((node as Element).classList?.contains('gamedeck-tile-badge')) || Boolean((node as Element).querySelector?.('.gamedeck-tile-badge')));
  return records.some(r => r.type === 'attributes' || Array.from(r.addedNodes).some(tile) || Array.from(r.removedNodes).some(badge));
}
