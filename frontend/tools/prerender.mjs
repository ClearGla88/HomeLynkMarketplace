
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { renderPublicPages } from "../.prerender/prerender.js";
const dist=new URL("../dist/",import.meta.url);
const template=await readFile(new URL("index.html",dist),"utf8");
const escape=s=>s.replaceAll("&","&amp;").replaceAll('"',"&quot;").replaceAll("<","&lt;").replaceAll(">","&gt;");
if(!template.includes('<div id="root"></div>')) throw Error("Unexpected HTML template");
for(const page of renderPublicPages()){
  if(!page.html.includes("<h1")) throw Error("Missing prerender headline "+page.path);
  const html=template.replace('<div id="root"></div>',()=>'<div id="root">'+page.html+'</div>')
    .replace(/<title>[\s\S]*?<\/title>/,()=>'<title>'+escape(page.title)+'</title>')
    .replace(/<meta\s+name="description"\s+content="[^"]*"\s*\/?>/,()=>'<meta name="description" content="'+escape(page.description)+'">')
    .replace(/<noscript>[\s\S]*?<\/noscript>/,()=>'<noscript><p>Interactive tools require JavaScript.</p></noscript>');
  const dir=new URL(page.path.replace(/^\//,"").replace(/\/?$/,"/") || "./",dist);
  const dest=page.path==="/"?dist:dir;
  await mkdir(dest,{recursive:true}); await writeFile(new URL("index.html",dest),html);
  console.log("Prerendered",page.path);
}
