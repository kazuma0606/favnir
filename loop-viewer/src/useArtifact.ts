import { useEffect, useState } from "react";

import type { ArtifactRef } from "./record/wire.ts";

export type Artifact =
  | { readonly state: "none" | "loading" | "missing"; readonly content: null }
  | { readonly state: "ready"; readonly content: string };

const NONE: Artifact = { state: "none", content: null };
const LOADING: Artifact = { state: "loading", content: null };
const MISSING: Artifact = { state: "missing", content: null };

const RETRY_MS = 2000;

// 名前が中身のハッシュなので、一度読めたものは変わらない
const cache = new Map<string, string>();

/** 成果物の中身を読む。参照が無ければ "none"、置き場に無ければ "missing"。 */
export function useArtifact(ref: ArtifactRef | null): Artifact {
  const sha256 = ref?.sha256 ?? null;
  const [missing, setMissing] = useState<string | null>(null);
  const [, setLoaded] = useState<string | null>(null);

  useEffect(() => {
    if (sha256 === null || cache.has(sha256)) return;
    const abort = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function load(target: string): Promise<void> {
      try {
        const response = await fetch(`/api/artifacts/${target}`, { signal: abort.signal });
        if (response.ok) {
          cache.set(target, await response.text());
          setLoaded(target);
          return;
        }
        if (response.status === 404) {
          setMissing(target);
          return;
        }
      } catch {
        // 読み取り口が止まっている。下でもう一度試す
      }
      if (!abort.signal.aborted) timer = setTimeout(() => void load(target), RETRY_MS);
    }

    void load(sha256);
    return () => {
      abort.abort();
      clearTimeout(timer);
    };
  }, [sha256]);

  if (sha256 === null) return NONE;
  const content = cache.get(sha256);
  if (content !== undefined) return { state: "ready", content };
  return missing === sha256 ? MISSING : LOADING;
}
