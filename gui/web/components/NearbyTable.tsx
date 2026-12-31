"use client";

import { useEffect, useState } from "react";
import DiaryCard from "@/components/DiaryCard";
import { listNearbyDiaries, type DiaryRecord, type NearbyYear } from "@/lib/api";
import { dateOnly, dayOf, slashDay, weekday } from "@/lib/date";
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

/** `day` と同じ月日に近い日記を、いちばん似た日記の控えを添えて、年ごとの列に詰めて並べる。一度に読み切り、スクロールしても読み足さない */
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
      {/* 日を変えたときは、読み終えるまで前の表を薄くして残す(表が消えて画面が跳ねないように) */}
      {loaded && (
        <div className={`nearby${loaded.day === day ? "" : " stale"}`} aria-busy={loaded.day !== day}>
          {loaded.years.map((year) => (
            <section key={year.day} className="nearby-year">
              <h2>{T.diary.day(slashDay(year.day), T.diary.weekdays[weekday(year.day)])}</h2>
              {year.diaries.length === 0 && <div className="empty">{T.diary.empty}</div>}
              {year.diaries.map(({ diary, similar }) => (
                <div key={`${diary.id}-${diary.comments.length}`} className={dayOf(diary.time) === year.day ? "same-day" : undefined}>
                  <DiaryCard diary={diary} clamp onSimilar={onSimilar} onDeleted={onDeleted} />
                  {similar && (
                    <button
                      type="button"
                      className="similar-note"
                      aria-label={T.similar.noteLabel(dateOnly(similar.time))}
                      title={similar.text}
                      onClick={() => onPick(dayOf(similar.time))}
                    >
                      <span className="date">{dateOnly(similar.time)}</span>
                      <span className="voice">{similar.text}</span>
                    </button>
                  )}
                </div>
              ))}
            </section>
          ))}
        </div>
      )}
    </>
  );
}
