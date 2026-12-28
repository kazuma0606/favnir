/** ADR-004 の下限。下回ると、次のタスクを始めない・いまの処理を止める。 */
const START_GB = 30;
const ABORT_GB = 15;
const SCALE_GB = 80;

const percent = (gigabytes: number): string => `${(Math.min(gigabytes, SCALE_GB) / SCALE_GB) * 100}%`;

export function DiskBar({ freeBytes }: { freeBytes: number }) {
  const free = freeBytes / 1e9;
  const level = free < ABORT_GB ? "abort" : free < START_GB ? "hold" : "enough";
  return (
    <section className="disk">
      <h2>ディスクの空き {free.toFixed(1)} GB</h2>
      <div className="disk-bar" data-level={level} aria-hidden="true">
        <div className="disk-free" style={{ width: percent(free) }} />
        <div className="disk-mark disk-mark-abort" style={{ left: percent(ABORT_GB) }}>
          <span>{ABORT_GB}</span>
        </div>
        <div className="disk-mark" style={{ left: percent(START_GB) }}>
          <span>{START_GB}</span>
        </div>
      </div>
      <p className="small">
        {START_GB} GB を下回ると、次のタスクを始めない。
        <br />
        {ABORT_GB} GB を下回ると、いまの処理を止める。
      </p>
    </section>
  );
}
