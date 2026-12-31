"use client";

import { useEffect, useState } from "react";
import DiaryTable from "@/components/DiaryTable";
import { listNearbyDiaries, type DiaryRecord, type NearbyYear } from "@/lib/api";
import { dayOf, slashDay, weekday } from "@/lib/date";
import { T } from "@/lib/text";

type Props = {
  day: string;
  // 増えたら読み直す(日記を足した・消したあと)
  reload: number;
  onSimilar: (diary: DiaryRecord) => void;
  // 添えた似た日記を押したとき。その日の近くを出す
  onPick: (day: string) => void;
  onDeleted: () => void;
};

/** `day` と同じ月日に近い三年分の日記の表。それぞれにいちばん似た日記の控えを添える。一度に読み切り、スクロールしても読み足さない */
export default function NearbyTable({ day, reload, onSimilar, onPick, onDeleted }: Props) {
  const [loaded, setLoaded] = useState<{ day: string; years: NearbyYear[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    setError(null);
    listNearbyDiaries(day)
      .then((years) => current && setLoaded({ day, years }))
      .catch((e) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [day, reload]);

  return (
    <>
      {error && <div className="status error">{T.cannotReachApi(error)}</div>}
      {loaded === null && !error && <div className="status info">{T.loading}</div>}
      {loaded && (
        <DiaryTable
          columns={loaded.years.map((year) => ({
            key: year.day,
            heading: T.diary.day(slashDay(year.day), T.diary.weekdays[weekday(year.day)]),
            diaries: year.diaries,
            marked: (diary) => dayOf(diary.time) === year.day,
          }))}
          stale={loaded.day !== day}
          onSimilar={onSimilar}
          onPick={onPick}
          onDeleted={onDeleted}
        />
      )}
    </>
  );
}
