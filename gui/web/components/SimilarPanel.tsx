import { T } from "@/lib/text";

/** 似た日記を探す文章の欄。結果は中央の表に出る */
export default function SimilarPanel({ text, onChange }: { text: string; onChange: (text: string) => void }) {
  return (
    <section className="side-panel similar-panel">
      <h2>{T.similar.title}</h2>
      <textarea
        rows={2}
        value={text}
        aria-label={T.similar.searchLabel}
        placeholder={T.similar.searchPlaceholder}
        onChange={(e) => onChange(e.target.value)}
      />
    </section>
  );
}
