import cx from "../lib/cx.js";
import EyebrowLabel from "./EyebrowLabel.jsx";
import Photo from "./Photo.jsx";
import styles from "./Hero.module.css";

/**
 * Full-bleed dark hero with a photo background.
 * `title` may contain <span className="accent"> for the red phrase.
 * `aside` renders a card on the right; `children` render under the hero content (e.g. a stats row).
 */
export default function Hero({ photo, photoAlt = "", eyebrow, title, lead, actions, note, aside, children, className }) {
  return (
    <section className={cx(styles.hero, className)} data-motion-hero="">
      <Photo slot={photo} alt={photoAlt} className={styles.bg} eager showIcon={false} />
      <div className={styles.overlay} aria-hidden="true" />
      <div className={cx("container", styles.inner, aside && styles.withAside)}>
        <div className={styles.copy}>
          {eyebrow && <EyebrowLabel>{eyebrow}</EyebrowLabel>}
          <h1 className={cx("h-hero", styles.title)}>{title}</h1>
          {lead && <p className={styles.lead}>{lead}</p>}
          {actions && <div className={styles.actions}>{actions}</div>}
          {note && <p className={styles.note}>{note}</p>}
        </div>
        {aside && <div className={styles.aside}>{aside}</div>}
      </div>
      {children}
    </section>
  );
}
