"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import AiComment, { type AiCommentState } from "@/components/AiComment";
import DiaryInput from "@/components/DiaryInput";
import HabitPanel from "@/components/HabitPanel";
import NearbyTable from "@/components/NearbyTable";
import SimilarPanel from "@/components/SimilarPanel";
import { findSimilar, SimilarToDiary, SimilarToPosted, SimilarToText } from "@/components/SimilarTable";
import TagPanel from "@/components/TagPanel";
import {
  countDiariesByDay, readDiary, readHabit, refreshEmbeddings, requestAiComment, type DayCount, type DiaryRecord, type Habit, type SimilarDiary,
} from "@/lib/api";
import { dateOnly, parseDayText, today } from "@/lib/date";
import { T } from "@/lib/text";

/** 初期画面。中央に日記の表と書く欄、横に続けて書いた日数・似た日記を探す欄・タグを一画面にまとめる。
 * 表には、今日(`/?day=YYYY-MM-DD` ならその日)に近い三年分の日記か、似た日記(`/?similar=ID` ならその日記に、横の欄に打てばその文章に、投稿したあとは投稿した日記に)を出す */
export default function Page() {
  return (
    // useSearchParams は Suspense の中で読む(next build が、読む前の形を書き出せるように)
    <Suspense fallback={<div className="status info">{T.loading}</div>}>
      <Home />
    </Suspense>
  );
}

type Posted = { diary: DiaryRecord; similar: SimilarDiary[] };

const idOf = (param: string | null) => (param && /^\d+$/.test(param) ? Number(param) : null);

function Home() {
  const router = useRouter();
  const params = useSearchParams();
  const now = today();
  const day = parseDayText(params.get("day") ?? "") || now;
  const similarId = idOf(params.get("similar"));
  const postedId = idOf(params.get("posted"));
  const [text, setText] = useState("");
  const [reload, setReload] = useState(0);
  // 投稿した日記と、似た日記。投稿した直後だけのものなので、画面を開き直したら出さない
  const [lastPosted, setLastPosted] = useState<Posted | null>(null);
  const [lookingBack, setLookingBack] = useState(false);
  // 投稿のあと、探しているあいだに別の表を開いたら、結果で上書きしない
  const search = useRef(0);
  // 最後に投稿した日記への AI のコメント。保存しないので、ほかの表を開いても、閉じるまで残す
  const [aiComment, setAiComment] = useState<AiCommentState | null>(null);
  const commenting = useRef(0);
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

  // 開き直したら今日の表に戻す
  const reopened = postedId !== null && lastPosted === null;
  useEffect(() => {
    if (reopened) router.replace("/", { scroll: false });
  }, [reopened, router]);

  const cancelSearch = () => {
    search.current += 1;
    setLookingBack(false);
  };
  // 何を出しているかはアドレスにだけ持つ(戻るボタンや他の画面から、同じ表へ戻れる)。打った文章だけは、アクセスログに残さないよう載せない
  const open = (query: Record<string, string>) => {
    cancelSearch();
    setText("");
    router.push(Object.keys(query).length ? `/?${new URLSearchParams(query)}` : "/", { scroll: false });
  };
  const show = (next: string) => open(next === today() ? {} : { day: next });
  const showSimilar = (diary: DiaryRecord) => open({ similar: String(diary.id) });
  const refresh = () => setReload((count) => count + 1);

  const closeAiComment = () => {
    commenting.current += 1;
    setAiComment(null);
  };
  /** 似た日記を選び終えてから呼ぶ(画面のサーバーが、同じ日記を選んで読ませるため) */
  const writeAiComment = async (diary: DiaryRecord, mine: number) => {
    // 待つあいだに閉じたか、次を投稿していたら、頼まない・出さない
    if (mine !== commenting.current) return;
    const comment = await requestAiComment(diary.id).then(
      ({ text }): AiCommentState => ({ status: "written", text }),
      (e): AiCommentState => ({ status: "failed", error: e instanceof Error ? e.message : String(e) }),
    );
    if (mine === commenting.current) setAiComment(comment);
  };

  const onPosted = async (diary: DiaryRecord) => {
    const comment = ++commenting.current;
    setAiComment({ status: "writing" });
    show(today());
    refresh();
    const mine = search.current;
    setLookingBack(true);
    // 似た日記が無い・探せないときは、書いた日記の入った今日の表のままにする
    const similar = await findSimilar(diary.id).catch(() => []);
    void writeAiComment(diary, comment);
    if (mine !== search.current) return;
    if (similar.length > 0) {
      setLastPosted({ diary, similar });
      open({ posted: String(diary.id) });
    } else setLookingBack(false);
  };

  const searching = text.trim().length >= 2;
  const posted = lastPosted?.diary.id === postedId ? lastPosted : null;

  return (
    <div className="home">
      <div className="home-main">
        {(searching || posted || similarId !== null || day !== now) && (
          <div className="home-head">
            {searching ? (
              <h1>{T.similar.toText}</h1>
            ) : posted ? (
              <Source diary={posted.diary} />
            ) : (
              similarId !== null && <SourceOf key={similarId} diaryId={similarId} />
            )}
            <button type="button" className="link" onClick={() => show(now)}>{T.diary.backToToday}</button>
          </div>
        )}
        {aiComment && <AiComment comment={aiComment} onClose={closeAiComment} />}
        {/* 出すものが変わったら、スクロールの位置ごと作り直す */}
        <div key={searching ? "text" : posted ? `posted-${posted.diary.id}` : similarId ?? day} className="home-table">
          {searching ? (
            <SimilarToText text={text} onSimilar={showSimilar} />
          ) : posted ? (
            <SimilarToPosted posted={posted.diary} similar={posted.similar} onSimilar={showSimilar} />
          ) : similarId !== null ? (
            <SimilarToDiary diaryId={similarId} onSimilar={showSimilar} />
          ) : (
            <NearbyTable day={day} reload={reload} onSimilar={showSimilar} onPick={show} onDeleted={refresh} />
          )}
        </div>
        {lookingBack && <div className="looking-back" role="status" aria-label={T.similar.lookingBack} />}
        <DiaryInput onPosted={onPosted} />
      </div>
      <aside className="home-side">
        {writtenError && <div className="status error">{T.cannotReachApi(writtenError)}</div>}
        {written && <HabitPanel {...written} onPick={show} />}
        <SimilarPanel
          text={text}
          onChange={(next) => {
            cancelSearch();
            setText(next);
            // 前に開いていた表をアドレスに残すと、文章を消したときや開き直したときに、その表へ戻ってしまう
            if (params.size > 0) router.replace("/", { scroll: false });
          }}
        />
        <TagPanel reload={reload} />
      </aside>
    </div>
  );
}

function SourceOf({ diaryId }: { diaryId: number }) {
  const [diary, setDiary] = useState<DiaryRecord | null>(null);

  useEffect(() => {
    let current = true;
    // 読めない理由は、同じ日記から探す表の方に出る
    readDiary(diaryId)
      .then((read) => current && setDiary(read))
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [diaryId]);

  return diary ? <Source diary={diary} /> : <h1>{T.similar.title}</h1>;
}

/** 似た日記の表の上に、元の日記を示す */
const Source = ({ diary }: { diary: DiaryRecord }) => (
  <>
    <h1>{T.similar.sourceOf(dateOnly(diary.time))}</h1>
    <span className="source" title={diary.text}>{diary.text}</span>
  </>
);
