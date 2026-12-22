import { memo, useState } from "react";

import { blamedTests, isBlamed, type Finding, type PatchFile } from "../record/contents.ts";

const PREVIEW_LINES = 200;

/** パッチをファイルごとに見せる。却下の理由があるファイルを先に開く。時計が進むたびに描き直さないように memo にする。 */
export const PatchView = memo(function PatchView({ files, rejects }: { files: readonly PatchFile[]; rejects: readonly Finding[] }) {
  const blamed = (file: PatchFile): boolean => rejects.some((item) => item.path === file.path);
  const ordered = [...files.filter(blamed), ...files.filter((file) => !blamed(file))];
  return (
    <div className="patch">
      {ordered.map((file, index) => (
        <details key={`${index}-${file.path}`} open={index === 0}>
          <summary>
            <span className="mono">{file.path}</span>
            <span className="small">
              +{file.added} −{file.removed}
            </span>
            {blamed(file) && <b className="bad">却下の理由</b>}
          </summary>
          <PatchLines file={file} rejects={rejects} />
        </details>
      ))}
    </div>
  );
});

function PatchLines({ file, rejects }: { file: PatchFile; rejects: readonly Finding[] }) {
  const [open, setOpen] = useState(false);
  const tests = blamedTests(file.path, rejects);
  const lines = open ? file.lines : file.lines.slice(0, PREVIEW_LINES);
  return (
    <>
      <div className="patch-lines" role="region" aria-label={`${file.path} の変更`} tabIndex={0}>
        <div>
          {lines.map((line, index) => (
            <div key={index} data-type={line.type} data-blamed={isBlamed(line, tests) || undefined}>
              {line.text || " "}
            </div>
          ))}
        </div>
      </div>
      {lines.length < file.lines.length && (
        <button type="button" onClick={() => setOpen(true)}>
          残り {file.lines.length - lines.length} 行を表示
        </button>
      )}
    </>
  );
}
