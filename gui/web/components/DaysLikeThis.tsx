"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { listSimilarDiaries, refreshEmbeddingBatch, type DiaryRecord } from "@/lib/api";
import { dateOnly, dayOf, elapsed } from "@/lib/date";
import { T } from "@/lib/text";

const COUNT = 3;

type Props = {
  // 書いたばかりの日記
  diary: DiaryRecord;
  onClose: () => void;
};

/** 日記を書いた直後に、似た昔の日記を書く欄の上に浮かべる。今から過去へ糸が伸び、近い昔から順に現れる。
 * 似た日記が無いとき・探せないときは、何も出さずに閉じる(日記は書けているので、知らせて手を止めさせない) */
export default function DaysLikeThis({ diary, onClose }: Props) {
  const router = useRouter();
  const [found, setFound] = useState<DiaryRecord[] | null>(null);
  // 並べている側が描き直すたびに onClose が変わっても、探し直さない
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });

  useEffect(() => {
    let current = true;
    refreshEmbeddingBatch()
      .then(() => listSimilarDiaries(diary.id, COUNT))
      .then((similar) => {
        if (!current) return;
        if (similar.length === 0) close.current();
        else setFound(similar.map((near) => near.diary).sort((a, b) => Date.parse(b.time) - Date.parse(a.time)));
      })
      .catch(() => current && close.current());
    return () => {
      current = false;
    };
  }, [diary.id]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close.current();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (!found) return <div className="looking-back" role="status" aria-label={T.similar.lookingBack} />;
  return (
    <section className="days-like-this" aria-labelledby="days-like-this-title">
      <header>
        <h2 id="days-like-this-title">{T.similar.daysLikeThis}</h2>
        <button type="button" aria-label={T.similar.close} onClick={onClose}>×</button>
      </header>
      <ol>
        {found.map((past, order) => {
          const ago = elapsed(dayOf(past.time), dayOf(diary.time));
          return (
            <li key={past.id} style={{ "--order": order } as CSSProperties}>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  router.push(`/?${new URLSearchParams({ day: dayOf(past.time) })}`);
                }}
              >
                <span className="ago">{T.similar.ago(ago.unit, ago.count)}</span>
                <span className="date">{dateOnly(past.time)}</span>
                <span className="voice">{past.text}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
