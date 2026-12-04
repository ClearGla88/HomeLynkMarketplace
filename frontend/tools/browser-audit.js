
// Paste into DevTools on each public route, after scrolling to load lazy images.
// Selected encoded widths can be cross-checked against generated photos.json.
(async()=>{
 const rows=[];
 for(const img of document.images){
  const r=img.getBoundingClientRect(),url=img.currentSrc||img.src;
  if(!url||img.getAttribute("aria-hidden")==="true") continue;
  let width=null,height=null,bytes=null,format=null;
  try{const response=await fetch(url);if(!response.ok)throw Error(response.status);
    const blob=await response.blob();bytes=blob.size;format=blob.type;
    const bitmap=await createImageBitmap(blob);width=bitmap.width;height=bitmap.height;bitmap.close();
  }catch{}
  const scale=width&&height?Math.max(r.width/width,r.height/height):null;
  rows.push({slot:img.closest("[data-slot]")?.dataset.slot||"",url,format,width,height,bytes,displayWidth:Math.round(r.width),
    displayHeight:Math.round(r.height),dpr:devicePixelRatio,upscaled:scale===null?"unknown":scale>1,
    underDPR:scale===null?"unknown":scale*devicePixelRatio>1,oversized:scale===null?"unknown":scale*devicePixelRatio<.5});
 }
 console.table(rows);
})();
