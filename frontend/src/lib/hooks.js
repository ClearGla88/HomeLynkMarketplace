import { useEffect, useState } from "react";
import { api } from "./api.js";

/**
 * POST `body` to `path` whenever it changes (debounced) and keep the latest result.
 * Pass enabled=false to pause while inputs are invalid.
 */
export function useLiveCalc(path, body, { delay = 180, enabled = true } = {}) {
  const [state, setState] = useState({ data: null, error: null, loading: enabled });
  const key = JSON.stringify(body);

  useEffect(() => {
    if (!enabled) {
      setState((s) => ({ ...s, loading: false }));
      return undefined;
    }
    const controller = new AbortController();
    setState((s) => ({ ...s, loading: true }));
    const timer = setTimeout(() => {
      api(path, { method: "POST", body: JSON.parse(key), signal: controller.signal })
        .then((data) => setState({ data, error: null, loading: false }))
        .catch((error) => {
          if (error?.name !== "AbortError") setState((s) => ({ data: s.data, error, loading: false }));
        });
    }, delay);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [path, key, enabled, delay]);

  return state;
}

/** GET `path` (again whenever it changes). Returns { data, error, loading, reload, setData }. */
export function useApi(path, { enabled = true } = {}) {
  const [state, setState] = useState({ data: null, error: null, loading: Boolean(path && enabled) });
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    if (!path || !enabled) return undefined;
    const controller = new AbortController();
    setState((s) => ({ ...s, loading: true, error: null }));
    api(path, { signal: controller.signal })
      .then((data) => setState({ data, error: null, loading: false }))
      .catch((error) => {
        if (error?.name !== "AbortError") setState((s) => ({ ...s, error, loading: false }));
      });
    return () => controller.abort();
  }, [path, enabled, nonce]);

  return {
    ...state,
    reload: () => setNonce((n) => n + 1),
    setData: (updater) =>
      setState((s) => ({ ...s, data: typeof updater === "function" ? updater(s.data) : updater })),
  };
}

/** True once the page has scrolled past `offset` pixels. */
export function useScrolled(offset = 24) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > offset);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [offset]);
  return scrolled;
}
