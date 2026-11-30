"use client";

import { useEffect, useRef } from "react";
import { hemiLayout } from "@/lib/hemicycle";
import { cssVar } from "@/lib/theme";

/** Canvas hemicycle: the first `now` seats in grey, the added seats in violet. */
export function Hemicycle({ now, total }: { now: number; total: number }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const draw = () => {
      const w = cv.clientWidth || 600;
      const h = Math.round((w * 1.08) / 2);
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      cv.width = w * dpr;
      cv.height = h * dpr;
      const ctx = cv.getContext("2d");
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      const L = hemiLayout(total);
      const pad = 8;
      const U = Math.min(w / 2 - pad, h - pad * 2);
      const cx = w / 2;
      const cy = h - pad;
      const cNow = cssVar("--now");
      const cNew = cssVar("--violet");
      const rad = Math.max(0.6, L.dot * U);
      L.seats.forEach((s, i) => {
        ctx.beginPath();
        ctx.arc(cx + Math.cos(s.a) * s.r * U, cy - Math.sin(s.a) * s.r * U, rad, 0, Math.PI * 2);
        ctx.fillStyle = i < now ? cNow : cNew;
        ctx.fill();
      });
    };
    draw();
    const ro = new ResizeObserver(draw);
    ro.observe(cv);
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", draw);
    return () => {
      ro.disconnect();
      mq.removeEventListener("change", draw);
    };
  }, [now, total]);

  return <canvas ref={ref} width={640} height={346} role="img" aria-label={`${now} → ${total}`} />;
}
