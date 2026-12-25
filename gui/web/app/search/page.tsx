"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import DayInput from "@/components/DayInput";
import DiaryCard from "@/components/DiaryCard";
import { searchDiaries, type FoundDiaries } from "@/lib/api";
import { dayOf, isDay } from "@/lib/date";
import { T } from "@/lib/text";

// 打つ手が止まってから探すまで。打つたびに API を呼ばないようにする
const SEARCH_DELAY_MS = 600;
const PAGE_SIZE = 50;

type Conditions = { words: string; from: string; to: string };

/** 打った言葉を本文かコメントに含む日記を、期間で絞って新しい順に並べる。
 * 「Open week」から戻ったときに同じ結果を出せるよう、条件をアドレスの # の後ろに残す(# の後ろはサーバーへ送られず、アクセスログに残らない) */
export default function Search() {
  // アドレスはブラウザで開いてから読む
  const [conditions, setConditions] = useState<Conditions | null>(null);

  useEffect(() => {
    const opened = new URLSearchParams(window.location.hash.slice(1));
    const day = (name: string) => {
      const value = opened.get(name);
      return isDay(value) ? value : "";
    };
    setConditions({ words: opened.get("words") ?? "", from: day("from"), to: day("to") });
  }, []);

  useEffect(() => {
    if (conditions === null) return;
    const hash = new URLSearchParams(Object.entries(conditions).filter(([, value]) => value !== "")).toString();
    window.history.replaceState(null, "", `${window.location.pathname}${hash ? `#${hash}` : ""}`);
  }, [conditions]);

  if (conditions === null) return <div className="status info">{T.loading}</div>;
  const { words, from, to } = conditions;
  const change = (changed: Partial<Conditions>) => setConditions({ ...conditions, ...changed });
  const reversed = from !== "" && to !== "" && from > to;

  return (
    <div className="search-page">
      <h1>{T.search.title}</h1>
      <div className="field">
        <label htmlFor="search-words">{T.search.words}</label>
        <input
          id="search-words"
          type="search"
          className="text-input"
          value={words}
          placeholder={T.search.wordsPlaceholder}
          autoFocus
          onChange={(e) => change({ words: e.target.value })}
        />
      </div>
      <div className="toolbar">
        <label className="inline-field">
          {T.search.from}
          <DayInput value={from} onChange={(day) => change({ from: day })} />
        </label>
        <label className="inline-field">
          {T.search.to}
          <DayInput value={to} onChange={(day) => change({ to: day })} />
        </label>
      </div>
      <p className="hint">{T.search.hint}</p>
      {reversed && <div className="status error">{T.search.reversed}</div>}
      {words.trim() !== "" && !reversed && <Results {...conditions} />}
    </div>
  );
}

function Results({ words, from, to }: Conditions) {
  // 当てはまった日記と、そのとき探した言葉(打ちかけの言葉で印を付け替えないように)
  const [result, setResult] = useState<{ found: FoundDiaries; words: string[] } | null>(null);
  const [limit, setLimit] = useState(PAGE_SIZE);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setError(null);
      searchDiaries({ words, start_date: from || null, end_date: to || null, limit }, controller.signal)
        .then((found) => setResult({ found, words: words.split(/\s+/).filter(Boolean) }))
        .catch((e) => controller.signal.aborted || setError(e.message));
    }, SEARCH_DELAY_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [words, from, to, limit]);

  if (error) return <div className="status error">{T.cannotReachApi(error)}</div>;
  if (result === null) return <div className="status info">{T.loading}</div>;
  const { total, diaries } = result.found;
  const removeDiary = (id: number) =>
    setResult({ ...result, found: { total: total - 1, diaries: diaries.filter((diary) => diary.id !== id) } });

  return (
    <>
      <h2>{T.search.found(total)}</h2>
      {total === 0 && <div className="empty">{T.search.none}</div>}
      {diaries.map((diary) => (
        <div key={`${diary.id}-${diary.comments.length}`} className="search-item">
          <div className="meta">
            <Link href={`/?${new URLSearchParams({ day: dayOf(diary.time) })}`}>{T.diary.openWeek}</Link>
          </div>
          <DiaryCard diary={diary} words={result.words} onDeleted={removeDiary} />
        </div>
      ))}
      {total > diaries.length && (
        <button type="button" onClick={() => setLimit(limit + PAGE_SIZE)}>{T.search.more(total - diaries.length)}</button>
      )}
    </>
  );
}
