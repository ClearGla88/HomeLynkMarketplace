
import sharp from "sharp";
import { mkdir, readdir, readFile, writeFile, stat } from "node:fs/promises";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
import path from "node:path";
const source=fileURLToPath(new URL("../photo-originals/",import.meta.url));
const out=fileURLToPath(new URL("../public/photos/",import.meta.url));
await mkdir(source,{recursive:true}); await mkdir(out,{recursive:true});
const slots=["home-hero","budget-hero","financing-hero","pm-hero","trades-hero","suppliers-hero","kitchen-feature","category-kitchens","category-bathrooms","category-basements","category-decks","contractor-hands","trade-electrical","trade-plumbing","trade-framing","product-cabinets","product-countertops","product-appliances"];
const names=await readdir(source);const manifest={},audit=[];
for(const slot of slots){
  const candidates=names.filter(n=>n.replace(/\.[^.]+$/,"")===slot && /\.(jpe?g|png|webp|avif|tiff?)$/i.test(n));
  if(candidates.length>1) throw Error("Multiple originals for "+slot);
  if(!candidates.length){audit.push({slot,status:"missing"});continue;}
  const file=path.join(source,candidates[0]), input=await readFile(file), meta=await sharp(input).metadata();
  const rotated=[5,6,7,8].includes(meta.orientation);
  const width=rotated?meta.height:meta.width,height=rotated?meta.width:meta.height;
  const hero=slot.endsWith("-hero"), cap=hero?3840:1920;
  const targets=hero?[480,768,960,1280,1600,1920,2560,3840]:[320,480,640,960,1280,1600,1920];
  const widths=[...new Set([...targets.filter(w=>w<=width),Math.min(width,cap)])].sort((a,b)=>a-b);
  const hash=createHash("sha256").update(input).update("hl-v1").digest("hex").slice(0,12);
  const variants=[];
  for(const target of widths){
    // Resize before mild luminance sharpening; never enlarge. Metadata removed by default.
    const p=sharp(input).rotate().resize({width:target,withoutEnlargement:true,kernel:"lanczos3"}).flatten({background:"#1a1a1a"}).sharpen({sigma:.65});
    const files={},bytes={};let dimensions;
    for(const [ext,encode] of [["avif",q=>q.avif({quality:75,effort:5})],["webp",q=>q.webp({quality:80})],["jpg",q=>q.jpeg({quality:82,mozjpeg:true})]]){
      const name=slot+"-"+hash+"-"+target+"."+ext;
      const info=await encode(p.clone()).toFile(path.join(out,name));files[ext]=name;bytes[ext]=info.size;dimensions=info;
    }
    variants.push({width:dimensions.width,height:dimensions.height,files,bytes});
  }
  const tiny=await sharp(input).rotate().resize({width:24,withoutEnlargement:true}).flatten({background:"#1a1a1a"}).blur(.6).jpeg({quality:40}).toBuffer();
  manifest[slot]={width,height,variants,lqip:"data:image/jpeg;base64,"+tiny.toString("base64")};
  audit.push({slot,format:meta.format,width,height,bytes:input.length,threeXPotential:width>=(hero?3840:1920),variants});
}
await writeFile(new URL("../src/generated/photos.json",import.meta.url),JSON.stringify(manifest,null,2)+"\n");
await writeFile(new URL("image-audit.json",import.meta.url),JSON.stringify(audit,null,2)+"\n");
console.table(audit.map(({variants,...rest})=>rest));
