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
import cx from "../lib/cx.js";
import styles from "./Photo.module.css";

/**
 * Every photo has a "slot". Drop a JPG named <slot>.jpg into frontend/public/photos/
 * and it replaces the art-directed placeholder automatically. See README for the list.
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

export default function Photo({ slot, alt = "", className, children, eager = false, showIcon = true, src }) {
  const scene = SCENES[slot] || { art: "interior" };
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  const Icon = scene.icon;
  const source = src || `${import.meta.env.BASE_URL}photos/${slot}.jpg`;

  return (
    <div className={cx(styles.photo, className)} data-slot={slot}>
      {!loaded && (
        <div
          className={cx(styles.art, styles[scene.art])}
          {...(failed && alt ? { role: "img", "aria-label": alt } : { "aria-hidden": true })}
        >
          {showIcon && Icon && <Icon className={styles.icon} strokeWidth={1.2} aria-hidden="true" />}
        </div>
      )}
      {!failed && (
        <img
          src={source}
          alt={alt}
          loading={eager ? "eager" : "lazy"}
          decoding="async"
          className={cx(styles.img, loaded && styles.imgLoaded)}
          onLoad={() => setLoaded(true)}
          onError={() => setFailed(true)}
        />
      )}
      {children}
    </div>
  );
}
