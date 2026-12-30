#!/usr/bin/env node
// Stamp the built bundle with the hash of the frontend sources it was built from.
// A dist/ whose stamp no longer matches src/ is a stale bundle and is refused before a release.
const fs=require('fs'),path=require('path'),crypto=require('crypto');
const root=path.resolve(__dirname,'..');
function walk(d,out){for(const e of fs.readdirSync(d,{withFileTypes:true})){const p=path.join(d,e.name);if(e.isDirectory())walk(p,out);else if(/\.(ts|tsx)$/.test(e.name))out.push(p);}return out;}
const files=walk(path.join(root,'src'),[]).map(p=>path.relative(root,p).split(path.sep).join('/')).sort();
const h=crypto.createHash('sha256');
for(const f of files){h.update(f+'\0');h.update(fs.readFileSync(path.join(root,f)));h.update('\0');}
fs.writeFileSync(path.join(root,'dist','SOURCE_SHA256'),h.digest('hex')+'\n');
console.log('stamped dist/SOURCE_SHA256 ('+files.length+' sources)');
