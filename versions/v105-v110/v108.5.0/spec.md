# v108.5.0 Spec — エラーメッセージ強化

Date: 2026-09-15
Status: DRAFT

---

## Background

v70.4.0 で `ErrorReport` / `suggest_similar_name` を実装した。v108.5.0 では SAP OData 固有の
HTTP エラーコード（401/403/404/429/503）に対応する診断ヒントメッセージのスタブを追加する。

本バージョンはスタブ実装（関数定義 + テスト）のみとし、
compiler/checker エラーレポートへの本統合は後続バージョンで行う。

---

## Goals

1. `error_message_hint` スタブ関数を `fav/src/driver.rs` に追加する。
   - SAP OData エラーコード（u16）を受け取り、診断ヒント文字列を返す。
   - 対応コード: 401 / 403 / 404 / 429 / 503、それ以外はデフォルトメッセージ。
2. `mod v108500_tests` を `driver.rs` に追加し、2 テストで動作確認する。

---

## API / 関数シグネチャ

```rust
/// v108.5.0: エラーメッセージ強化 — SAP OData エラーコードに対応する診断ヒントを返す（スタブ）
/// NOTE: v108.5.0 はスタブ実装。後続バージョンで compiler/checker エラーレポートとの統合予定。
pub fn error_message_hint(error_code: u16) -> &'static str {
    match error_code {
        401 => "Bearer トークンが期限切れの可能性があります。session.create() でトークンを自動更新してください",
        403 => "アクセス権限がありません。SAP ユーザーロールを確認してください",
        404 => "リソースが見つかりません。OData エンティティセット名を確認してください",
        429 => "レート制限に達しました。RateLimiter を使用してリクエストを制御してください",
        503 => "サービスが一時的に利用不可です。RetryPolicy を設定して自動リトライしてください",
        _ => "不明なエラーです。SAP ドキュメントを参照してください",
    }
}
```

### ロードマップのエラーメッセージ例

```
Error E0001: undefined variable `reslt`
  --> pipeline.fav:5:10
  |
5 |   bind x <- reslt
  |             ^^^^^ undefined
  |
  = help: did you mean `result`? (edit distance: 1)
  = note: `result` was defined at line 3
```

```
SAP Error 401: Unauthorized
  = hint: Bearer トークンが期限切れの可能性があります
  = hint: session.create() を使ってトークンを自動更新してください
```

---

## テスト

```rust
#[cfg(test)]
mod v108500_tests {
    #[test]
    fn error_message_hint_function_defined() {
        let src = std::fs::read_to_string("src/driver.rs")
            .expect("src/driver.rs should be readable");
        assert!(
            src.contains("pub fn error_message_hint"),
            "driver.rs should define error_message_hint function"
        );
    }
    #[test]
    fn error_message_hint_sap_401() {
        let hint = super::error_message_hint(401);
        assert!(hint.contains("Bearer"), "401 hint should mention Bearer token");
    }
}
```

---

## Success Criteria

- `error_message_hint` が `fav/src/driver.rs` に存在する
- `cargo test v108500 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,466 passed, 0 failures
- `CHANGELOG.md` に `[v108.5.0]` エントリが存在する
- `versions/current.md` が v108.5.0 を指している
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.5.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.5.0 行が「完了」

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `error_message_hint` 関数追加 + `mod v108500_tests` 追加 |
| `CHANGELOG.md` | v108.5.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | v108.5.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v108.5.0 行を「完了」に更新 |
