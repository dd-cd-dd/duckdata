import { formatSigned } from "../format";
import type { Month } from "./load";

export const gap = (m: Month): number => m.mortgage - m.funds;
export const year = (month: number): number => Math.floor(month / 12);

/** "+3.15 points", "−4.18 points". */
export const formatGap = (v: number): string => `${formatSigned(v, 2)} points`;
