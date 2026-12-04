
import { build } from "esbuild";
import { mkdir, writeFile, stat } from "node:fs/promises";
import { gzipSync } from "node:zlib";
import { readFile } from "node:fs/promises";
const dest = new URL("../public/motion/",import.meta.url);
await mkdir(dest,{recursive:true});
const outfile = new URL("advanced.js",dest);
await build({entryPoints:[new URL("advanced-motion.js",import.meta.url).pathname],outfile:outfile.pathname,
  bundle:true,minify:true,format:"esm",platform:"browser",target:"es2020",legalComments:"eof"});
const raw=await readFile(outfile);
console.log({bytes:raw.length,gzipBytes:gzipSync(raw).length});
await writeFile(new URL("../src/generated/motion.json",import.meta.url),JSON.stringify({enabled:true})+"\n");
