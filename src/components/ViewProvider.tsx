"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { buildModel, type Model } from "@/lib/model";
import { BY_CODE, seatsToday, type Chamber, type Rule } from "@/lib/states";

interface ViewState {
  chamber: Chamber;
  /** Rule shown; assemblies only support "uniform" (seats are not shared between states). */
  rule: Rule;
  code: string;
  model: Model;
  setChamber: (c: Chamber) => void;
  setRule: (r: Rule) => void;
  select: (code: string, opts?: { scroll?: boolean }) => void;
}

const Ctx = createContext<ViewState | null>(null);

/** /en/state/hr -> "HR"; anything else -> null. */
function codeFromPath(pathname: string | null): string | null {
  const m = pathname?.match(/\/state\/([a-z]{2})\/?$/i);
  return m && BY_CODE[m[1].toUpperCase()] ? m[1].toUpperCase() : null;
}

export function ViewProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const pathCode = codeFromPath(pathname);
  const [chamber, setChamberRaw] = useState<Chamber>("ls");
  const [ruleRaw, setRule] = useState<Rule>("uniform");
  const [code, setCode] = useState(pathCode ?? "UP");

  // Navigating between per-state pages keeps the layout (and this provider) mounted,
  // so follow the URL by adjusting state during render (no effect needed).
  const [lastPathCode, setLastPathCode] = useState(pathCode);
  if (pathCode !== lastPathCode) {
    setLastPathCode(pathCode);
    if (pathCode) setCode(pathCode);
  }

  const rule: Rule = chamber === "vs" ? "uniform" : ruleRaw;
  const model = useMemo(() => buildModel(chamber, rule), [chamber, rule]);

  const setChamber = useCallback(
    (c: Chamber) => {
      setChamberRaw(c);
      // States/UTs without a legislature drop out of the assembly view.
      setCode((cur) => (seatsToday(BY_CODE[cur], c) == null ? "UP" : cur));
    },
    [],
  );

  const select = useCallback((next: string, opts?: { scroll?: boolean }) => {
    if (!BY_CODE[next]) return;
    setCode(next);
    if (typeof window !== "undefined") {
      const hash = `#${next.toLowerCase()}`;
      if (!codeFromPath(window.location.pathname) && window.location.hash !== hash) {
        history.replaceState(null, "", hash);
      }
      if (opts?.scroll) {
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        document.getElementById("explore")?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
      }
    }
  }, []);

  const value = useMemo(
    () => ({ chamber, rule, code, model, setChamber, setRule, select }),
    [chamber, rule, code, model, setChamber, select],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useView(): ViewState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useView must be used inside <ViewProvider>");
  return v;
}
