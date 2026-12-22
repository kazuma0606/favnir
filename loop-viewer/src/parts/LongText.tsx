import { useMemo, useState } from "react";

import { visible } from "../record/visible.ts";

const PREVIEW_LINES = 16;

/** 長い文章。はじめは先頭だけを見せる。 */
export function LongText({ content, label }: { content: string; label: string }) {
  const [open, setOpen] = useState(false);
  const lines = useMemo(() => visible(content).trimEnd().split("\n"), [content]);
  const folded = !open && lines.length > PREVIEW_LINES;
  return (
    <div className="box">
      <pre className="long-text" aria-label={label}>
        {(folded ? lines.slice(0, PREVIEW_LINES) : lines).join("\n")}
      </pre>
      {folded && (
        <button type="button" onClick={() => setOpen(true)}>
          {label}をすべて表示（全 {lines.length} 行）
        </button>
      )}
    </div>
  );
}
