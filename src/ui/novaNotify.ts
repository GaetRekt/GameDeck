/** The path the console's shared charter imports the console's one queue of notifications from (ui/console.tsx:
 * `./novaNotify`, as in ConsoleDeck, NovaHome and MediaDeck). GameDeck's copy lives in core/novaNotify.ts, the same file as
 * theirs (ConsoleDeck's test_shared_modules compares it). */
export * from '../core/novaNotify';
