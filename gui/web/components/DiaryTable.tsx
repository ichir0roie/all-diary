"use client";

import type { CSSProperties, ReactNode } from "react";
import DiaryCard from "@/components/DiaryCard";
import type { DiaryNote, DiaryRecord } from "@/lib/api";
import { dateOnly, dayOf } from "@/lib/date";
import { T } from "@/lib/text";

export type DiaryColumn = {
  key: string;
  heading: ReactNode;
  // similar は、カードに添える似た日記の控え
  diaries: { diary: DiaryRecord; similar?: DiaryNote | null }[];
  // 左に線を付ける日記
  marked?: (diary: DiaryRecord) => boolean;
};

type Props = {
  columns: DiaryColumn[];
  onSimilar?: (diary: DiaryRecord) => void;
  // 添えた似た日記を押したとき
  onPick?: (day: string) => void;
  onDeleted: (diaryId: number) => void;
  // 中身を読み直しているあいだ、前の表を薄くして残す(表が消えて画面が跳ねないように)
  stale?: boolean;
  // 左の年から順に、焦点を合わせながら現す
  reveal?: boolean;
};

/** 日記の表。年ごとの列を左から新しい順に、列の中は日付の順に、日記の無い日を詰めて並べる。
 * 初期画面の近い日記と、似た日記の結果が共に使う */
export default function DiaryTable({ columns, onSimilar, onPick, onDeleted, stale = false, reveal = false }: Props) {
  return (
    <div
      className={`diary-table${stale ? " stale" : ""}${reveal ? " reveal" : ""}`}
      style={{ "--years": columns.length } as CSSProperties}
      aria-busy={stale}
    >
      {columns.map((column, order) => (
        <section key={column.key} style={{ "--order": order } as CSSProperties}>
          <h2>{column.heading}</h2>
          {column.diaries.length === 0 && <div className="empty">{T.diary.empty}</div>}
          {column.diaries.map(({ diary, similar }) => (
            <div key={`${diary.id}-${diary.comments.length}`} className={`item${column.marked?.(diary) ? " marked" : ""}`}>
              <DiaryCard diary={diary} clamp onSimilar={onSimilar} onDeleted={onDeleted} />
              {similar && (
                <button
                  type="button"
                  className="similar-note"
                  aria-label={T.similar.noteLabel(dateOnly(similar.time))}
                  title={similar.text}
                  onClick={() => onPick?.(dayOf(similar.time))}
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
  );
}
