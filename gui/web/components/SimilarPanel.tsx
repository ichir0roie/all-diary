"use client";

import { useEffect, useRef, useState } from "react";
import { listSimilarDiaries, type DiaryRecord, type SimilarDiary } from "@/lib/api";
import { dateOnly, dayOf } from "@/lib/date";
import { T } from "@/lib/text";
import { useSimilarSearch } from "@/lib/useSimilarSearch";

type Props = {
  // 表の日記のメニューの「Similar diaries」で選んだ日記。null なら打った文章で探す
  source: DiaryRecord | null;
  onClearSource: () => void;
  onPick: (day: string) => void;
};

/** 似た日記を小さく並べる。押すとその日の近くを表に出す */
export default function SimilarPanel({ source, onClearSource, onPick }: Props) {
  const panel = useRef<HTMLElement>(null);

  // 狭い画面ではこの欄が表の下にあるので、日記から探したら見える所まで動かす
  useEffect(() => {
    if (source) panel.current?.scrollIntoView({ block: "nearest" });
  }, [source]);

  return (
    <section ref={panel} className="side-panel">
      <h2>{T.similar.title}</h2>
      {source ? (
        <>
          <div className="similar-source">
            <span>{T.similar.sourceOf(dateOnly(source.time))}</span>
            <button type="button" className="link" onClick={onClearSource}>{T.similar.backToSearch}</button>
          </div>
          <FromDiary key={source.id} diaryId={source.id} onPick={onPick} />
        </>
      ) : (
        <FromText onPick={onPick} />
      )}
    </section>
  );
}

function FromDiary({ diaryId, onPick }: { diaryId: number; onPick: Props["onPick"] }) {
  const [similar, setSimilar] = useState<SimilarDiary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    listSimilarDiaries(diaryId)
      .then((found) => current && setSimilar(found))
      .catch((e) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [diaryId]);

  return (
    <>
      {error && <div className="status error">{T.cannotReachApi(error)}</div>}
      {similar === null && !error && <div className="status info">{T.loading}</div>}
      {similar && <Results similar={similar} onPick={onPick} />}
    </>
  );
}

function FromText({ onPick }: { onPick: Props["onPick"] }) {
  const [text, setText] = useState("");
  const { similar, error } = useSimilarSearch(text);

  return (
    <>
      <textarea
        rows={2}
        value={text}
        aria-label={T.similar.searchLabel}
        placeholder={T.similar.searchPlaceholder}
        onChange={(e) => setText(e.target.value)}
      />
      {error && <div className="status error">{T.cannotReachApi(error)}</div>}
      {similar && <Results similar={similar} onPick={onPick} />}
    </>
  );
}

function Results({ similar, onPick }: { similar: SimilarDiary[]; onPick: Props["onPick"] }) {
  if (similar.length === 0) return <div className="empty">{T.similar.none}</div>;
  return (
    <ul className="similar-results">
      {similar.map(({ diary }) => (
        <li key={diary.id}>
          <button type="button" onClick={() => onPick(dayOf(diary.time))}>
            <span className="meta">{dateOnly(diary.time)}</span>
            <span className="snippet">{diary.text}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}
