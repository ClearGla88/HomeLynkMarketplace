import { useEffect, useRef } from "react";
import { useLocation } from "react-router-dom";

/** Scroll to #hash targets after navigation, and to the top when the page changes. */
export default function ScrollToHash() {
  const { pathname, hash, key } = useLocation();
  const lastPath = useRef(pathname);

  useEffect(() => {
    const pageChanged = lastPath.current !== pathname;
    lastPath.current = pathname;
    if (hash) {
      const id = decodeURIComponent(hash.slice(1));
      const timer = setTimeout(() => {
        document.getElementById(id)?.scrollIntoView({ block: "start" });
      }, 40);
      return () => clearTimeout(timer);
    }
    if (pageChanged) window.scrollTo(0, 0);
    return undefined;
  }, [pathname, hash, key]);

  return null;
}
