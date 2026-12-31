"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import DayInput from "@/components/DayInput";
import DiaryInput from "@/components/DiaryInput";
import HabitPanel from "@/components/HabitPanel";
import NearbyTable from "@/components/NearbyTable";
import SimilarPanel from "@/components/SimilarPanel";
import TagPanel from "@/components/TagPanel";
import { countDiariesByDay, readHabit, refreshEmbeddings, type DayCount, type DiaryRecord, type Habit } from "@/lib/api";
import { addDays, addYears, parseDayText, today } from "@/lib/date";
import { T } from "@/lib/text";

/** 初期画面。今日(`/?day=YYYY-MM-DD` ならその日)に近い三年分の日記の表と書く欄、横に続けて書いた日数・似た日記・タグを一画面にまとめる */
export default function Page() {
  return (
    // useSearchParams は Suspense の中で読む(next build が、読む前の形を書き出せるように)
    <Suspense fallback={<div className="status info">{T.loading}</div>}>
      <Home />
    </Suspense>
  );
}

function Home() {
  const router = useRouter();
  const now = today();
  const day = parseDayText(useSearchParams().get("day") ?? "") || now;
  const [reload, setReload] = useState(0);
  const [source, setSource] = useState<DiaryRecord | null>(null);
  const [written, setWritten] = useState<{ habit: Habit; counts: DayCount[] } | null>(null);
  const [writtenError, setWrittenError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    setWrittenError(null);
    Promise.all([readHabit(), countDiariesByDay()])
      .then(([habit, counts]) => current && setWritten({ habit, counts }))
      .catch((e) => current && setWrittenError(e.message));
    return () => {
      current = false;
    };
  }, [reload]);

  // 前に開いてから書いた・直した日記(初めは全部)を埋め込み、作り直した分があれば、似た日記の付いた表に読み直す。
  // 似た日記は添え物なので、作れなくても画面には出さない(理由は画面のサーバーのログに出る)
  useEffect(() => {
    let current = true;
    refreshEmbeddings()
      .then((refreshed) => current && refreshed > 0 && setReload((count) => count + 1))
      .catch(() => {});
    return () => {
      current = false;
    };
  }, []);

  // 出している日はアドレスにだけ持つ(他の画面から戻ったときに同じ日を出せる)
  const show = (next: string) => router.replace(next === today() ? "/" : `/?${new URLSearchParams({ day: next })}`, { scroll: false });
  const refresh = () => setReload((count) => count + 1);

  return (
    <div className="home">
      <div className="home-main">
        <div className="toolbar">
          <button type="button" onClick={() => show(addYears(day, -1))}>{T.diary.yearEarlier}</button>
          <button type="button" onClick={() => show(addDays(day, -7))}>{T.diary.weekEarlier}</button>
          <DayInput value={day} onChange={(next) => next && show(next)} />
          <button type="button" onClick={() => show(addDays(day, 7))}>{T.diary.weekLater}</button>
          <button type="button" onClick={() => show(addYears(day, 1))}>{T.diary.yearLater}</button>
          <button type="button" className="ghost" disabled={day === now} onClick={() => show(today())}>{T.diary.today}</button>
          <Link className="open-board" href={`/board?${new URLSearchParams({ day })}`}>{T.diary.openBoard}</Link>
        </div>
        <NearbyTable day={day} reload={reload} onSimilar={setSource} onPick={show} onDeleted={refresh} />
        <DiaryInput
          onPosted={() => {
            show(today());
            refresh();
          }}
        />
      </div>
      <aside className="home-side">
        {writtenError && <div className="status error">{T.cannotReachApi(writtenError)}</div>}
        {written && <HabitPanel {...written} onPick={show} />}
        <SimilarPanel source={source} onClearSource={() => setSource(null)} onPick={show} />
        <TagPanel reload={reload} />
      </aside>
    </div>
  );
}
