import { useEffect, useState } from "react";
import { searchSimilarDiaries, type SimilarDiary } from "@/lib/api";

// 打つ手が止まってから探すまで。打つたびに埋め込みを作らないようにする
const SEARCH_DELAY_MS = 800;

/** 打った文章に似た日記。二文字に満たないあいだは探さず null */
export function useSimilarSearch(text: string) {
  const [similar, setSimilar] = useState<SimilarDiary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (text.trim().length < 2) {
      setSimilar(null);
      setError(null);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setError(null);
      searchSimilarDiaries(text, controller.signal)
        .then(setSimilar)
        .catch((e) => controller.signal.aborted || setError(e.message));
    }, SEARCH_DELAY_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text]);

  return { similar, setSimilar, error };
}
