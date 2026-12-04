
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
gsap.registerPlugin(ScrollTrigger);

// Optional desktop effects; no animation of primary headline, form or nav.
export function mountAdvanced(root) {
  const hero = root.querySelector("[data-motion-hero]");
  const image = hero?.querySelector("[data-motion-photo] picture");
  const pin = root.querySelector("[data-motion-pin]");
  const section = pin?.parentElement;
  const active = new Set();
  const ctx = gsap.context(() => {
    if (image) gsap.to(image, {yPercent: 4, scale: 1.08, ease:"none",
      scrollTrigger:{trigger:hero,start:"top top",end:"bottom top",scrub:true}});
    // Reserve only existing parent space: don't insert late pin spacing or change document height.
    if (pin && section && section.offsetHeight - pin.offsetHeight > 100) {
      ScrollTrigger.create({trigger:section,pin,start:"top 110px",end:()=>"+="+Math.max(0,section.offsetHeight-pin.offsetHeight-40),
        pinSpacing:false,invalidateOnRefresh:true});
    }
    root.querySelectorAll("[data-motion-stagger]").forEach(group => {
      ScrollTrigger.create({trigger:group,start:"top 90%",once:true,onEnter:()=>{
        const tween = gsap.fromTo([...group.children],{y:10,opacity:.82},{y:0,opacity:1,duration:.35,stagger:.06,clearProps:"transform,opacity"});
        active.add(tween);
      }});
    });
  },root);
  // Keep native touch/keyboard scrolling and don't intercept anchor navigation.
  const lenis = new Lenis({smoothWheel:true,syncTouch:false,anchors:false,autoRaf:false,
    prevent:node=>node.closest?.("form,dialog,[data-lenis-prevent]") != null});
  document.documentElement.classList.add("hl-lenis");
  const tick = seconds=>lenis.raf(seconds*1000);
  const update = ()=>ScrollTrigger.update();
  lenis.on("scroll",update); gsap.ticker.add(tick);
  return ()=>{gsap.ticker.remove(tick);lenis.off("scroll",update);lenis.destroy();active.forEach(t=>t.revert());ctx.revert();document.documentElement.classList.remove("hl-lenis");};
}
