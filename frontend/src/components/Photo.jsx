import {
  Armchair,
  Bath,
  CookingPot,
  Droplets,
  Hammer,
  LampCeiling,
  PanelsTopLeft,
  Refrigerator,
  Trees,
  Zap,
} from "lucide-react";
import { useState } from "react";
import manifest from "../generated/photos.json";
import cx from "../lib/cx.js";
import styles from "./Photo.module.css";

/**
 * Slots are resolved from the generated manifest; absent originals never cause 404s.
 */
const SCENES = {
  "home-hero": { art: "facade" },
  "budget-hero": { art: "interior" },
  "financing-hero": { art: "warm" },
  "pm-hero": { art: "site" },
  "trades-hero": { art: "framing" },
  "suppliers-hero": { art: "lumber" },
  "kitchen-feature": { art: "kitchen", icon: LampCeiling },
  "category-kitchens": { art: "kitchen", icon: CookingPot },
  "category-bathrooms": { art: "bath", icon: Bath },
  "category-basements": { art: "basement", icon: Armchair },
  "category-decks": { art: "deck", icon: Trees },
  "contractor-hands": { art: "wood", icon: Hammer },
  "trade-electrical": { art: "electrical", icon: Zap },
  "trade-plumbing": { art: "plumbing", icon: Droplets },
  "trade-framing": { art: "framing", icon: Hammer },
  "product-cabinets": { art: "wood", icon: PanelsTopLeft },
  "product-countertops": { art: "stone", icon: PanelsTopLeft },
  "product-appliances": { art: "kitchen", icon: Refrigerator },
};


const BASE = import.meta.env.BASE_URL;
const url = (name) => BASE + "photos/" + name;
const sizesFor = (slot, eager) => eager ? "100vw"
  : slot.startsWith("category-") || slot.startsWith("trade-") ? "(max-width: 520px) 100vw, (max-width: 1080px) 50vw, 310px"
  : slot.startsWith("product-") ? "120px"
  : "(max-width: 980px) 100vw, 600px";

function PhotoImage({ entry, src, alt, eager, sizes, onError }) {
  const set = (format) => entry.variants.map(v => url(v.files[format]) + " " + v.width + "w").join(", ");
  const fallback = entry?.variants.find(v => v.width >= 960) || entry?.variants.at(-1);
  return (
    <picture className={styles.picture}>
      {entry && <source type="image/avif" srcSet={set("avif")} sizes={sizes} />}
      {entry && <source type="image/webp" srcSet={set("webp")} sizes={sizes} />}
      <img src={src || url(fallback.files.jpg)} srcSet={entry ? set("jpg") : undefined}
        sizes={entry ? sizes : undefined} width={fallback?.width} height={fallback?.height}
        alt={alt} loading={eager ? "eager" : "lazy"} fetchPriority={eager ? "high" : "low"}
        decoding={eager ? "auto" : "async"} className={styles.img} onError={onError} />
    </picture>
  );
}

function Slot({ slot, alt, className, children, eager, showIcon, src, sizes }) {
  const scene = SCENES[slot] || { art: "interior" };
  const entry = src ? null : manifest[slot];
  const [failed, setFailed] = useState(false);
  const Icon = scene.icon;
  const available = !failed && Boolean(src || entry);
  return (
    <div className={cx(styles.photo, className)} data-slot={slot} data-motion-photo="">
      <div className={cx(styles.art, styles[scene.art])} aria-hidden="true">
        {showIcon && Icon && <Icon className={styles.icon} strokeWidth={1.2} aria-hidden="true" />}
      </div>
      {available && entry?.lqip && !eager && <img className={styles.lqip} src={entry.lqip}
        width={entry.width} height={entry.height} alt="" aria-hidden="true" decoding="async" />}
      {available && <PhotoImage entry={entry} src={src} alt={alt} eager={eager}
        sizes={sizes || sizesFor(slot,eager)} onError={() => setFailed(true)} />}
      {children}
    </div>
  );
}

export default function Photo({ slot, alt = "", className, children, eager = false, showIcon = true, src, sizes }) {
  return <Slot key={slot + ":" + (src || "")} {...{slot, alt, className, children, eager, showIcon, src, sizes}} />;
}
