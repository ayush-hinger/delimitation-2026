import { setRequestLocale } from "next-intl/server";
import { Hero } from "@/components/Hero";
import { StateTiles } from "@/components/StateTiles";
import { Explorer } from "@/components/Explorer";
import { PerSeatPlot } from "@/components/PerSeatPlot";
import { Method } from "@/components/Method";
import { Sources } from "@/components/Sources";
import { HashSync } from "@/components/HashSync";

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <>
      <HashSync />
      <Hero />
      <StateTiles />
      <Explorer />
      <PerSeatPlot />
      <Method />
      <Sources />
    </>
  );
}
