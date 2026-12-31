"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import FutureSendModal from "@/components/FutureSendModal";
import { commitDiary, type DiaryRecord } from "@/lib/api";
import { loadDraft, saveDraft } from "@/lib/draft";
import { isSubmitKey } from "@/lib/keys";
import { T } from "@/lib/text";
import { useUserId } from "@/lib/user";

/** 日記を書く欄。書いた時刻は API が決める。書きかけは端末に残し、次に開いたとき続きから書ける。
 * 未来へ送るモーダルもここから開く */
export default function DiaryInput({ onPosted }: { onPosted: (diary: DiaryRecord) => void }) {
  const userId = useUserId();
  const [text, setText] = useState("");
  const [posting, setPosting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [future, setFuture] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);

  useEffect(() => setText(loadDraft(userId, "diary")?.text ?? ""), [userId]);

  const write = (next: string) => {
    setText(next);
    saveDraft(userId, "diary", { text: next });
  };

  // 改行の数だけでは、狭い画面で折り返した行を数えられないので、中身の高さに合わせる
  useLayoutEffect(() => {
    const el = area.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight + el.offsetHeight - el.clientHeight}px`;
  }, [text]);

  const canPost = !posting && text.trim() !== "";

  const post = async () => {
    setPosting(true);
    setError(null);
    try {
      const diary = await commitDiary(text);
      write("");
      onPosted(diary);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setPosting(false);
    }
  };

  return (
    <div className="diary-input">
      <textarea
        ref={area}
        value={text}
        rows={2}
        placeholder={T.diary.placeholder}
        onChange={(e) => write(e.target.value)}
        onKeyDown={(e) => {
          if (!isSubmitKey(e)) return;
          e.preventDefault();
          if (canPost) post();
        }}
      />
      <button type="button" onClick={() => setFuture(true)}>{T.future.open}</button>
      <button type="button" className="primary" disabled={!canPost} onClick={post}>
        {posting ? T.diary.posting : T.diary.post}
      </button>
      {error && <div className="status error">{error}</div>}
      {future && <FutureSendModal initialText={text} onSent={() => write("")} onClose={() => setFuture(false)} />}
    </div>
  );
}
