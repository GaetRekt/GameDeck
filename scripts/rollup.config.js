import deckyPlugin from "@decky/rollup";
import { transform } from "esbuild";

// The bundle is loaded by Steam's interface at every start and stays in its memory during games. Comments and layout
// whitespace are removed (1.77 MB → 1.3 MB); nothing is renamed or rewritten, and lines stay short so that a position
// in an error report still means something. Rollup chains the source map.
// Removing comments removes the notices third-party code carried in its own: they are stated here, kept by the
// compaction (a `/*!` comment), and in full in THIRD_PARTY_NOTICES.md, shipped with the plugin.
const notices = `/*! GameDeck interface. Third-party code in this file — full notices: THIRD_PARTY_NOTICES.md
 * qrcode-generator 1.4.4 — Copyright (c) 2009 Kazuhiko Arase — MIT license, http://www.opensource.org/licenses/mit-license.php
 *   The word 'QR Code' is registered trademark of DENSO WAVE INCORPORATED.
 * react-icons — Copyright 2018 kamijin_fanta — MIT license. Icons: Font Awesome Free 5 — Fonticons, Inc. — CC BY 4.0.
 * @decky/api — SteamDeckHomebrew Team — LGPL-2.1, https://github.com/SteamDeckHomebrew/loader-api
 */`;
const compact = {
  name: "gamedeck-compact",
  // The notices go where third-party code is (the entry): a chunk of GameDeck's own screens holds none of it. A module of a
  // package the chunk names but whose code went to the entry (nothing of it rendered here) does not count.
  async renderChunk(code, chunk) {
    const thirdParty = Object.entries(chunk.modules || {}).some(([id, m]) => id.includes("/node_modules/") && m.renderedLength > 0);
    const out = await transform(code, { minifyWhitespace: true, lineLimit: 200, sourcemap: true, charset: "utf8", banner: thirdParty ? notices : "" });
    return { code: out.code, map: out.map };
  },
};

// The screens (src/app.tsx and what only they use: the Catalogue, the library, Settings and
// their dialogs) are a chunk of their own, loaded the first time one opens (src/lazyApp.tsx) instead of with Steam.
// Decky loads the entry as `dist/index.js?t=<time>`: a chunk importing "./index.js" by its URL would load a SECOND copy of
// the entry (its own state, never started by Decky). So a chunk is fetched as text, every "./index.js" in it pointed at
// the entry's own URL (query included: the very instance Decky started), and imported from a blob — a new instance at
// each load of the plugin, never one kept from its previous load. That loader is written in place of rollup's
// `import(…)` of a chunk, in the entry only; a chunk imports nothing but the entry.
const LOADER = '((s,b)=>fetch(new URL(s,b)).then((r)=>{if(!r.ok)throw new Error("GameDeck chunk "+s+": "+r.status);return r.text()})'
  + '.then((t)=>{const m=new URL(s,b).href,u=URL.createObjectURL(new Blob([t.split(\'"./index.js"\').join(JSON.stringify(b))'
  + '.replace(/sourceMappingURL=(\\S+)/,(x,f)=>"sourceMappingURL="+new URL(f,m).href)],{type:"text/javascript"}));'
  + 'return import(u).finally(()=>URL.revokeObjectURL(u))}))(';
const lazyChunks = {
  name: "gamedeck-lazy-chunks",
  renderDynamicImport({ chunk, targetChunk }) {
    if (!targetChunk || targetChunk.isEntry) return null;   // the entry itself: "./index.js", pointed at it by the loader
    if (!chunk.isEntry) this.error(`${chunk.fileName} loads ${targetChunk.fileName}: only the entry loads a chunk`);
    return { left: LOADER, right: ",import.meta.url)" };
  },
};

const config = deckyPlugin({ plugins: [compact, lazyChunks], preserveEntrySignatures: "allow-extension" });
config.output.exports = "named";   // Decky reads `default`; the other exports are the chunk's bindings in the entry
// The chunks import the entry's bindings by their own names (`import{tr,gx}from"./index.js"`), not by a letter each side
// renames (`a as tr` in the chunk, `tr as a` in the entry): about 2 KB less in each file, the code itself unchanged.
config.output.minifyInternalExports = false;
export default config;
