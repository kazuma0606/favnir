/**
 * 見えない文字を、見える形にする。
 * Worker の書いた文字列には、文字の並ぶ向きを変えて、実際と違う内容に見せる文字も入り得る。
 */

// 制御文字（改行とタブは残す）、向きを変える文字、幅の無い文字
const INVISIBLE = /\r(?!\n)|[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f\u061c\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]/g;

export function visible(text: string): string {
  return text.replace(INVISIBLE, (char) => `\\u{${char.charCodeAt(0).toString(16).toUpperCase().padStart(4, "0")}}`);
}

/** JSON の値の中の文字列すべてに {@link visible} を当てる。 */
export function visibleValue<T>(value: T): T {
  if (typeof value === "string") return visible(value) as T;
  if (Array.isArray(value)) return value.map(visibleValue) as T;
  if (typeof value === "object" && value !== null) {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, visibleValue(item)])) as T;
  }
  return value;
}
