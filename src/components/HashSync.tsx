"use client";

import { useEffect } from "react";
import { useView } from "./ViewProvider";

/** Lets /en#hr deep-link to a state on the overview page. */
export function HashSync() {
  const { select } = useView();
  useEffect(() => {
    const read = () => {
      const c = window.location.hash.slice(1).toUpperCase();
      if (/^[A-Z]{2}$/.test(c)) select(c);
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, [select]);
  return null;
}
