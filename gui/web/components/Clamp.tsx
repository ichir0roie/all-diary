"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { T } from "@/lib/text";

/** 長い中身を決まった高さ(globals.css の .clamp)で切り、はみ出すときだけ開くボタンを出す */
export default function Clamp({ children }: { children: ReactNode }) {
  const outer = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [long, setLong] = useState(false);

  // 列の幅や中身(足したコメント)で高さが変わるたびに測り直す。開いているあいだは切っていないので測れない
  useEffect(() => {
    if (open || !inner.current) return;
    const observer = new ResizeObserver(() => {
      if (outer.current && inner.current) setLong(inner.current.offsetHeight > outer.current.clientHeight + 1);
    });
    observer.observe(inner.current);
    return () => observer.disconnect();
  }, [open]);

  return (
    <>
      <div ref={outer} className={`clamp${open ? " open" : ""}${long && !open ? " long" : ""}`}>
        <div ref={inner}>{children}</div>
      </div>
      {long && (
        <button
          type="button"
          className="link clamp-toggle"
          aria-expanded={open}
          onClick={(e) => {
            e.stopPropagation();
            setOpen(!open);
          }}
        >
          {open ? T.diary.showLess : T.diary.showMore}
        </button>
      )}
    </>
  );
}
