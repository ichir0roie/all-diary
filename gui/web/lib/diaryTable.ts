import { dayOf } from "./date.ts";

// 日記に似た日記を並べる数。投稿したあとの表に出すのも、AI のコメントに読ませるのもこの数
export const SIMILAR_COUNT = 10;

/** 日記を書いた年(日本時間)ごとに分け、新しい年から並べる。年の中は時刻の順。日記の無い年は作らない */
export function byYear<D extends { time: string }>(diaries: D[]): { year: number; diaries: D[] }[] {
  const years = new Map<number, D[]>();
  for (const diary of [...diaries].sort((a, b) => Date.parse(a.time) - Date.parse(b.time))) {
    const year = Number(dayOf(diary.time).slice(0, 4));
    years.set(year, [...(years.get(year) ?? []), diary]);
  }
  return [...years].map(([year, found]) => ({ year, diaries: found })).sort((a, b) => b.year - a.year);
}
