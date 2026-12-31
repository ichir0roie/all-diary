"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import DiaryCard from "@/components/DiaryCard";
import { listSimilarDiaries, readDiary, type DiaryRecord, type SimilarDiary } from "@/lib/api";
import { dayOf } from "@/lib/date";
import { T } from "@/lib/text";
import { useSimilarSearch } from "@/lib/useSimilarSearch";

/** 似た日記。`/similar?diary=ID`(日記のメニューの「Similar diaries」から来る)はその日記に似た日記を、
 * `/similar` は打った文章に似た日記を、似ている順に並べる */
export default function Similar() {
  return (
    <div className="similar-page">
      <h1>{T.similar.title}</h1>
      {/* useSearchParams は Suspense の中で読む(next build が、読む前の形を書き出せるように) */}
      <Suspense fallback={<div className="status info">{T.loading}</div>}>
        <SimilarView />
      </Suspense>
    </div>
  );
}

function SimilarView() {
  const raw = useSearchParams().get("diary");
  const diaryId = raw !== null && /^\d+$/.test(raw) ? Number(raw) : null;
  // 似た日記の「Similar diaries」から別の日記へ移ったときは、前の日記の結果を残さず読み直す
  return diaryId === null ? <TextSearch /> : <FromDiary key={diaryId} diaryId={diaryId} />;
}

function FromDiary({ diaryId }: { diaryId: number }) {
  const router = useRouter();
  const [source, setSource] = useState<DiaryRecord | null>(null);
  const [similar, setSimilar] = useState<SimilarDiary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    Promise.all([readDiary(diaryId), listSimilarDiaries(diaryId)])
      .then(([found, near]) => {
        if (!current) return;
        setSource(found);
        setSimilar(near);
      })
      .catch((e) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [diaryId]);

  return (
    <>
      <h2>
        {T.similar.source}
        <Link className="back" href="/similar">{T.similar.backToSearch}</Link>
      </h2>
      {error && <div className="status error">{T.cannotReachApi(error)}</div>}
      {source === null && !error && <div className="status info">{T.loading}</div>}
      {source && <DiaryCard diary={source} onDeleted={() => router.replace("/similar")} />}
      {similar && <SimilarList similar={similar} onChange={setSimilar} />}
    </>
  );
}

function TextSearch() {
  const [text, setText] = useState("");
  const { similar, setSimilar, error } = useSimilarSearch(text);

  return (
    <>
      <div className="field search">
        <label htmlFor="similar-text">{T.similar.searchLabel}</label>
        <textarea
          id="similar-text"
          value={text}
          placeholder={T.similar.searchPlaceholder}
          autoFocus
          onChange={(e) => setText(e.target.value)}
        />
      </div>
      <p className="hint">{T.similar.hint}</p>
      {error && <div className="status error">{T.cannotReachApi(error)}</div>}
      {similar && <SimilarList similar={similar} onChange={setSimilar} />}
    </>
  );
}

/** 似ている順の一覧。それぞれに、その日の近くを開くリンクを添える */
function SimilarList({ similar, onChange }: { similar: SimilarDiary[]; onChange: (similar: SimilarDiary[]) => void }) {
  if (similar.length === 0) return <div className="empty">{T.similar.none}</div>;
  return (
    <>
      <h2>{T.similar.found}</h2>
      {similar.map(({ diary }) => (
        <div key={`${diary.id}-${diary.comments.length}`} className="similar-item">
          <div className="meta">
            <Link href={`/?${new URLSearchParams({ day: dayOf(diary.time) })}`}>{T.diary.openDay}</Link>
          </div>
          <DiaryCard diary={diary} onDeleted={(id) => onChange(similar.filter((other) => other.diary.id !== id))} />
        </div>
      ))}
    </>
  );
}
