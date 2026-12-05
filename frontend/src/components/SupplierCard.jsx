import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { api, assetUrl } from "../lib/api.js";
import cx from "../lib/cx.js";
import styles from "../pages/Budget.module.css";
import Card from "./Card.jsx";

export default function SupplierCard({ product, slot, preview = false }) {
  if (!product) {
    const [category, offer] = slot;
    return (
      <Card className={styles.supplier}>
        <span className={styles.supplierSponsored}>Sponsored</span>
        <div className={styles.supplierHead}>
          <span className={cx(styles.supplierMark, styles.supplierMarkEmpty)}>{category.slice(0, 2).toUpperCase()}</span>
          <div>
            <p className={styles.supplierCategory}>{category}</p>
            <p className={styles.supplierName}>Your business here</p>
          </div>
        </div>
        <p className={styles.supplierOffer}>{offer}</p>
        <p className={styles.supplierBody}>Example placement. A partner for this category would appear here.</p>
        <Link to="/suppliers#partner" className={styles.supplierLink}>
          Learn more <ArrowRight size={14} aria-hidden="true" />
        </Link>
      </Card>
    );
  }

  const openOffer = () => {
    api(`/api/products/${product.id}/click`, { method: "POST" }).catch((error) => {
      console.warn("Could not record the supplier offer click:", error.message);
    });
  };
  return (
    <Card className={styles.supplier}>
      <span className={styles.supplierSponsored}>Sponsored</span>
      {product.photo_url && <img src={assetUrl(product.photo_url)} alt="" loading="lazy" className={styles.supplierPhoto} />}
      <div className={styles.supplierHead}>
        {product.logo_url ? (
          <img src={assetUrl(product.logo_url)} alt="" loading="lazy" decoding="async" width="40" height="40" className={styles.supplierLogo} />
        ) : (
          <span className={styles.supplierMark}>{product.supplier.initials}</span>
        )}
        <div>
          <p className={styles.supplierCategory}>{product.category}</p>
          <p className={styles.supplierName}>{product.name}</p>
        </div>
      </div>
      {product.offer && <p className={styles.supplierOffer}>{product.offer}</p>}
      <p className={styles.supplierBody}>
        {product.supplier.company || product.supplier.name}
        {product.supplier.is_sample ? " (sample)" : ""}
      </p>
      {product.link_url && !preview ? (
        <a href={product.link_url} target="_blank" rel="noopener noreferrer sponsored" className={styles.supplierLink} onClick={openOffer}>
          View offer <ArrowRight size={14} aria-hidden="true" />
        </a>
      ) : product.link_url ? (
        <span className={styles.supplierLink}>View offer <ArrowRight size={14} aria-hidden="true" /></span>
      ) : (
        <span className={styles.supplierLinkMuted}>Offer details coming soon</span>
      )}
    </Card>
  );
}
