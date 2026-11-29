"use client";

import { useTranslations } from "next-intl";
import { useCallback } from "react";
import { formatPeople } from "@/lib/format";

/** Returns a formatter for people counts in thousand / lakh / crore, in the current language. */
export function usePeople() {
  const t = useTranslations();
  return useCallback(
    (persons: number) => formatPeople(persons, { thousand: t("thousand"), lakh: t("lakh"), crore: t("crore") }),
    [t],
  );
}
