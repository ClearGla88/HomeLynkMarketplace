
import config from "../generated/motion.json";

// Page-scoped lifetime; React StrictMode, navigation and preference changes clean up.
export function mountMotion(root) {
  if (!root) return () => {};
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const desktop = matchMedia("(min-width: 1024px) and (hover: hover) and (pointer: fine)");
  let stop = () => {};
  function start() {
    stop();
    if (reduced.matches) { stop = () => {}; return; }
    let alive = true, frame = 0, observer, advancedCleanup;
    const controller = new AbortController();
    const signal = controller.signal;
    const add = (el, event, fn, options = {}) => el.addEventListener(event, fn, {...options, signal});
    const reveals = [...root.querySelectorAll("[data-native-reveal]")];
    if (!CSS.supports("animation-timeline: view()") && "IntersectionObserver" in window) {
      observer = new IntersectionObserver(entries => {
        for (const e of entries) if (e.isIntersecting) {
          e.target.classList.add("hl-entered"); observer.unobserve(e.target);
        }
      }, { threshold: .12 });
      reveals.forEach(el => observer.observe(el));
    }
    const magnets = [...root.querySelectorAll("[data-magnetic]")];
    let cursor;
    if (desktop.matches) {
      cursor = document.createElement("span");
      cursor.className = "hl-cursor"; cursor.setAttribute("aria-hidden","true"); document.body.append(cursor);
      add(root, "pointermove", e => {
        if (e.pointerType !== "mouse") return;
        cancelAnimationFrame(frame);
        const x = e.clientX, y = e.clientY, target = e.target.closest?.("[data-magnetic]");
        frame = requestAnimationFrame(() => {
          cursor.style.transform = "translate3d(" + (x-9) + "px," + (y-9) + "px,0)";
          cursor.style.opacity = target ? ".75" : "0";
          if (!target || target.matches(":focus-visible")) return;
          const r = target.getBoundingClientRect();
          target.style.setProperty("--hl-x", Math.round((x-r.left-r.width/2)*.08)+"px");
          target.style.setProperty("--hl-y", Math.round((y-r.top-r.height/2)*.08)+"px");
        });
      }, {passive:true});
      const reset = el => { el.style.removeProperty("--hl-x"); el.style.removeProperty("--hl-y"); };
      magnets.forEach(el => {
        add(el,"pointerleave",()=>{cancelAnimationFrame(frame); reset(el); cursor.style.opacity="0";});
        add(el,"focus",()=>reset(el));
      });
      add(root,"pointerleave",()=>{cancelAnimationFrame(frame); cursor.style.opacity="0"; magnets.forEach(reset);});
    }
    // Opt-in advanced layer: local bundle, never a CDN dependency. Load after paint.
    const load = async () => {
      if (!alive || !config.enabled || !desktop.matches || navigator.connection?.saveData || document.hidden || window.scrollY > 32 || location.hash) return;
      try {
        const path = import.meta.env.BASE_URL + "motion/advanced.js";
        const mod = await import(/* @vite-ignore */ path);
        if (alive && !reduced.matches && window.scrollY <= 32 && !location.hash) advancedCleanup = mod.mountAdvanced(root);
      } catch (error) { console.warn("Optional motion unavailable", error); }
    };
    const timer = setTimeout(load, 1200);
    stop = () => {
      alive = false; clearTimeout(timer); controller.abort(); cancelAnimationFrame(frame);
      observer?.disconnect(); advancedCleanup?.(); cursor?.remove();
      reveals.forEach(el => el.classList.remove("hl-entered"));
      magnets.forEach(el => {el.style.removeProperty("--hl-x");el.style.removeProperty("--hl-y");});
    };
  }
  start();
  reduced.addEventListener("change", start); desktop.addEventListener("change", start);
  return () => { reduced.removeEventListener("change",start); desktop.removeEventListener("change",start); stop(); };
}
