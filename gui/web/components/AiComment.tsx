import { T } from "@/lib/text";

export type AiCommentState = { status: "writing" } | { status: "written"; text: string } | { status: "failed"; error: string };

/** 投稿した日記への、AI のコメント。保存しないので、閉じるか、次に投稿するか、画面を開き直すと消える */
export default function AiComment({ comment, onClose }: { comment: AiCommentState; onClose: () => void }) {
  return (
    <section className="ai-comment" aria-label={T.aiComment.title} aria-busy={comment.status === "writing"}>
      <span className="badge">{T.aiComment.badge}</span>
      <div className={comment.status === "written" ? "text" : "note"} role="status">
        {comment.status === "writing" ? T.aiComment.writing : comment.status === "written" ? comment.text : comment.error}
      </div>
      <button type="button" className="link" aria-label={T.aiComment.close} onClick={onClose}>×</button>
    </section>
  );
}
