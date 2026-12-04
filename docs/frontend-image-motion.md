
# Image and motion upgrade — review before release

Baseline main: 1d6649c2992d306de3ccbc7ac06407ae1f4a7640. React 18.3.1 / Vite 6.4.6 / Router 6.30.6.
Both photo directories contain only .gitkeep; all 18 named slots referenced by the shared Photo component are missing originals. No real image pixel quality, file sizes, dimensions or browser render measurements are available. Existing fallback is CSS art; logo and icons are SVG. Budget supplier logos are dynamic and require representative live data. The checked-in compiled root assets are not rebuilt by this change.

## Pipeline
From frontend:
```sh
npm ci
npm --prefix tools install
# Copy licensed, approved originals to photo-originals/<slot>.jpg (or PNG/WebP/AVIF/TIFF).
npm --prefix tools run photos
# Optional desktop GSAP/Lenis layer (default off):
npm --prefix tools run motion
npm run build
npm run preview
```
Commit generated manifest + matching hashed images as one atomic change, and the optional bundle + motion.json together. Keep originals private. Review supplier upload handling separately. Tool dependencies are pinned; generate/review/commit tools/package-lock.json before using npm ci for the toolchain. Do not deploy unreviewed artifacts. No paid services. Image sizes attributes are approximate and must be validated at actual breakpoints; use browser-audit.js across routes at DPR 1/2/3. Art direction for tall mobile heroes may need alternate crops. Review existing alt descriptions against actual licensed photos, use empty alt for redundant category images, and avoid describing placeholders as actual photographs. Missing originals produce no image requests.

## Gates
- Run normal npm ci/build and backend deployment tests; test Router migration, role redirects, auth, hash navigation, forms, browser back/forward, base path hosting and deep links.
- Run image generator on real originals; confirm output files and no 404s. Inspect sharpness at 100% and compare AVIF/WebP/JPEG with JPEG fallback; confirm image crop, no artificial enlargement, metadata removal, and high priority for hero.
- Lighthouse mobile/desktop 3 cold runs each, median >=90; LCP <2.5 s, CLS <0.1; assess real INP at p75 <200 ms (Lighthouse TBT is a proxy, not INP). WebPageTest mobile slow 4G, 3 runs; inspect waterfalls and filmstrip.
- Real devices: iOS Safari, Android Chrome, desktop Firefox/Chrome; 320/390/768/1024/1440 widths; DPR 1/2/3. Keyboard tab, skip link, focus, screen reader, reduced motion toggled live, touch, no JS, browser API unsupported, network failure. Verify no clipped content or contrast regressions. Check pinned feature remains within parent and no CLS; disable if failing.
- Check bundle gzip sizes from script; no advanced chunk in initial bundle. Target optional <=65 KiB gzip, measure rather than assume. Check main-thread and GPU frame budget ~16.7ms at 60Hz. Lenis optional, default native scrolling; no WebGL.
- SEO: existing SPA has empty root; noscript summary is only a partial fallback, not full prerender. An opt-in static prerender tool is supplied below for six public routes; it needs execution and hosting verification. Canonical URLs, sitemap, no-JS form submission, and backend route-aware delivery remain release gates. No claim of complete SEO parity. Never include authenticated content in static snapshots.
- Validate generated GitHub Pages output separately from Vite source; preserve deployment setup. No production publish, merge, billing, backend, or secrets changes in this PR.

## Estimated costs
GSAP core ~25–30 KiB gzip, ScrollTrigger ~15–20, Lenis ~5–10; actual optional bundle size printed by build. Sharp/esbuild are build-only. Existing CSS art functions as placeholder; tiny embedded JPEG for non-hero images. Native CSS and IntersectionObserver baseline use no extra runtime dependency. Page view transitions are enabled for shared buttons/nav/footer via React Router data router; sample selection uses document.startViewTransition with synchronous state commit. Other direct links do not opt in. No custom cursor replacement, only supplemental pointer decoration. Native reveal and advanced stagger operate on distinct elements.

## Optional static-host prerender
After npm run build (with the same VITE_BASE_PATH for both builds):
```sh
npx vite build --ssr src/prerender.jsx --outDir .prerender --emptyOutDir
node tools/prerender.mjs
```
Produces dist/index.html and route-specific index.html files with anonymous public copy and metadata. React createRoot replaces the static markup; interactive forms are not exposed as uncontrolled HTML forms. Static hosting must serve the correct route files (test direct URLs with/without trailing slash); FastAPI SPA fallback must be separately adapted if it does not serve them. Do not deploy until test passes. This is not a hydration or SSR server migration.
