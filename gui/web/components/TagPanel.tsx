"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { listTags, type TagUsage } from "@/lib/api";
import { T } from "@/lib/text";

/** 今あるタグ。押すとそのタグの日記を並べる画面を開く */
export default function TagPanel({ reload }: { reload: number }) {
  const [usages, setUsages] = useState<TagUsage[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    listTags()
      .then((found) => current && setUsages(found))
      .catch((e) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [reload]);

  return (
    <section className="side-panel">
      <h2>{T.nav.tagSearch}</h2>
      {error && <div className="status error">{T.cannotReachApi(error)}</div>}
      {usages?.length === 0 && <div className="empty">{T.tag.noneYet}</div>}
      {usages && usages.length > 0 && (
        <div className="tag-links">
          {usages.map(({ tag, diaries, comments }) => (
            <Link key={tag.id} className="tag-chip" href={`/tag-search?${new URLSearchParams({ tag: String(tag.id) })}`} title={T.tag.usageCount(diaries, comments)}>
              {tag.name} {diaries + comments}
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}
