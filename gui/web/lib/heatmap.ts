import type { DayCount } from "@/lib/api";

export type Metric = "diaries" | "chars";

// 濃さの段。0 は書かなかった日
export const LEVELS = [0, 1, 2, 3, 4] as const;
export type Level = (typeof LEVELS)[number];

/** 書いた日の値を 1〜4 の段に分ける境目。件数はそのまま(1, 2, 3, 4 件以上)、文字数は書いた日の四分位で切る */
export function thresholds(counts: DayCount[], metric: Metric): number[] {
  if (metric === "diaries") return [1, 2, 3];
  const values = counts.map((count) => count.chars).sort((a, b) => a - b);
  return [0.25, 0.5, 0.75].map((q) => values[Math.floor(q * (values.length - 1))]);
}

export function levelOf(value: number, bounds: number[]): Level {
  if (value <= 0) return 0;
  const index = bounds.findIndex((bound) => value <= bound);
  return (index === -1 ? 4 : index + 1) as Level;
}
