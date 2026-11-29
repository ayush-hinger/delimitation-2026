import { Anek_Devanagari, Anek_Latin, IBM_Plex_Mono, IBM_Plex_Sans, IBM_Plex_Sans_Devanagari } from "next/font/google";

// Self-hosted and subset at build time by next/font (no runtime request to Google).
export const anekLatin = Anek_Latin({ subsets: ["latin"], axes: ["wdth"], variable: "--font-anek-latin", display: "swap" });
export const anekDeva = Anek_Devanagari({ subsets: ["devanagari"], axes: ["wdth"], variable: "--font-anek-devanagari", display: "swap", preload: false });
export const plexSans = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-plex-sans", display: "swap" });
export const plexDeva = IBM_Plex_Sans_Devanagari({ subsets: ["devanagari"], weight: ["400", "600"], variable: "--font-plex-devanagari", display: "swap", preload: false });
export const plexMono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["500"], variable: "--font-plex-mono", display: "swap" });

export const fontVars = [anekLatin, anekDeva, plexSans, plexDeva, plexMono].map((f) => f.variable).join(" ");
