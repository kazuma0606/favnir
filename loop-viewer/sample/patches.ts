/** 見本の Worker が返したパッチ。 */

const manifest = (removed: string): string => `diff --git a/fav/Cargo.toml b/fav/Cargo.toml
--- a/fav/Cargo.toml
+++ b/fav/Cargo.toml
${removed}`;

export const PATCHES = {
  /** 見出しの行数が中身と合わない。 */
  broken: manifest(`@@ -41,9 +41,6 @@
 serde = { version = "1", features = ["derive"] }
 serde_json = "1"
-tonic = "0.12"
-prost = "0.13"
-petgraph = "0.6"
 sha2 = "0.10"
`),
  /** 使っている sha2 まで消す。 */
  overreach: manifest(`@@ -41,8 +41,4 @@
 serde = { version = "1", features = ["derive"] }
 serde_json = "1"
-tonic = "0.12"
-prost = "0.13"
-petgraph = "0.6"
-sha2 = "0.10"
 thiserror = "1"
 tokio = { version = "1", features = ["full"] }
`),
  removal: manifest(`@@ -41,8 +41,5 @@
 serde = { version = "1", features = ["derive"] }
 serde_json = "1"
-tonic = "0.12"
-prost = "0.13"
-petgraph = "0.6"
 sha2 = "0.10"
 thiserror = "1"
 tokio = { version = "1", features = ["full"] }
`),
  /** まとめるついでに、テストを 1 件消す。 */
  lostTest: `diff --git a/fav/src/embedded.rs b/fav/src/embedded.rs
new file mode 100644
--- /dev/null
+++ b/fav/src/embedded.rs
@@ -0,0 +1,4 @@
+//! テストで使うファイルの中身。ファイルごとに 1 つだけ埋め込む。
+
+pub static CHANGELOG: &str = include_str!("../../CHANGELOG.md");
+pub static MILESTONE: &str = include_str!("../../MILESTONE.md");
diff --git a/fav/src/lib.rs b/fav/src/lib.rs
--- a/fav/src/lib.rs
+++ b/fav/src/lib.rs
@@ -12,4 +12,6 @@
 pub mod backend;
 pub mod driver;
+#[cfg(test)]
+mod embedded;
 pub mod frontend;
 pub mod middle;
diff --git a/fav/src/driver.rs b/fav/src/driver.rs
--- a/fav/src/driver.rs
+++ b/fav/src/driver.rs
@@ -33517,21 +33517,15 @@
     #[test]
     fn changelog_has_current_version() {
-        let changelog = include_str!("../../CHANGELOG.md");
+        let changelog = crate::embedded::CHANGELOG;
         assert!(changelog.contains("## [v110.0.1]"));
     }
 
-    #[test]
-    fn changelog_mentions_release() {
-        let changelog = include_str!("../../CHANGELOG.md");
-        assert!(changelog.contains("release"));
-    }
-
     #[test]
     fn milestone_is_not_empty() {
-        let milestone = include_str!("../../MILESTONE.md");
+        let milestone = crate::embedded::MILESTONE;
         assert!(!milestone.is_empty());
     }
 
     #[test]
     fn readme_links_to_site() {
         let readme = include_str!("../../README.md");
`,
  dedupe: `diff --git a/fav/src/embedded.rs b/fav/src/embedded.rs
new file mode 100644
--- /dev/null
+++ b/fav/src/embedded.rs
@@ -0,0 +1,4 @@
+//! テストで使うファイルの中身。ファイルごとに 1 つだけ埋め込む。
+
+pub static CHANGELOG: &str = include_str!("../../CHANGELOG.md");
+pub static MILESTONE: &str = include_str!("../../MILESTONE.md");
diff --git a/fav/Cargo.toml b/fav/Cargo.toml
--- a/fav/Cargo.toml
+++ b/fav/Cargo.toml
@@ -8,3 +8,4 @@
 [lib]
 name = "fav"
+path = "src/lib.rs"
 
diff --git a/fav/src/lib.rs b/fav/src/lib.rs
--- a/fav/src/lib.rs
+++ b/fav/src/lib.rs
@@ -12,4 +12,6 @@
 pub mod backend;
 pub mod driver;
+#[cfg(test)]
+mod embedded;
 pub mod frontend;
 pub mod middle;
diff --git a/fav/src/driver.rs b/fav/src/driver.rs
--- a/fav/src/driver.rs
+++ b/fav/src/driver.rs
@@ -33517,17 +33517,17 @@
     #[test]
     fn changelog_has_current_version() {
-        let changelog = include_str!("../../CHANGELOG.md");
+        let changelog = crate::embedded::CHANGELOG;
         assert!(changelog.contains("## [v110.0.1]"));
     }
 
     #[test]
     fn changelog_mentions_release() {
-        let changelog = include_str!("../../CHANGELOG.md");
+        let changelog = crate::embedded::CHANGELOG;
         assert!(changelog.contains("release"));
     }
 
     #[test]
     fn milestone_is_not_empty() {
-        let milestone = include_str!("../../MILESTONE.md");
+        let milestone = crate::embedded::MILESTONE;
         assert!(!milestone.is_empty());
     }
`,
  lockfile: `diff --git a/crates/favnir-wasm/Cargo.lock b/crates/favnir-wasm/Cargo.lock
--- a/crates/favnir-wasm/Cargo.lock
+++ b/crates/favnir-wasm/Cargo.lock
@@ -210,5 +210,5 @@
 
 [[package]]
 name = "fav"
-version = "10.0.0"
+version = "110.0.0"
 dependencies = [
`,
} as const;
