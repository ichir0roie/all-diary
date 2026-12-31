"use client";

import { useState } from "react";
import { SimilarToText } from "@/components/SimilarTable";
import { T } from "@/lib/text";

/** 打った文章に似た日記の表。日記に似た日記は、初期画面(`/?similar=ID`)に出す */
export default function Similar() {
  const [text, setText] = useState("");

  return (
    <div className="similar-page">
      <h1>{T.similar.title}</h1>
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
      <SimilarToText text={text} />
    </div>
  );
}
