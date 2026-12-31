"use client";

import { useEffect, useState } from "react";
import DiaryTable from "@/components/DiaryTable";
import { listSimilarDiaries, refreshEmbeddingBatch, type DiaryRecord, type SimilarDiary } from "@/lib/api";
import { byYear } from "@/lib/diaryTable";
import { today } from "@/lib/date";
import { T } from "@/lib/text";
import { useSimilarSearch } from "@/lib/useSimilarSearch";

// 日記から探すときに出す数。投稿したあとに出すのもこの数
const COUNT = 10;

/** 日記に似た日記を、近い順に選んで返す。書いた・直したばかりの日記も探せるよう、足りない埋め込みを先に作る */
export async function findSimilar(diaryId: number): Promise<SimilarDiary[]> {
  // 作れなくても、前に作った分では探せる
  await refreshEmbeddingBatch().catch(() => {});
  return listSimilarDiaries(diaryId, COUNT);
}

type TableProps = {
  onSimilar?: (diary: DiaryRecord) => void;
};

/** 投稿した日記 `posted` と、それに似た日記の表。投稿した日記には印を付ける */
export function SimilarToPosted({ posted, similar, onSimilar }: TableProps & { posted: DiaryRecord; similar: SimilarDiary[] }) {
  return <Result similar={similar} posted={posted} error={null} waiting={false} reveal onSimilar={onSimilar} />;
}

/** 日記 `diaryId` に似た日記の表 */
export function SimilarToDiary({ diaryId, onSimilar }: TableProps & { diaryId: number }) {
  const [similar, setSimilar] = useState<SimilarDiary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    findSimilar(diaryId)
      .then((near) => current && setSimilar(near))
      .catch((e) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [diaryId]);

  return <Result similar={similar} error={error} waiting={similar === null} reveal onSimilar={onSimilar} />;
}

/** 打った文章に似た日記の表 */
export function SimilarToText({ text, onSimilar }: TableProps & { text: string }) {
  const { similar, error } = useSimilarSearch(text);
  return <Result similar={similar} error={error} waiting={similar === null && text.trim().length >= 2} onSimilar={onSimilar} />;
}

function Result({ similar, posted, error, waiting, reveal, onSimilar }: TableProps & {
  similar: SimilarDiary[] | null; posted?: DiaryRecord; error: string | null; waiting: boolean; reveal?: boolean;
}) {
  const [deleted, setDeleted] = useState<number[]>([]);
  const found = similar?.map(({ diary }) => diary);
  const left = (posted && found ? [posted, ...found] : found)?.filter((diary) => !deleted.includes(diary.id));
  const thisYear = Number(today().slice(0, 4));

  if (error) return <div className="status error">{T.cannotReachApi(error)}</div>;
  if (waiting) return <div className="status info">{T.loading}</div>;
  if (!left) return null;
  if (left.length === 0) return <div className="empty">{T.similar.none}</div>;
  return (
    <DiaryTable
      columns={byYear(left).map(({ year, diaries }) => ({
        key: String(year),
        heading: T.onThisDay.yearsAgo(year, thisYear - year),
        diaries: diaries.map((diary) => ({ diary })),
        marked: (diary) => diary.id === posted?.id,
      }))}
      reveal={reveal}
      onSimilar={onSimilar}
      onDeleted={(id) => setDeleted([...deleted, id])}
    />
  );
}
