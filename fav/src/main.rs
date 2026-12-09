// Pre-existing lints — suppressed until addressed incrementally.
#![allow(dead_code)]
#![allow(clippy::collapsible_else_if)]
#![allow(clippy::collapsible_if)]
#![allow(clippy::collapsible_match)]
#![allow(clippy::derivable_impls)]
#![allow(clippy::double_ended_iterator_last)]
#![allow(clippy::empty_line_after_doc_comments)]
#![allow(clippy::enum_variant_names)]
#![allow(clippy::if_same_then_else)]
#![allow(clippy::iter_cloned_collect)]
#![allow(clippy::len_zero)]
#![allow(clippy::let_and_return)]
#![allow(clippy::manual_repeat_n)]
#![allow(clippy::manual_split_once)]
#![allow(clippy::manual_strip)]
#![allow(clippy::missing_const_for_thread_local)]
#![allow(clippy::needless_borrow)]
#![allow(clippy::needless_range_loop)]
#![allow(clippy::new_without_default)]
#![allow(clippy::print_literal)]
#![allow(clippy::ptr_arg)]
#![allow(clippy::redundant_closure)]
#![allow(clippy::redundant_field_names)]
#![allow(clippy::redundant_guards)]
#![allow(clippy::redundant_locals)]
#![allow(clippy::single_match)]
#![allow(clippy::too_many_arguments)]
#![allow(clippy::type_complexity)]
#![allow(clippy::unnecessary_lazy_evaluations)]
#![allow(clippy::unnecessary_map_or)]
#![allow(clippy::unnecessary_sort_by)]
#![allow(clippy::unnecessary_to_owned)]
#![allow(clippy::useless_asref)]
#![allow(clippy::useless_conversion)]
#![allow(clippy::while_let_loop)]
#![allow(clippy::explicit_counter_loop)]
#![allow(clippy::fn_to_numeric_cast)]
#![allow(clippy::write_literal)]

mod ast;
mod backend;
mod bench;
mod checker_fav_runner;
mod compiler_fav_runner;
mod emit_python;
mod docs_server;
mod driver;
mod lineage;
mod stdlib_fav_runner;
mod effect_catalog;
mod error_catalog;
mod fmt;
mod frontend;
mod lint;
mod lock;
mod lsp;
mod mcp;
mod middle;
mod notebook;
mod registry;
mod rune_cmd;
mod sap_metadata;
mod infer;
mod suggest;
mod policy;
mod fav_audit;
pub(crate) mod generate_sql;
pub(crate) mod generate_csv;
pub(crate) mod explain_verbose;
mod schemas;
mod incremental;
#[cfg(not(target_arch = "wasm32"))]
mod cache;
mod parallel;
mod profiler;
#[cfg(not(target_arch = "wasm32"))]
mod pushdown;
#[cfg(not(target_arch = "wasm32"))]
mod otel;
#[cfg(not(target_arch = "wasm32"))]
mod arena;
#[cfg(not(target_arch = "wasm32"))]
mod dap;
#[cfg(not(target_arch = "wasm32"))]
mod coverage;
mod std_states;
mod toml;
mod value;
mod debug;
mod doc_math;
mod cluster;
mod checkpoint;
mod k8s;
mod retry;
mod dist_cache;
mod cost_estimate;
mod ai_routing;
mod dist_otel;
mod viz;
mod simulate;
mod proptest;

use driver::{
    cmd_bench, cmd_build, cmd_build_schema, cmd_bundle, cmd_check, cmd_check_with_sample,
    BenchOpts,
    cmd_checkpoint_list, cmd_checkpoint_reset, cmd_checkpoint_set, cmd_checkpoint_show,
    cmd_db_migrate, cmd_db_migrate_rollback, cmd_db_migrate_status, cmd_deploy, cmd_doc,
    cmd_doc_builtins, cmd_doc_site, cmd_doc_serve, cmd_docs,
    cmd_exec, cmd_explain, cmd_explain_code, cmd_explain_compiler, cmd_explain_diff, cmd_explain_error,
    cmd_explain_error_list, cmd_explain_error_list_json, cmd_explain_lineage, cmd_explain_sla, cmd_explain_types, cmd_fmt, cmd_graph,
    cmd_infer, cmd_infer_delta, cmd_infer_iceberg, cmd_infer_postgres, cmd_infer_proto, cmd_infer_snowflake, cmd_install, cmd_install_runes, cmd_lint, cmd_validate, cmd_contract_check, cmd_schema_diff, cmd_schema_migrate, cmd_catalog_push, cmd_catalog_search, cmd_policy_check_file, cmd_policy_list, inject_env_config, cmd_ha_run, cmd_migrate, cmd_upgrade, cmd_new, cmd_new_list,
    cmd_monitor, cmd_profile, cmd_profile_build, cmd_profile_compare, cmd_scaffold, cmd_transpile,
    cmd_certify, generate_enterprise_cert, cmd_marketplace_list, cmd_marketplace_publish, cmd_migrate_dry_run, cmd_migrate_ai, migrate_enterprise_import, cmd_publish, cmd_registry, cmd_repl, cmd_run, cmd_search, cmd_sla_report, cmd_test, cmd_test_enterprise, cmd_watch, cmd_watch2, cmd_learn,
    cmd_sap_ping, cmd_sap_mock, cmd_infer_sap_mock,
    cmd_add, cmd_update, cmd_remove, cmd_login, cmd_info,
    cmd_generate_api, cmd_api_serve,
    cmd_ci_init,
    cmd_generate_error_docs,
};
use rune_cmd::cmd_rune;
use std::process;

// 笏笏 help text (4-6) 笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏笏

const HELP: &str = "\
fav - Favnir language toolchain v36.8.0

USAGE:
    fav <COMMAND> [OPTIONS] [FILE]

COMMANDS:
    run [--db <url>] [file]
                  Parse, type-check, and run a Favnir program.
                  If <file> is omitted, looks for fav.toml and runs src/main.fav.
    build [-o <file>] [--target <fvc|wasm>] [--graphql] [--proto] [file]
                  Parse, type-check, and build a .fvc artifact or .wasm module.
                  With --graphql, generate GraphQL SDL from type/interface declarations.
                  With --proto, generate Protobuf schema from type/interface declarations.
                  If <file> is omitted, looks for fav.toml and builds src/main.fav.
    exec [--db <path>] [--info] <artifact>
                  Execute a .fvc artifact by running its `main` function.
                  With --info, print artifact metadata instead of executing.
    check [--no-warn] [--dir <path>] [--sample <N>] [file]
                  Parse and type-check (no execution).
                  With --no-warn, suppress warning output.
                  With --dir, check all .fav files under the given directory.
                  With --sample N, generate N synthetic rows for the first type and
                  verify the pipeline runs without errors (requires a file argument).
                  If <file> is omitted, checks all .fav files in the project.
    explain [--schema] [--format <text|json>] [--focus <all|fns|stages|seqs|types>] [file]
                  Show VIS / type / effect signatures of all top-level items.
                  With --schema, print SQL CREATE TABLE / CHECK output instead.
                  With --format json, emit structured explain JSON.
                  If <file> is omitted, explains all files in the project.
    explain --lineage [--format <text|json|mermaid|d2|dot|svg>] [file]
                  Static lineage analysis: show Sources / Sinks / Transformations / Pipelines.
                  Extracts DB table names from SQL string literals and DbRead/DbWrite lineage tags.
    docs [file] [--port <n>] [--no-open]
                  Start a local docs server backed by explain JSON and stdlib metadata.
                  If <file> is omitted, serves stdlib-only docs.
    checkpoint <list|show|reset|set> [args]
                  Manage incremental processing checkpoints.
    explain compiler
                  Show the 5-step Favnir compilation pipeline summary.
    explain diff [--format <text|json>] <from> <to>
                  Compare explain metadata across .fav / .json / .fvc inputs.
    bundle [-o <file>] [--entry <name>] [--manifest] [--explain] <file>
                  Build a reachability-trimmed .fvc artifact and optional manifest/explain outputs.
    graph [--format <text|mermaid>] [--focus <flw|fn>] [--entry <name>] [--depth <n>] <file>
                  Show the flow or function dependency graph in text or Mermaid form.
    test [--filter <pattern>] [--fail-fast] [--no-capture] [--coverage] [--html] [--lcov] [--coverage-report <dir>] [file]
                  Run test blocks in .fav / .test.fav / .spec.fav files.
                  With --coverage, print line coverage after tests complete.
                  With --coverage-report <dir>, write coverage report to <dir>/coverage.txt.
                  If <file> is omitted, runs all tests in the project.
    bench [--runs <n>] [--iters <n>] [--warmup <n>] [--filter <pattern>] [--json] [--stream] [file]
                  Run bench blocks in .fav / .bench.fav files.
                  --runs / --iters sets iteration count (default: 100).
                  --warmup sets warmup iterations (default: 5).
                  --json outputs results in JSON format.
                  --stream measures stream pipeline throughput/latency.
                  If <file> is omitted, runs all bench blocks in the project.
    new <name> [--template <script|pipeline|lib>]
                  Create a new project scaffold (default template: script).
    watch [--cmd <check|test|run>] [--dir <path>] [--debounce <ms>] [file]
                  Watch .fav files and re-run the selected command on change.
                  --dir can be specified multiple times to watch extra directories.
                  --debounce sets the debounce delay in milliseconds (default: 80).
    fmt [--check] [file]
                  Format a .fav file in-place (canonical style).
                  With --check, exit 1 if any file would change.
                  If <file> is omitted, formats all .fav files in the project.
    infer [csv_path] [table_name] [--db <conn_str>] [--out <path>] [--name <TypeName>] [--proto <file>]
                  Infer Favnir type definitions from a CSV file or DB table schema.
                  With --proto, infer Favnir definitions from a .proto file.
                  Without --db, infers from csv_path (positional arg).
                  With --db, infers from the given DB connection string.
                  Optionally specify a table name to infer only that table.
                  --out writes output to a file; --out <dir>/ writes one file per table.
                  --name sets the type name for CSV inference (default: Row).
    lint [--warn-only] [file]
                  Run static lint checks (L001-L008) on a .fav file.
                  With --warn-only, always exit 0 (warnings only).
                  If <file> is omitted, lints all .fav files in the project.
    validate --schema <schema.fav> <data.csv> [--export ge] [--output suite.json]
                  Validate CSV data against a schema definition.
                  Checks that all schema fields are present as CSV headers.
                  Comparison is case-sensitive. Argument order is flexible.
                  Exit 0 if valid, exit 1 if any fields are missing.
                  --export ge: export a Great Expectations 0.18.0 suite JSON on success.
                  --output <file>: output path for --export (default: suite.json).
    contract check [dir]
                  Check that all .fav files in contracts/ (or [dir]) contain
                  at least one schema definition.
                  Default directory: ./contracts/
    schema diff <old.fav> <new.fav>
                  Show field-level diff between two schema files.
                  Marks added fields as backward-compatible, removed/type-changed as BREAKING.
    serve <file> [--port <n>] [--token <value>]
                  Start a local REST server from an `api` declaration (default port 8080).
                  --token enables Bearer token auth (also reads FAV_API_TOKEN env var).
                  Each route returns a stub JSON response. See also: fav api-serve (annotation-based).
    api-spec <file> --format openapi [--out <file>]
                  Generate an OpenAPI 3.0 JSON schema from an `api` declaration.
                  Prints to stdout if --out is omitted.
    lsp [--port <n>]
                  Run the Favnir Language Server scaffold.
    mcp           Start MCP server (JSON-RPC over stdin/stdout, protocol 2024-11-05).
    notebook new <name>
                  Create a new notebook (<name>.fav.nb).
    notebook run [--no-cache] <file>
                  Execute all code cells and save outputs.
    notebook serve [--port <n>] [--no-open] <file>
                  Start interactive browser UI (default port 8888).
    notebook export [--out <path>] <file>
                  Export notebook to Markdown.
    notebook check <file>
                  Type-check all code cells without executing.
    migrate [--in-place] [--dry-run] [--check] [--dir <path>] [file]
                  Migrate v1.x code to v2.0.0 syntax (trf→stage, flw→seq).
                  With --in-place, rewrite files directly.
                  With --dry-run, show changes without writing.
                  With --check, exit 1 if any file needs migration (CI use).
    explain-error <code>
                  Show details for a specific error code (e.g. E0213).
    explain-error --list [--format <text|json>]
                  List all known error codes with titles.
                  With --format json, emit structured JSON (for site generation).
    deploy [--target <lambda|docker|ecs|k8s|kubernetes|fly|aws-lambda>] [--env <name>] [--function <name>]
           [--region <r>] [--out-dir <path>] [--dry-run] [--package-only] [--output <zip>] [--tag <tag>]
                  Deploy pipeline to a container or serverless platform.
                  Targets: lambda (AWS Lambda, direct zip upload), docker (Docker image build),
                           ecs (AWS ECS Fargate), k8s (Kubernetes CronJob),
                           fly (Fly.io), aws-lambda (legacy, packages & uploads to S3/Lambda).
                  Generates Dockerfile + platform config in --out-dir (default .fav-deploy/).
    ci init [--out-dir <dir>] [--dry-run]
                  Generate .github/workflows/ci.yml (check + lint + test steps).
    install [<name>] [--force]
                  Install [dependencies] from fav.toml into ./runes/ (Semver deps)
                  or write fav.lock (path/registry deps). Optionally install a single dep by name.
    publish [--name <n>] [--version <v>] [--dry-run] [--force]
                  Publish runes to the local registry (~/.fav/registry/).
    registry [list|search <q>|info <name>]
                  Manage the local Rune registry.
    marketplace list|search <q>|publish --rune <n>
                  Browse, search, and publish Runes on the Favnir Marketplace (v59.4.0+).
    sla report    Generate a SLA compliance report (v59.2.0+).
    certify --level enterprise
                  Check Enterprise 1.0 requirements and generate enterprise-cert.json (v59.6.0+).
    cost-estimate [--provider <name>]
                  Estimate pipeline cost by stage (default provider: aws) (v59.3.0+).
    help          Show this help message

OPTIONS (run / exec):
    --db <path>   SQLite database path (default: :memory:)
                  e.g. --db myapp.db  or  --db :memory:
                  (exec: parsed and reserved; Db.* builtins coming in v0.7.0)

SINGLE-FILE EXAMPLES:
    fav run examples/basic/hello.fav
    fav run --db myapp.db examples/basic/users.fav
    fav build -o dist/app.fvc examples/basic/hello.fav
    fav build --target wasm -o dist/hello.wasm examples/wasm/math_wasm.fav
    fav exec dist/app.fvc
    fav exec --info dist/app.fvc
    fav check examples/pipeline/pipeline.fav
    fav explain examples/basic/users.fav
    fav explain examples/basic/users.fav --format json --focus stages
    fav docs examples/basic/users.fav --port 7777 --no-open
    fav bundle examples/basic/hello.fav --manifest
    fav graph examples/pipeline/abstract_seq_basic.fav --format mermaid
    fav graph examples/basic/hello.fav --focus fn --entry main --depth 2

PROJECT EXAMPLES (requires fav.toml):
    fav run                 # runs src/main.fav
    fav check               # checks all src/**/*.fav
    fav check --dir src     # checks all .fav files under src/
    fav watch --cmd check   # watches project .fav files and re-runs checks
    fav explain             # explains all src/**/*.fav

ERROR CODES (v3.4.0 — E0xxx body):
    E01xx  Syntax / structure errors
    E02xx  Type errors (mismatch, undefined, arity)
    E03xx  Effect errors (undeclared, propagation)
    E05xx  Module errors (import, namespace)
    E09xx  Deprecated keywords (trf→stage, flw→seq, cap→interface)
    Use `fav explain-error <code>` for details on a specific error.
    W001  WASM codegen: unsupported type
    W002  WASM codegen: unsupported expression
    W003  WASM codegen: main signature not supported (must be () -> Unit !Io)
    W004  --db cannot be used with .wasm artifacts
";

const SELF_HOST_STACK_SIZE: usize = 256 * 1024 * 1024;

fn main() {
    // Self-hosted compiler runs recurse deeply through the parser, checker,
    // and VM, so keep the main worker stack aligned with bootstrap tests.
    // In Lambda/constrained environments, use a smaller stack (8 MB) to avoid
    // EAGAIN when spawning threads with large virtual stacks.
    let stack_size = if std::env::var("AWS_LAMBDA_FUNCTION_NAME").is_ok() {
        8 * 1024 * 1024 // 8 MB for Lambda
    } else {
        SELF_HOST_STACK_SIZE
    };
    let builder = std::thread::Builder::new().stack_size(stack_size);
    let handler = builder
        .spawn(|| main_impl())
        .expect("failed to spawn main thread");
    match handler.join() {
        Ok(()) => {}
        Err(_) => std::process::exit(1),
    }
}

fn main_impl() {
    let args: Vec<String> = std::env::args().collect();

    // When invoked as `rune` (symlink / copy), treat all args as `fav rune <args>`.
    let exe_stem = args
        .first()
        .and_then(|p| std::path::Path::new(p).file_stem())
        .and_then(|s| s.to_str())
        .unwrap_or("fav");
    if exe_stem == "rune" {
        cmd_rune(&args[1..]);
        return;
    }

    if args.len() == 1 {
        print_welcome();
        return;
    }

    match args.get(1).map(|s| s.as_str()) {
        Some("help") | Some("--help") | Some("-h") => {
            print!("{}", HELP);
        }

        Some("--version") | Some("-V") => {
            println!("favnir {}", env!("CARGO_PKG_VERSION"));
        }

        // ── v19.7.0: fav compile ──────────────────────────────────────────────
        Some("compile") => {
            let mut out: Option<&str> = None;
            let mut file: Option<&str> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "-o" => {
                        out = Some(args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: -o requires a file path");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    other => {
                        file = Some(other);
                        i += 1;
                    }
                }
            }
            let src = file.unwrap_or_else(|| {
                eprintln!("error: compile requires a source file");
                process::exit(1);
            });
            driver::cmd_compile(src, out);
        }

        Some("run") => {
            // ── v68.2.0: fav run --checkpoint / --resume ──────────────────────
            if args.iter().any(|a| a == "--checkpoint" || a == "--resume") {
                let checkpoint_dir = args.iter().position(|a| a == "--checkpoint")
                    .and_then(|i| args.get(i + 1).map(|s| s.as_str()))
                    .unwrap_or("./checkpoints/");
                let resume_file = args.iter().position(|a| a == "--resume")
                    .and_then(|i| args.get(i + 1).map(|s| s.as_str()))
                    .unwrap_or("");
                let src = args.iter().skip(2)
                    .find(|a| !a.starts_with('-') && a.as_str() != checkpoint_dir && a.as_str() != resume_file)
                    .map(|s| s.as_str())
                    .unwrap_or("pipeline.fav");
                println!("{}", checkpoint::cmd_checkpoint_run(src, checkpoint_dir, resume_file));
                return;
            }
            // ── v68.4.0: fav run --retry-policy ──────────────────────────────
            // 注意: --checkpoint/--resume との同時指定は非サポート（--checkpoint が優先）。
            // --retry-policy は値なしフラグのため src 除外は不要だが、
            // 他の値付きフラグ（例: --checkpoint ./dir）が先行する場合はその値が src に誤検出される可能性がある。
            // スタブ実装段階では単独使用を前提とする。
            if args.iter().any(|a| a == "--retry-policy") {
                let src = args.iter().skip(2)
                    .find(|a| !a.starts_with('-'))
                    .map(|s| s.as_str())
                    .unwrap_or("pipeline.fav");
                println!("{}", retry::cmd_retry_policy(src));
                return;
            }
            // ── v68.5.0: fav run --distributed-cache <url> ───────────────────
            // 注意: --checkpoint/--resume / --retry-policy と同時指定した場合は先行ブランチが優先される。
            // cache_url は redis://... 等 '-' で始まらないため src 除外フィルターに明示的に追加する。
            if args.iter().any(|a| a == "--distributed-cache") {
                let cache_url = match args.iter().position(|a| a == "--distributed-cache")
                    .and_then(|i| args.get(i + 1).map(|s| s.as_str()))
                    .filter(|v| !v.starts_with('-'))
                {
                    Some(v) => v,
                    None => {
                        eprintln!("error: --distributed-cache requires a Redis URL (e.g. redis://localhost:6379)");
                        std::process::exit(1);
                    }
                };
                let src = args.iter().skip(2)
                    .find(|a| !a.starts_with('-') && a.as_str() != cache_url)
                    .map(|s| s.as_str())
                    .unwrap_or("pipeline.fav");
                println!("{}", dist_cache::cmd_distributed_cache(src, cache_url));
                return;
            }
            // ── v68.8.0: fav run --otel-endpoint <url> ───────────────────────
            // 注意: --checkpoint/--retry-policy/--distributed-cache と同時指定した場合は先行ブランチが優先される。
            // otel_endpoint は http://... 等 '-' で始まらないためインデックスベースで除外する。
            if let Some(otel_idx) = args.iter().position(|a| a == "--otel-endpoint") {
                let otel_endpoint = match args.get(otel_idx + 1)
                    .map(|s| s.as_str())
                    .filter(|v| !v.starts_with('-'))
                {
                    Some(v) => v,
                    None => {
                        eprintln!("error: --otel-endpoint requires a URL (e.g. http://tempo:4317)");
                        std::process::exit(1);
                    }
                };
                let mut skip_indices = std::collections::HashSet::new();
                skip_indices.insert(otel_idx + 1);
                let src = args.iter().enumerate().skip(2)
                    .find(|(i, a)| !a.starts_with('-') && !skip_indices.contains(i))
                    .map(|(_, s)| s.as_str())
                    .unwrap_or("pipeline.fav");
                println!("{}", dist_otel::cmd_dist_otel(src, otel_endpoint));
                return;
            }
            // ── v58.6.0: fav run --env <name> ────────────────────────────────
            if let Some(env_idx) = args.iter().position(|a| a == "--env") {
                let env_name = match args.get(env_idx + 1) {
                    Some(v) => v.as_str(),
                    None => {
                        eprintln!("fav run: --env requires a value");
                        std::process::exit(1);
                    }
                };
                // --env と その値（env_idx / env_idx+1）を除いた positional 引数からファイルを取得
                let pipeline_file = args.iter()
                    .enumerate()
                    .skip(2)
                    .filter(|(i, a)| *i != env_idx && *i != env_idx + 1 && !a.starts_with("--"))
                    .map(|(_, a)| a.as_str())
                    .next()
                    .unwrap_or("pipeline.fav");
                let code = inject_env_config(env_name, pipeline_file);
                if code != 0 {
                    std::process::exit(code);
                }
                // v58.x stub: 環境設定の出力のみ行い、実際のパイプライン実行は将来バージョンで統合
                return;
            }
            // ── v58.7.0: fav run --ha --replica <n> ──────────────────────────
            if args.iter().any(|a| a == "--ha") {
                // --ha と --env の同時指定は未サポート（stub 期間中）
                if args.iter().any(|a| a == "--env") {
                    eprintln!("fav run: --ha and --env cannot be combined (use separate commands)");
                    std::process::exit(1);
                }
                let replica_count: u32 = args.iter()
                    .position(|a| a == "--replica")
                    .and_then(|i| args.get(i + 1))
                    .and_then(|v| v.parse::<u32>().ok())
                    .unwrap_or(1);
                let code = cmd_ha_run(replica_count);
                if code != 0 {
                    std::process::exit(code);
                }
                // v58.x stub: HA 設定の出力のみ行い、実際のレプリカ起動は将来バージョンで統合
                return;
            }
            // ── v21.1.0: fav run --debug <file> ──────────────────────────────
            #[cfg(not(target_arch = "wasm32"))]
            if args.iter().any(|a| a == "--debug") {
                let dap_port = args
                    .iter()
                    .position(|a| a == "--dap-port")
                    .and_then(|i| args.get(i + 1))
                    .and_then(|p| p.parse::<u16>().ok())
                    .unwrap_or(5678);
                let file = args
                    .iter()
                    .skip(2)
                    .find(|a| !a.starts_with("--"))
                    .map(|s| s.as_str())
                    .unwrap_or_else(|| {
                        eprintln!("error: fav run --debug requires a file path");
                        process::exit(1);
                    });
                driver::cmd_run_debug(file, dap_port);
                return;
            }
            // ── v19.7.0: fav run --precompiled <path> ────────────────────────
            if args.get(2).map(|s| s.as_str()) == Some("--precompiled") {
                let path = args.get(3).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: --precompiled requires a .favc file path");
                    process::exit(1);
                });
                driver::cmd_run_precompiled(path);
                return;
            }
            // ─────────────────────────────────────────────────────────────────
            // ── v24.0.0: fav run --vm <path> --hex <hex> ─────────────────────
            if args.iter().any(|a| a == "--hex") && !args.iter().any(|a| a == "--vm") {
                eprintln!("error: --hex requires --vm <path>");
                process::exit(1);
            }
            if let Some(vm_pos) = args.iter().position(|a| a == "--vm") {
                let vm_path = args.get(vm_pos + 1).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: --vm requires a path argument");
                    process::exit(1);
                });
                let vm_src = std::fs::read_to_string(vm_path).unwrap_or_else(|e| {
                    eprintln!("error: cannot read {}: {}", vm_path, e);
                    process::exit(1);
                });
                // ── v25.9.0: fav run --vm <path> --compile <src> ─────────────
                if let Some(compile_pos) = args.iter().position(|a| a == "--compile") {
                    let src_path = args.get(compile_pos + 1).map(|s| s.as_str()).unwrap_or_else(|| {
                        eprintln!("error: --compile requires a source path argument");
                        process::exit(1);
                    });
                    let src_text = std::fs::read_to_string(src_path).unwrap_or_else(|e| {
                        eprintln!("error: cannot read {}: {}", src_path, e);
                        process::exit(1);
                    });
                    let tokens = crate::frontend::lexer::Lexer::new(&src_text, src_path)
                        .tokenize()
                        .unwrap_or_else(|e| {
                            eprintln!("error: lex: {:?}", e);
                            process::exit(1);
                        });
                    let program = crate::frontend::parser::Parser::new(tokens)
                        .parse_program()
                        .unwrap_or_else(|e| {
                            eprintln!("error: parse: {:?}", e);
                            process::exit(1);
                        });
                    let artifact = driver::build_artifact_pub(&program);
                    let program_json = driver::build_vm_program_json(&artifact);
                    let result = driver::run_via_vm(&vm_src, &program_json);
                    println!("{}", result);
                    return;
                }
                // ── v24.0.0: fav run --vm <path> --hex <hex> ─────────────────
                let hex_pos = args.iter().position(|a| a == "--hex").unwrap_or_else(|| {
                    eprintln!("error: --vm requires --hex <bytecode_hex> or --compile <src>");
                    process::exit(1);
                });
                let bytecode_hex = args.get(hex_pos + 1).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: --hex requires a hex string argument");
                    process::exit(1);
                });
                match driver::run_with_vm(&vm_src, bytecode_hex, &[]) {
                    Ok(v) => println!("{}", v.display()),
                    Err(e) => {
                        eprintln!("error: {}", e);
                        process::exit(1);
                    }
                }
                return;
            }
            // ─────────────────────────────────────────────────────────────────
            // Parse --db / --legacy / --self-host / --verbose / --trace / --strict-schema flags
            let mut db_path: Option<String> = None;
            let mut legacy = false;
            let mut verbose = false;
            let mut trace = false;
            let mut strict_schema = false;
            let mut audit_log: Option<String> = None;
            let mut no_tap = false;
            let mut legacy_value_repr = false;
            let mut explain_pushdown = false;
            let mut checkpoint_dir: Option<String> = None;
            let mut resume_dir: Option<String> = None;
            // v54.2.0: --watch-diff / --watch-summary
            let mut watch_diff = false;
            let mut watch_summary = false;
            let mut sla_enforce = false;
            let mut file_idx = 2usize;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--db" => {
                        db_path = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --db requires a path argument");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                        file_idx = i;
                    }
                    "--legacy" => {
                        // [deprecated since v9.0.0] Force Rust pipeline (opt-out of Favnir default)
                        legacy = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--self-host" => {
                        // Backward-compat alias: --self-host is now the default,
                        // so this flag is a no-op.
                        i += 1;
                        file_idx = i;
                    }
                    "--verbose" => {
                        verbose = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--trace" => {
                        trace = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--strict-schema" => {
                        strict_schema = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--audit-log" => {
                        audit_log = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --audit-log requires a file path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                        file_idx = i;
                    }
                    "--no-color" => {
                        // Plain text output (default; ANSI color is opt-in in future versions).
                        i += 1;
                        file_idx = i;
                    }
                    "--no-tap" => {
                        // Compile tap/inspect steps as identity (zero cost in production, v16.8.0)
                        no_tap = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--legacy-value-repr" => {
                        // v20.3.0: フォールバック用フラグ（NaN-boxing 移行検証用）
                        legacy_value_repr = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--explain-pushdown" => {
                        // v20.4.0: DuckDB pushdown 適用状況を stderr に出力
                        explain_pushdown = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--checkpoint-dir" => {
                        // v22.1.0: checkpoint ファイルを保存するディレクトリ
                        checkpoint_dir = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --checkpoint-dir requires a directory path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                        file_idx = i;
                    }
                    "--resume" => {
                        // v22.1.0: checkpoint ファイルを読み込んで該当 stage をスキップ
                        resume_dir = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --resume requires a directory path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                        file_idx = i;
                    }
                    "--watch-diff" => {
                        // v54.2.0: show numeric diff between stage outputs
                        watch_diff = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--watch-summary" => {
                        // v54.2.0: print summary of all watched field changes at end
                        watch_summary = true;
                        i += 1;
                        file_idx = i;
                    }
                    "--sla-enforce" => {
                        sla_enforce = true;
                        i += 1;
                        file_idx = i;
                    }
                    _ => break,
                }
            }
            let _ = sla_enforce;
            if watch_diff {
                eprintln!("warning: --watch-diff is not yet fully implemented; flag accepted but field-level diff tracking requires runtime VM hooks (v54.2+)");
            }
            if watch_summary {
                eprintln!("warning: --watch-summary is not yet fully implemented; flag accepted but summary output requires runtime VM hooks (v54.2+)");
            }
            let file = args.get(file_idx).map(|s| s.as_str());
            cmd_run(file, db_path.as_deref(), legacy, verbose, trace, no_tap, legacy_value_repr, explain_pushdown, checkpoint_dir.as_deref(), resume_dir.as_deref(), strict_schema, audit_log.as_deref());
        }

        Some("build") => {
            let mut out: Option<&str> = None;
            let mut target: Option<&str> = None;
            let mut arch: Option<&str> = None; // v71.6.0: --arch <arm64|aarch64>
            let mut file: Option<&str> = None;
            let mut link = false;
            let mut aot_stats = false;
            let mut docker = false;
            let mut dry_run_docker = false; // dry_run_docker: 他アームの dry_run と名前衝突を避けるため独自名
            let mut tag: Option<&str> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--link" => {
                        link = true;
                        i += 1;
                    }
                    "--aot-stats" => {
                        aot_stats = true;
                        i += 1;
                    }
                    "--docker" => {
                        docker = true;
                        i += 1;
                    }
                    "--dry-run" => {
                        dry_run_docker = true;
                        i += 1;
                    }
                    "--tag" => {
                        tag = Some(args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --tag requires a value");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    "--graphql" => {
                        target = Some("graphql");
                        i += 1;
                    }
                    "--proto" => {
                        target = Some("proto");
                        i += 1;
                    }
                    "--schema" => {
                        target = Some("schema");
                        i += 1;
                    }
                    "-o" => {
                        out = Some(args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: -o requires a file path");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    "--target" => {
                        target = Some(args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --target requires a value");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    "--arch" => {
                        // v71.6.0: cross-compile target architecture for --target native
                        arch = Some(args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --arch requires a value (e.g. arm64, aarch64)");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    "--out" => {
                        out = Some(args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --out requires a directory path");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    other => {
                        file = Some(other);
                        i += 1;
                    }
                }
            }
            // v62.7.0: fav.toml の [build] セクションを読み込んで設定を解決する。
            let toml_build = crate::toml::FavToml::load(std::path::Path::new("."))
                .and_then(|t| t.build);
            // v62.7.0: fav.toml [build] を読み込んで設定を解決する。
            // _resolved は将来 cmd_build_basic / cmd_build_link 等に渡す予定（v62.9.0 以降）。
            // --opt-level / --inline-pure-stages CLI フラグは v62.9.0 で追加。
            let _resolved = driver::resolve_build_config(
                target,
                None,
                None,
                out,
                toml_build.as_ref(),
            );
            if dry_run_docker && !docker {
                eprintln!("error: --dry-run requires --docker flag");
                process::exit(1);
            }
            if docker {
                let f = file.unwrap_or_else(|| {
                    eprintln!("error: build --docker requires a source file");
                    process::exit(1);
                });
                let tag_val = tag.unwrap_or("app:latest");
                let src = std::fs::read_to_string(f).unwrap_or_else(|e| {
                    eprintln!("error: cannot read {f}: {e}");
                    process::exit(1);
                });
                if dry_run_docker {
                    println!("{}", driver::cmd_build_docker_dry_run(&src, tag_val));
                } else {
                    println!("{}", driver::cmd_build_docker(&src, tag_val));
                }
            } else if aot_stats {
                let f = file.unwrap_or_else(|| {
                    eprintln!("error: build --aot-stats requires a source file");
                    process::exit(1);
                });
                let src = std::fs::read_to_string(f).unwrap_or_else(|e| {
                    eprintln!("error: cannot read {f}: {e}");
                    process::exit(1);
                });
                let result = driver::cmd_build_aot_stats(&src);
                if result.starts_with("parse error:") {
                    eprintln!("{result}");
                    process::exit(1);
                }
                println!("{result}");
            } else if link {
                let f = file.unwrap_or_else(|| {
                    eprintln!("error: build --link requires a source file");
                    process::exit(1);
                });
                let out_path = out.unwrap_or("a.out");
                let src = std::fs::read_to_string(f).unwrap_or_else(|e| {
                    eprintln!("error: cannot read {f}: {e}");
                    process::exit(1);
                });
                // triple 形式（"-" を含む）の場合に AOT target として使用する。
                // graphql/proto/schema は "-" を含まないため衝突しない。
                let aot_target = match target {
                    Some(t) if t.contains('-') => Some(t),
                    _ => None,
                };
                println!("{}", driver::cmd_build_link_target(&src, out_path, aot_target));
            } else if matches!(target, Some("schema")) {
                let f = file.unwrap_or_else(|| {
                    eprintln!("error: build --schema requires a source file");
                    process::exit(1);
                });
                cmd_build_schema(f, out);
            } else if matches!(target, Some("lambda-api")) {
                let f = file.unwrap_or_else(|| {
                    eprintln!("error: build --target lambda-api requires a source file");
                    process::exit(1);
                });
                let out_dir = out.unwrap_or("lambda-handler");
                driver::cmd_build_lambda_api(f, out_dir);
            } else {
                // v71.6.0: --arch は --target native 専用。他ターゲットで指定された場合に警告する。
                if arch.is_some() && !matches!(target, Some("native")) {
                    eprintln!(
                        "warning: --arch is only effective with --target native; \
                         it will be ignored for target `{}`",
                        target.unwrap_or("fvc")
                    );
                }
                cmd_build(file, out, target, arch);
            }
        }

        Some("exec") => {
            let mut show_info = false;
            let mut db_path: Option<String> = None;
            let mut artifact: Option<&str> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--info" => {
                        show_info = true;
                        i += 1;
                    }
                    "--db" => {
                        db_path = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --db requires a path argument");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    other => {
                        artifact = Some(other);
                        i += 1;
                    }
                }
            }
            let artifact = artifact.unwrap_or_else(|| {
                eprintln!("error: exec requires an artifact path");
                process::exit(1);
            });
            cmd_exec(artifact, show_info, db_path.as_deref());
        }

        Some("check") => {
            let mut no_warn = false;
            let mut legacy_check = false;
            let mut json = false;
            let mut show_types = false;
            let mut show_effects = false;
            let mut show_inference = false;
            let mut explain = false;
            let mut ai_explain = false;
            let mut refresh_schemas = false;
            let mut strict = false;
            let mut ambient = false;
            let mut report = false;
            let mut file: Option<&str> = None;
            let mut dir: Option<&str> = None;
            let mut sample: Option<usize> = None;
            let mut all_mode = false;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--no-warn" => {
                        no_warn = true;
                        i += 1;
                    }
                    "--legacy-check" => {
                        legacy_check = true;
                        i += 1;
                    }
                    "--json" => {
                        json = true;
                        i += 1;
                    }
                    "--show-types" => {
                        show_types = true;
                        i += 1;
                    }
                    "--show-effects" => {
                        show_effects = true;
                        i += 1;
                    }
                    "--show-inference" => {
                        show_inference = true;
                        i += 1;
                    }
                    "--explain" => {
                        explain = true;
                        i += 1;
                    }
                    "--ai-explain" => {
                        ai_explain = true;
                        i += 1;
                    }
                    "--refresh-schemas" => {
                        refresh_schemas = true;
                        i += 1;
                    }
                    "--strict" => {
                        strict = true;
                        i += 1;
                    }
                    "--ambient" => {
                        ambient = true;
                        i += 1;
                    }
                    "--report" => {
                        report = true;
                        i += 1;
                    }
                    "--no-color" => {
                        // Plain text output (default; ANSI color is opt-in in future versions).
                        // Also respected when NO_COLOR env var is set.
                        i += 1;
                    }
                    "--dir" => {
                        dir = Some(args.get(i + 1).map(|s| s.as_str()).unwrap_or_else(|| {
                            eprintln!("error: --dir requires a value");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    "--sample" => {
                        let n_str = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --sample requires a number");
                            process::exit(1);
                        });
                        sample = Some(n_str.parse().unwrap_or_else(|_| {
                            eprintln!("error: --sample value must be a positive integer");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    "--all" => {
                        all_mode = true;
                        i += 1;
                    }
                    other => {
                        file = Some(other);
                        i += 1;
                    }
                }
            }
            if let Some(n) = sample {
                if let Some(f) = file {
                    cmd_check_with_sample(f, n);
                } else {
                    eprintln!("error: --sample requires a file argument");
                    process::exit(1);
                }
            } else if let Some(dir) = dir {
                driver::cmd_check_dir(dir);
            } else if all_mode {
                driver::cmd_check_all(json);
            } else {
                cmd_check(file, no_warn, legacy_check, json, show_types, strict, ambient, report, show_effects, refresh_schemas, show_inference, explain);
                if ai_explain {
                    let path = file.unwrap_or("pipeline.fav");
                    // v72.2.0: 静的ヒントマップのみ（エラーコード自動検出は v72.3.0 以降）
                    eprintln!("note: --ai-explain currently shows E0374 hint regardless of check result");
                    driver::cmd_ai_explain(path, "E0374");
                }
            }
        }

        Some("explain") => {
            if args.get(2).map(|s| s.as_str()) == Some("compiler") {
                cmd_explain_compiler();
                return;
            }
            // v50.3.0: fav explain --error <code> / --list / --list --format json
            if args.iter().any(|a| a == "--error") {
                let mut list   = false;
                let mut format = "text";
                let mut code: Option<&str> = None;
                let mut i = 2usize;
                while i < args.len() {
                    match args[i].as_str() {
                        "--error"  => { i += 1; }
                        "--list"   => { list = true; i += 1; }
                        "--format" => {
                            if i + 1 < args.len() {
                                format = args[i + 1].as_str();
                                i += 2;
                            } else {
                                eprintln!("error: --format requires a value (text|json)");
                                process::exit(1);
                            }
                        }
                        other => { code = Some(other); i += 1; }
                    }
                }
                if format != "text" && format != "json" {
                    eprintln!("error: unknown format `{}` — expected text or json", format);
                    process::exit(1);
                }
                if list {
                    if format == "json" { cmd_explain_error_list_json(); }
                    else                { cmd_explain_error_list(); }
                } else if let Some(c) = code {
                    cmd_explain_error(c);
                } else {
                    eprintln!("error: fav explain --error requires a code (e.g. E0213) or --list");
                    process::exit(1);
                }
                return;
            }
            if args.iter().any(|a| a == "--verbose") {
                let error_code = args.iter().skip(2)
                    .find(|a| !a.starts_with('-'))
                    .map(|s| s.as_str())
                    .unwrap_or("UNKNOWN");
                // NOTE: 位置引数は「ハイフン始まりでないトークン」で検出する単純方式。
                // 将来 `--format json` のような値付きフラグが追加された場合は
                // 名前付きオプション形式（`--code <CODE> --location <LOC>`）への移行を検討すること。
                let location = args.iter().skip(2)
                    .filter(|a| !a.starts_with('-'))
                    .nth(1)
                    .map(|s| s.as_str())
                    .unwrap_or("");
                println!("{}", explain_verbose::explain_verbose(error_code, location));
                return;
            }
            if args.iter().any(|a| a == "--sla") {
                let file = args.iter().skip(2).find(|a| !a.starts_with('-')).map(|s| s.as_str());
                cmd_explain_sla(file);
                return;
            }
            if args.iter().any(|a| a == "--types") {
                let file = args.iter().skip(2).find(|a| !a.starts_with('-')).map(|s| s.as_str());
                cmd_explain_types(file);
                return;
            }
            if args.iter().any(|a| a == "--lineage") {
                let mut format = String::from("text");
                let mut file: Option<&str> = None;
                let mut show_dead = false;
                let mut with_schema = false;
                let mut output_file: Option<String> = None;
                let mut i = 2usize;
                while i < args.len() {
                    match args[i].as_str() {
                        "--lineage" => { i += 1; }
                        "--show-dead" => { show_dead = true; i += 1; }
                        "--with-schema" => { with_schema = true; i += 1; }
                        "--format" => {
                            format = args
                                .get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --format requires a value");
                                    process::exit(1);
                                })
                                .clone();
                            i += 2;
                        }
                        "-o" => {
                            output_file = Some(
                                args.get(i + 1)
                                    .unwrap_or_else(|| {
                                        eprintln!("error: -o requires a file path");
                                        process::exit(1);
                                    })
                                    .clone(),
                            );
                            i += 2;
                        }
                        other => {
                            file = Some(other);
                            i += 1;
                        }
                    }
                }
                cmd_explain_lineage(file, &format, show_dead, with_schema, output_file.as_deref());
                return;
            }
            if args.get(2).map(|s| s.as_str()) == Some("diff") {
                let mut format = String::from("text");
                let mut paths = Vec::new();
                let mut i = 3usize;
                while i < args.len() {
                    match args[i].as_str() {
                        "--format" => {
                            format = args
                                .get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --format requires a value");
                                    process::exit(1);
                                })
                                .clone();
                            i += 2;
                        }
                        other => {
                            paths.push(other.to_string());
                            i += 1;
                        }
                    }
                }
                if paths.len() != 2 {
                    eprintln!("error: explain diff requires <from> and <to>");
                    process::exit(1);
                }
                cmd_explain_diff(&paths[0], &paths[1], &format);
                return;
            }
            let mut schema = false;
            let mut format = String::from("text");
            let mut focus = String::from("all");
            let mut file: Option<&str> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--schema" => {
                        schema = true;
                        i += 1;
                    }
                    "--format" => {
                        format = args
                            .get(i + 1)
                            .unwrap_or_else(|| {
                                eprintln!("error: --format requires a value");
                                process::exit(1);
                            })
                            .clone();
                        i += 2;
                    }
                    "--focus" => {
                        focus = args
                            .get(i + 1)
                            .unwrap_or_else(|| {
                                eprintln!("error: --focus requires a value");
                                process::exit(1);
                            })
                            .clone();
                        i += 2;
                    }
                    other => {
                        file = Some(other);
                        i += 1;
                    }
                }
            }
            // fav explain <code>  e.g. E0018 / W006
            if let Some(code) = args.get(2) {
                let c = code.as_str();
                let is_error_code = c.len() >= 2
                    && (c.starts_with('E') || c.starts_with('W'))
                    && c[1..].chars().all(|ch| ch.is_ascii_digit());
                if is_error_code {
                    cmd_explain_code(c);
                    return;
                }
            }
            cmd_explain(file, schema, &format, &focus);
        }

        Some("docs") => {
            let mut port = 7777u16;
            let mut no_open = false;
            let mut file: Option<&str> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--port" => {
                        let raw = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --port requires a number");
                            process::exit(1);
                        });
                        port = raw.parse::<u16>().unwrap_or_else(|_| {
                            eprintln!("error: --port must be a valid u16");
                            process::exit(1);
                        });
                        i += 2;
                    }
                    "--no-open" => {
                        no_open = true;
                        i += 1;
                    }
                    other => {
                        file = Some(other);
                        i += 1;
                    }
                }
            }
            cmd_docs(file, port, no_open);
        }

        Some("checkpoint") => match args.get(2).map(|s| s.as_str()) {
            Some("list") => cmd_checkpoint_list(),
            Some("show") => {
                let name = args.get(3).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: checkpoint show requires <name>");
                    process::exit(1);
                });
                cmd_checkpoint_show(name);
            }
            Some("reset") => {
                let name = args.get(3).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: checkpoint reset requires <name>");
                    process::exit(1);
                });
                cmd_checkpoint_reset(name);
            }
            Some("set") => {
                let name = args.get(3).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: checkpoint set requires <name> <value>");
                    process::exit(1);
                });
                let value = args.get(4).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: checkpoint set requires <name> <value>");
                    process::exit(1);
                });
                cmd_checkpoint_set(name, value);
            }
            _ => {
                eprintln!("error: checkpoint requires one of list|show|reset|set");
                process::exit(1);
            }
        },

        Some("db") => match args.get(2).map(|s| s.as_str()) {
            Some("migrate") => {
                let db_url = args.get(3).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: db migrate requires <db-url>");
                    process::exit(1);
                });
                let migrations_dir = args.get(4).map(|s| s.as_str()).unwrap_or("migrations");
                if args.iter().any(|a| a == "--status") {
                    cmd_db_migrate_status(db_url, migrations_dir);
                } else if args.iter().any(|a| a == "--rollback") {
                    cmd_db_migrate_rollback(db_url, migrations_dir);
                } else {
                    let dry_run = args.iter().any(|a| a == "--dry-run");
                    cmd_db_migrate(db_url, migrations_dir, dry_run);
                }
            }
            _ => {
                eprintln!("error: db requires 'migrate'");
                process::exit(1);
            }
        },

        Some("bundle") => {
            let mut out: Option<&str> = None;
            let mut entry = String::from("main");
            let mut manifest = false;
            let mut explain = false;
            let mut file: Option<&str> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "-o" => {
                        out = Some(args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: -o requires a file path");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    "--entry" => {
                        entry = args
                            .get(i + 1)
                            .unwrap_or_else(|| {
                                eprintln!("error: --entry requires a name");
                                process::exit(1);
                            })
                            .clone();
                        i += 2;
                    }
                    "--manifest" => {
                        manifest = true;
                        i += 1;
                    }
                    "--explain" => {
                        explain = true;
                        i += 1;
                    }
                    other => {
                        file = Some(other);
                        i += 1;
                    }
                }
            }
            let file = file.unwrap_or_else(|| {
                eprintln!("error: bundle requires a source file");
                process::exit(1);
            });
            cmd_bundle(file, out, &entry, manifest, explain);
        }

        Some("graph") => {
            let mut format = String::from("text");
            let mut focus: Option<String> = None;
            let mut entry: Option<String> = None;
            let mut depth: Option<usize> = None;
            let mut file: Option<&str> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--format" => {
                        format = args
                            .get(i + 1)
                            .unwrap_or_else(|| {
                                eprintln!("error: --format requires a value");
                                process::exit(1);
                            })
                            .clone();
                        i += 2;
                    }
                    "--focus" => {
                        focus = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --focus requires a value");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--entry" => {
                        entry = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --entry requires a value");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--depth" => {
                        let raw = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --depth requires a value");
                            process::exit(1);
                        });
                        depth = Some(raw.parse::<usize>().unwrap_or_else(|_| {
                            eprintln!("error: --depth must be an integer");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    other => {
                        file = Some(other);
                        i += 1;
                    }
                }
            }
            let file = file.unwrap_or_else(|| {
                eprintln!("error: graph requires a source file");
                process::exit(1);
            });
            cmd_graph(file, &format, focus.as_deref(), entry.as_deref(), depth);
        }

        Some("test") => {
            let mut filter: Option<String> = None;
            let mut fail_fast = false;
            let mut no_capture = false;
            let mut coverage = false;
            let mut coverage_html = false;
            let mut coverage_lcov = false;
            let mut coverage_report_dir: Option<String> = None;
            let mut update_snapshots = false;
            let mut file: Option<String> = None;
            let mut watch_mode = false;
            let mut watch_dirs: Vec<String> = Vec::new();
            let mut cases: Option<u64> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--filter" => {
                        filter = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --filter requires a pattern argument");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--fail-fast" => {
                        fail_fast = true;
                        i += 1;
                    }
                    "--no-capture" => {
                        no_capture = true;
                        i += 1;
                    }
                    "--coverage" => {
                        coverage = true;
                        i += 1;
                    }
                    "--html" => {
                        coverage_html = true;
                        i += 1;
                    }
                    "--lcov" => {
                        coverage_lcov = true;
                        i += 1;
                    }
                    "--update-snapshots" => {
                        update_snapshots = true;
                        i += 1;
                    }
                    "--coverage-report" => {
                        coverage_report_dir = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --coverage-report requires a directory");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--cases" => {
                        let n: u64 = args
                            .get(i + 1)
                            .and_then(|s| s.parse().ok())
                            .unwrap_or_else(|| {
                                eprintln!("error: --cases requires a positive integer");
                                process::exit(1);
                            });
                        cases = Some(n);
                        i += 2;
                    }
                    "--suite" => {
                        // NOTE: すべての分岐で process::exit() するため i += 2 は不要（到達不能）
                        let suite = args.get(i + 1).map(|s| s.as_str()).unwrap_or_else(|| {
                            eprintln!("error: --suite requires a value (e.g. --suite enterprise)");
                            process::exit(1);
                        });
                        if suite == "enterprise" {
                            let code = cmd_test_enterprise();
                            process::exit(code);
                        } else {
                            eprintln!("error: unknown suite '{}' (available: enterprise)", suite);
                            process::exit(1);
                        }
                    }
                    "--watch" => {
                        watch_mode = true;
                        i += 1;
                    }
                    other => {
                        file = Some(other.to_string());
                        i += 1;
                    }
                }
            }
            if let Some(n) = cases {
                // SAFETY: setting FORALL_CASES for this process only
                unsafe { std::env::set_var("FORALL_CASES", n.to_string()) };
            }
            if watch_mode {
                let file_for_watch: Option<&str> = if let Some(ref f) = file {
                    let path = std::path::Path::new(f);
                    if path.is_dir() {
                        watch_dirs.push(f.clone());
                        None
                    } else {
                        Some(f.as_str())
                    }
                } else {
                    None
                };
                let dir_refs: Vec<&str> = watch_dirs.iter().map(|s| s.as_str()).collect();
                cmd_watch(file_for_watch, "test", &dir_refs, 80);
                return;
            }
            if (coverage_html || coverage_lcov) && !coverage {
                eprintln!("error: --html/--lcov requires --coverage");
                std::process::exit(1);
            }
            cmd_test(
                file.as_deref(),
                filter.as_deref(),
                fail_fast,
                no_capture,
                coverage,
                coverage_report_dir.as_deref(),
                update_snapshots,
                coverage_html,
                coverage_lcov,
            );
        }

        Some("bench") => {
            // ── v62.5.0: --aot flag → AOT vs VM 比較モード ────────────────────
            if args.iter().any(|a| a == "--aot") {
                let file = args.iter()
                    .skip(2) // args[0]=プログラム名, args[1]="bench" をスキップ
                    .find(|a| !a.starts_with('-'))
                    .map(|s| s.as_str())
                    .unwrap_or_else(|| {
                        eprintln!("error: fav bench --aot requires a source file");
                        process::exit(1);
                    });
                let runs: usize = args.iter()
                    .position(|a| a == "--runs")
                    .and_then(|i| args.get(i + 1))
                    .and_then(|s| s.parse().ok())
                    .unwrap_or(5);
                let src = std::fs::read_to_string(file).unwrap_or_else(|e| {
                    eprintln!("error: cannot read {file}: {e}");
                    process::exit(1);
                });
                let result = driver::cmd_bench_aot_vm(&src, runs, "bench-results.json");
                println!("{result}");
                return;
            }
            // ── v24.3.0: --baseline flag → compare mode ───────────────────────
            if args.iter().any(|a| a == "--baseline") {
                let baseline_path = args.iter().position(|a| a == "--baseline")
                    .and_then(|i| args.get(i + 1))
                    .map(|s| s.as_str())
                    .unwrap_or_else(|| {
                        eprintln!("error: fav bench requires --baseline <path>");
                        process::exit(1);
                    });
                let current_path = args.iter().position(|a| a == "--current")
                    .and_then(|i| args.get(i + 1))
                    .map(|s| s.as_str())
                    .unwrap_or_else(|| {
                        eprintln!("error: fav bench requires --current <path>");
                        process::exit(1);
                    });
                let threshold: f64 = args.iter().position(|a| a == "--threshold")
                    .and_then(|i| args.get(i + 1))
                    .and_then(|s| s.parse().ok())
                    .unwrap_or(5.0);
                let emit_md = args.iter().any(|a| a == "--emit-md");
                let baseline_json = std::fs::read_to_string(baseline_path).unwrap_or_else(|e| {
                    eprintln!("error: cannot read {baseline_path}: {e}");
                    process::exit(1);
                });
                let current_json = std::fs::read_to_string(current_path).unwrap_or_else(|e| {
                    eprintln!("error: cannot read {current_path}: {e}");
                    process::exit(1);
                });
                let (ok, report) = driver::cmd_bench_compare(&baseline_json, &current_json, threshold, emit_md);
                println!("{report}");
                if !ok {
                    process::exit(1);
                }
                return;
            }
            // ── original bench runner ─────────────────────────────────────────
            let mut opts = BenchOpts::default();
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--filter" => {
                        opts.filter = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --filter requires a pattern argument");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--runs" | "--iters" => {
                        let raw = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: {} requires a number", args[i]);
                            process::exit(1);
                        });
                        opts.runs = raw.parse::<u64>().unwrap_or_else(|_| {
                            eprintln!("error: {} must be an integer", args[i]);
                            process::exit(1);
                        });
                        i += 2;
                    }
                    "--warmup" => {
                        let raw = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --warmup requires a number");
                            process::exit(1);
                        });
                        opts.warmup = raw.parse::<u64>().unwrap_or_else(|_| {
                            eprintln!("error: --warmup must be an integer");
                            process::exit(1);
                        });
                        i += 2;
                    }
                    "--json" => {
                        opts.json = true;
                        i += 1;
                    }
                    "--stream" => {
                        opts.stream = true;
                        i += 1;
                    }
                    "--compare" => {
                        opts.compare = Some(args.get(i + 1).cloned().unwrap_or_else(|| {
                            eprintln!("error: --compare requires a path argument");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    "--fail-on-regression" => {
                        opts.fail_on_regression = true;
                        i += 1;
                    }
                    "--all" => {
                        // v70.3.0: --all → built-in intrinsic benchmarks
                        opts.all = true;
                        i += 1;
                    }
                    "--emit-md" => {
                        opts.emit_md = true;
                        i += 1;
                    }
                    "--sap-query" => {
                        // v92.7.0: --sap-query → SAP QueryBuilder ベンチマーク
                        opts.sap_query = true;
                        i += 1;
                    }
                    "--sap" => {
                        // v94.5.0: --sap → SAP Advanced Benchmark Suite
                        opts.sap = true;
                        i += 1;
                    }
                    "--threshold" => {
                        let raw = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --threshold requires a number");
                            process::exit(1);
                        });
                        let t = raw.parse::<f64>().unwrap_or_else(|_| {
                            eprintln!("error: --threshold must be a number");
                            process::exit(1);
                        });
                        if t < 0.0 {
                            eprintln!("error: --threshold must be >= 0");
                            process::exit(1);
                        }
                        opts.threshold = t;
                        i += 2;
                    }
                    other => {
                        opts.file = Some(other.to_string());
                        i += 1;
                    }
                }
            }
            // v70.3.0: --all → built-in intrinsic benchmarks
            if opts.all {
                let all_json = driver::cmd_bench_all();
                if let Some(cp) = opts.compare.as_deref() {
                    let baseline = std::fs::read_to_string(cp).unwrap_or_else(|e| {
                        eprintln!("error: cannot read baseline {cp}: {e}");
                        process::exit(1);
                    });
                    let (ok, report) = driver::cmd_bench_compare(&baseline, &all_json, opts.threshold, opts.emit_md);
                    println!("{report}");
                    if !ok && opts.fail_on_regression {
                        process::exit(1);
                    }
                } else {
                    println!("{all_json}");
                }
            } else {
                let ok = cmd_bench(&opts);
                if !ok && opts.fail_on_regression {
                    process::exit(1);
                }
            }
        }

        // ── v70.7.0: fav self-coverage ───────────────────────────────────────
        Some("self-coverage") => {
            let report = driver::compute_self_coverage();
            println!("{}", driver::format_self_coverage(&report));
        }

        // ── v54.5.0: fav doctor ──────────────────────────────────────────────
        // ── v101.6.0: fav sap-mock ───────────────────────────────────────────────────
        Some("sap-mock") => {
            let port_arg = args.iter().position(|a| a == "--port").and_then(|i| args.get(i + 1));
            let port = match port_arg {
                Some(s) => match s.parse::<u16>() {
                    Ok(p) => p,
                    Err(_) => {
                        eprintln!("error: invalid port '{}' (must be 1–65535)", s);
                        process::exit(1);
                    }
                },
                None => 4004,
            };
            let data_path = "infra/e2e-demo/sap-odata/mock/db.json";
            let result = cmd_sap_mock(port, data_path);
            if !result.is_empty() {
                eprintln!("{}", result);
                process::exit(1);
            }
        }

        // ── v101.5.0: fav sap ping ───────────────────────────────────────────────────
        Some("sap") => {
            let sub = args.get(2).map(|s| s.as_str());
            match sub {
                Some("ping") => {
                    let cwd  = match std::env::current_dir() {
                        Ok(d) => d,
                        Err(e) => {
                            eprintln!("error: cannot determine working directory: {}", e);
                            process::exit(1);
                        }
                    };
                    let toml = crate::toml::FavToml::find_root(&cwd)
                        .and_then(|root| crate::toml::FavToml::load(&root));
                    let sap_cfg = toml.as_ref().and_then(|t| t.sap.as_ref());
                    match sap_cfg {
                        Some(cfg) => print!("{}", cmd_sap_ping(cfg)),
                        None => {
                            eprintln!("error: [sap] section not found in fav.toml");
                            process::exit(1);
                        }
                    }
                }
                _ => {
                    eprintln!("usage: fav sap ping");
                    process::exit(1);
                }
            }
        }

        Some("doctor") => {
            let sap = args.iter().any(|a| a == "--sap");
            if sap {
                let checks = driver::cmd_doctor_sap_run();
                let report = driver::cmd_doctor_sap_collect(&checks);
                println!("{report}");
            } else {
                let checks = driver::cmd_doctor_run();
                let report = driver::cmd_doctor_collect(&checks);
                println!("{report}");
            }
        }

        // ── v54.4.0: fav dq-report ───────────────────────────────────────────
        Some("dq-report") => {
            let audit_log_path = args.iter().position(|a| a == "--audit-log")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or_else(|| {
                    eprintln!("error: fav dq-report requires --audit-log <path>");
                    process::exit(1);
                });
            let audit_log_content = std::fs::read_to_string(audit_log_path).unwrap_or_else(|e| {
                eprintln!("error: cannot read {audit_log_path}: {e}");
                process::exit(1);
            });
            let report = driver::cmd_dq_report_collect(&audit_log_content);
            println!("{report}");
        }

        Some("watch") => {
            // v72.7.0: --on-change フラグがある場合は cmd_watch2 を使用
            // 使用例: fav watch pipeline.fav --on-change "fav check && fav run --dry-run"
            // 注意: --on-change はファイルパスの後に置くこと
            if let Some(pos) = args.iter().position(|a| a == "--on-change") {
                let on_change = match args.get(pos + 1).map(|s| s.as_str()) {
                    Some(v) if !v.is_empty() && !v.starts_with("--") => v,
                    _ => {
                        eprintln!("error: --on-change requires a non-empty command string");
                        process::exit(1);
                    }
                };
                // ファイルパスは args[2] から取得（--on-change より前の位置を想定）
                let file = args.get(2).and_then(|s| {
                    if s.starts_with("--") { None } else { Some(s.as_str()) }
                });
                cmd_watch2(file, on_change, 500);
                return;
            }
            let mut cmd = String::from("check");
            let mut file: Option<String> = None;
            let mut dirs: Vec<String> = Vec::new();
            let mut debounce_ms: u64 = 80;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--cmd" => {
                        cmd = args
                            .get(i + 1)
                            .unwrap_or_else(|| {
                                eprintln!("error: --cmd requires a value");
                                process::exit(1);
                            })
                            .clone();
                        i += 2;
                    }
                    "--dir" => {
                        let d = args
                            .get(i + 1)
                            .unwrap_or_else(|| {
                                eprintln!("error: --dir requires a path");
                                process::exit(1);
                            })
                            .clone();
                        dirs.push(d);
                        i += 2;
                    }
                    "--debounce" => {
                        let raw = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --debounce requires a value");
                            process::exit(1);
                        });
                        debounce_ms = raw.parse::<u64>().unwrap_or(80);
                        i += 2;
                    }
                    other => {
                        file = Some(other.to_string());
                        i += 1;
                    }
                }
            }
            let dir_refs: Vec<&str> = dirs.iter().map(|s| s.as_str()).collect();
            cmd_watch(file.as_deref(), &cmd, &dir_refs, debounce_ms);
        }

        Some("new") => {
            // --list フラグ: テンプレート一覧を表示して終了
            if args.get(2).map(|s| s.as_str()) == Some("--list") {
                cmd_new_list();
                return;
            }
            let name = args.get(2).unwrap_or_else(|| {
                eprintln!("error: new requires a project name");
                eprintln!("  hint: run 'fav new --list' to see available templates");
                process::exit(1);
            });
            let mut template = "script";
            let mut i = 3usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--template" => {
                        template = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --template requires a value");
                            process::exit(1);
                        });
                        i += 2;
                    }
                    other => {
                        eprintln!("error: unexpected argument to new: {}", other);
                        process::exit(1);
                    }
                }
            }
            cmd_new(name, template);
        }

        Some("scaffold") => {
            let sub = args.get(2).map(|s| s.as_str()).unwrap_or_else(|| {
                eprintln!("usage: fav scaffold <stage|seq|postgres-etl|rune> [Name] [flags]");
                process::exit(1);
            });
            let rest: Vec<String> = args[3..].to_vec();
            cmd_scaffold(sub, &rest);
        }

        Some("fmt") => {
            let mut check = false;
            let mut migrate = false;
            let mut file: Option<String> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--check" => {
                        check = true;
                        i += 1;
                    }
                    "--migrate" => {
                        migrate = true;
                        i += 1;
                    }
                    other => {
                        file = Some(other.to_string());
                        i += 1;
                    }
                }
            }
            cmd_fmt(file.as_deref(), check, migrate);
        }

        Some("lint") => {
            let mut warn_only = false;
            let mut deny_warnings = false;
            let mut file: Option<String> = None;
            let mut cli_allow: Vec<String> = Vec::new();
            let mut strict = false; // v61.8.0
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--warn-only" => {
                        warn_only = true;
                        i += 1;
                    }
                    "--deny-warnings" => {
                        deny_warnings = true;
                        i += 1;
                    }
                    "--allow" => {
                        if i + 1 < args.len() {
                            cli_allow.push(args[i + 1].clone());
                            i += 2;
                        } else {
                            i += 1;
                        }
                    }
                    "--strict" => { // v61.8.0
                        strict = true;
                        i += 1;
                    }
                    other => {
                        file = Some(other.to_string());
                        i += 1;
                    }
                }
            }
            cmd_lint(file.as_deref(), warn_only, deny_warnings, cli_allow, strict);
        }

        // fav validate --schema <schema.fav> <data.csv> [--export ge] [--output suite.json]  (v36.4.0, v36.7.0)
        Some("validate") => {
            let mut schema_file: Option<String> = None;
            let mut data_file: Option<String> = None;
            let mut export_fmt: Option<String> = None;
            let mut output_file: Option<String> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--schema" => {
                        i += 1;
                        schema_file = args.get(i).cloned();
                    }
                    "--export" => {
                        i += 1;
                        export_fmt = Some(args.get(i).cloned().unwrap_or_else(|| {
                            eprintln!("error: --export requires a value (e.g. --export ge)");
                            process::exit(1);
                        }));
                    }
                    "--output" => {
                        i += 1;
                        output_file = Some(args.get(i).cloned().unwrap_or_else(|| {
                            eprintln!("error: --output requires a value (e.g. --output suite.json)");
                            process::exit(1);
                        }));
                    }
                    a if !a.starts_with('-') => {
                        data_file = Some(a.to_string());
                    }
                    _ => {}
                }
                i += 1;
            }
            cmd_validate(
                schema_file.as_deref(),
                data_file.as_deref(),
                export_fmt.as_deref(),
                output_file.as_deref(),
            );
        }

        // fav contract check [dir]  (v36.5.0)
        Some("contract") => {
            match args.get(2).map(|s| s.as_str()) {
                Some("check") => {
                    let dir = args.get(3).map(|s| s.as_str());
                    cmd_contract_check(dir);
                }
                sub => {
                    eprintln!(
                        "error: unknown contract subcommand `{}`; expected: check",
                        sub.unwrap_or("(none)")
                    );
                    process::exit(1);
                }
            }
        }

        // fav schema diff <old.fav> <new.fav>  (v36.8.0)
        Some("schema") => {
            match args.get(2).map(|s| s.as_str()) {
                Some("diff") => {
                    let old_file = args.get(3).map(|s| s.as_str());
                    let new_file = args.get(4).map(|s| s.as_str());
                    cmd_schema_diff(old_file, new_file);
                }
                Some("migrate") => {
                    // --from / --to / --data フラグのパース（値欠落は明示エラー）
                    let has_from = args.iter().any(|a| a == "--from");
                    let from = args.windows(2).find(|w| w[0] == "--from")
                        .map(|w| w[1].as_str());
                    if has_from && from.is_none() {
                        eprintln!("error: --from requires a value (e.g., --from v1)");
                        process::exit(1);
                    }
                    let has_to = args.iter().any(|a| a == "--to");
                    let to = args.windows(2).find(|w| w[0] == "--to")
                        .map(|w| w[1].as_str());
                    if has_to && to.is_none() {
                        eprintln!("error: --to requires a value (e.g., --to v2)");
                        process::exit(1);
                    }
                    let has_data = args.iter().any(|a| a == "--data");
                    let data = args.windows(2).find(|w| w[0] == "--data")
                        .map(|w| w[1].as_str());
                    if has_data && data.is_none() {
                        eprintln!("error: --data requires a value (e.g., --data orders.jsonl)");
                        process::exit(1);
                    }
                    std::process::exit(cmd_schema_migrate(
                        from.unwrap_or("v1"),
                        to.unwrap_or("v2"),
                        data.unwrap_or("data.jsonl"),
                    ));
                }
                sub => {
                    eprintln!(
                        "error: unknown subcommand `{}` for `fav schema`\n  usage: fav schema diff <old.fav> <new.fav>\n         fav schema migrate --from <ver> --to <ver> --data <file>",
                        sub.unwrap_or("(none)")
                    );
                    process::exit(1);
                }
            }
        }

        // fav catalog push / search (v58.4.0)
        Some("catalog") => {
            match args.get(2).map(|s| s.as_str()) {
                Some("push") => {
                    let has_catalog = args.iter().any(|a| a == "--catalog");
                    let catalog_url = args.windows(2).find(|w| w[0] == "--catalog")
                        .map(|w| w[1].as_str());
                    // --catalog フラグあり・値なしはエラー。フラグ自体の省略は
                    // 意図的にデフォルト URL (datahub://localhost:8080) へフォールバックする。
                    if has_catalog && catalog_url.is_none() {
                        eprintln!("error: --catalog requires a value (e.g., --catalog datahub://localhost:8080)");
                        process::exit(1);
                    }
                    std::process::exit(cmd_catalog_push(
                        catalog_url.unwrap_or("datahub://localhost:8080"),
                    ));
                }
                Some("search") => {
                    let query = args.get(3).map(|s| s.as_str()).unwrap_or("");
                    std::process::exit(cmd_catalog_search(query));
                }
                // v103.2.0: fav catalog list <file>
                Some("list") => {
                    let file = args.get(3).map(String::as_str).unwrap_or_else(|| {
                        eprintln!("usage: fav catalog list <file.fav>");
                        std::process::exit(1);
                    });
                    driver::cmd_catalog_list(file);
                }
                // v103.5.0: fav catalog diff --product <Name> --from <old.fav> --to <new.fav>
                Some("diff") => {
                    let product = args.windows(2)
                        .find(|w| w[0] == "--product")
                        .map(|w| w[1].as_str())
                        .unwrap_or_else(|| {
                            eprintln!("usage: fav catalog diff --product <Name> --from <old.fav> --to <new.fav>");
                            std::process::exit(1);
                        });
                    let from_file = args.windows(2)
                        .find(|w| w[0] == "--from")
                        .map(|w| w[1].as_str())
                        .unwrap_or_else(|| {
                            eprintln!("usage: fav catalog diff --product <Name> --from <old.fav> --to <new.fav>");
                            std::process::exit(1);
                        });
                    let to_file = args.windows(2)
                        .find(|w| w[0] == "--to")
                        .map(|w| w[1].as_str())
                        .unwrap_or_else(|| {
                            eprintln!("usage: fav catalog diff --product <Name> --from <old.fav> --to <new.fav>");
                            std::process::exit(1);
                        });
                    driver::cmd_catalog_diff(product, from_file, to_file);
                }
                // v103.6.0: fav catalog export <file.fav> [--out <output.json>]
                Some("export") => {
                    let file = args.iter().skip(3).find(|a| !a.starts_with('-'))
                        .map(String::as_str)
                        .unwrap_or_else(|| {
                            eprintln!("usage: fav catalog export <file.fav> [--out <output.json>]");
                            std::process::exit(1);
                        });
                    let out_path = args.windows(2)
                        .find(|w| w[0] == "--out")
                        .map(|w| w[1].as_str());
                    driver::cmd_catalog_export(file, out_path);
                }
                sub => {
                    eprintln!(
                        "error: unknown subcommand `{}` for `fav catalog`\n  usage: fav catalog push --catalog <url>\n         fav catalog search <query>\n         fav catalog list <file.fav>\n         fav catalog diff --product <Name> --from <old.fav> --to <new.fav>\n         fav catalog export <file.fav> [--out <output.json>]",
                        sub.unwrap_or("(none)")
                    );
                    process::exit(1);
                }
            }
        }

        // v103.3.0: fav mesh validate <file>
        // v103.4.0: fav mesh check-sla <file> [--product <Name>]
        Some("mesh") => {
            let sub = args.get(2).map(String::as_str).unwrap_or("");
            match sub {
                "validate" => {
                    let file = args.get(3).map(String::as_str).unwrap_or_else(|| {
                        eprintln!("usage: fav mesh validate <file.fav>");
                        std::process::exit(1);
                    });
                    driver::cmd_mesh_validate(file);
                }
                "check-sla" => {
                    let file = args.iter().skip(3).find(|a| !a.starts_with('-'))
                        .map(String::as_str)
                        .unwrap_or_else(|| {
                            eprintln!("usage: fav mesh check-sla <file.fav> [--product <Name>]");
                            std::process::exit(1);
                        });
                    let product = args.windows(2)
                        .find(|w| w[0] == "--product")
                        .map(|w| w[1].as_str());
                    driver::cmd_mesh_check_sla(file, product);
                }
                _ => {
                    eprintln!("unknown mesh subcommand '{sub}'; supported: validate, check-sla");
                    std::process::exit(1);
                }
            }
        }

        Some("cluster") => {
            if args.iter().any(|a| a == "--help" || a == "-h") {
                print!("{}", cluster::CLUSTER_HELP);
                return;
            }
            let cluster_file = match args.iter().position(|a| a == "--cluster") {
                Some(i) => match args.get(i + 1).map(|s| s.as_str()) {
                    Some(v) if !v.starts_with('-') => v,
                    _ => {
                        eprintln!("error: --cluster requires a workers.yaml path");
                        process::exit(1);
                    }
                },
                None => {
                    eprintln!("error: fav cluster requires --cluster <workers.yaml>");
                    process::exit(1);
                }
            };
            let partition_by = args.iter().position(|a| a == "--partition-by")
                .and_then(|i| args.get(i + 1).map(|s| s.as_str()))
                .unwrap_or("default");
            let src = args.iter().skip(2)
                .find(|a| !a.starts_with('-') && a.as_str() != cluster_file && a.as_str() != partition_by)
                .map(|s| s.as_str())
                .unwrap_or("");
            if src.is_empty() {
                eprintln!("error: fav cluster requires a <pipeline.fav> argument");
                process::exit(1);
            }
            println!("{}", cluster::cmd_cluster_run(src, cluster_file, partition_by));
        }

        Some("doc") => {
            // fav doc --builtins [--format json|markdown] [--out <file>]
            if args.iter().any(|a| a == "--builtins") {
                if args.iter().any(|a| a == "--math") {
                    eprintln!("error: --math cannot be combined with --builtins");
                    process::exit(1);
                }
                let format = args.windows(2)
                    .find(|w| w[0] == "--format")
                    .map(|w| w[1].as_str())
                    .unwrap_or("markdown");
                let out = args.windows(2)
                    .find(|w| w[0] == "--out")
                    .map(|w| w[1].as_str());
                cmd_doc_builtins(format, out);
                return;
            }
            // fav doc --math [--format md|html|mdx] [path]
            if args.iter().any(|a| a == "--math") {
                if args.iter().any(|a| a == "--help" || a == "-h") {
                    print!("{}", doc_math::DOC_MATH_HELP);
                    return;
                }
                let format = args.windows(2)
                    .find(|w| w[0] == "--format")
                    .map(|w| w[1].as_str())
                    .unwrap_or("markdown");
                let path = match args.iter().skip(2).find(|a| !a.starts_with('-')).map(|s| s.as_str()) {
                    Some(p) => p,
                    None => {
                        eprintln!("error: fav doc --math requires a <file> argument");
                        process::exit(1);
                    }
                };
                println!("{}", doc_math::cmd_doc_math(path, format));
                return;
            }
            // fav doc --serve [path] [--port N] [--no-open]
            if args.iter().any(|a| a == "--serve") {
                let port = args.windows(2)
                    .find(|w| w[0] == "--port")
                    .and_then(|w| w[1].parse::<u16>().ok())
                    .unwrap_or(8080);
                let no_open = args.iter().any(|a| a == "--no-open");
                let mut path = ".".to_string();
                let mut i = 2usize;
                while i < args.len() {
                    match args[i].as_str() {
                        "--serve" | "--no-open" => { i += 1; }
                        "--port" => { i += 2; }
                        other if !other.starts_with("--") => {
                            path = other.to_string();
                            break;
                        }
                        _ => { i += 1; }
                    }
                }
                cmd_doc_serve(&path, port, no_open);
                return;
            }
            let format = args.windows(2)
                .find(|w| w[0] == "--format")
                .map(|w| w[1].clone())
                .unwrap_or_else(|| "markdown".to_string());
            let mut path = ".".to_string();
            let mut out_dir = "docs".to_string();
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--format" => { i += 2; }
                    "--out" => {
                        out_dir = args
                            .get(i + 1)
                            .unwrap_or_else(|| {
                                eprintln!("error: --out requires a directory path");
                                process::exit(1);
                            })
                            .clone();
                        i += 2;
                    }
                    other if !other.starts_with("--") => {
                        path = other.to_string();
                        i += 1;
                    }
                    _ => { i += 1; }
                }
            }
            match format.as_str() {
                "site" | "html" => cmd_doc_site(&path, &out_dir),
                _ => cmd_doc(&path, &out_dir),
            }
        }

        Some("spec") => {
            // ── v24.1.0: fav spec [--format markdown|html] ───────────────
            let format = if let Some(pos) = args.iter().position(|a| a == "--format") {
                args.get(pos + 1).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: --format requires markdown or html");
                    process::exit(1);
                })
            } else {
                "markdown"
            };
            println!("{}", driver::cmd_spec(format));
        }

        Some("transpile") => {
            let targs: Vec<String> = args[2..].to_vec();
            cmd_transpile(&targs);
        }

        Some("repl") => {
            cmd_repl();
        }

        Some("learn") => {
            cmd_learn();
        }

        Some("profile") => {
            let mut path = String::new();
            let mut format = "text".to_string();
            let mut runs: usize = 1;
            let mut stage_filter: Option<String> = None;
            let mut out: Option<String> = None;
            let mut compare: Option<String> = None;
            let mut build = false;
            let mut interactive = false;
            let mut i = 2usize;
            while i < args.len() {
                let arg = args[i].as_str();
                if let Some(v) = arg.strip_prefix("--format=") {
                    format = v.to_string(); i += 1;
                } else if arg == "--format" {
                    format = args.get(i + 1).cloned().unwrap_or_default(); i += 2;
                } else if let Some(v) = arg.strip_prefix("--runs=") {
                    runs = v.parse().unwrap_or(1); i += 1;
                } else if arg == "--runs" {
                    runs = args.get(i + 1).and_then(|s| s.parse().ok()).unwrap_or(1); i += 2;
                } else if let Some(v) = arg.strip_prefix("--stage=") {
                    stage_filter = Some(v.to_string()); i += 1;
                } else if arg == "--stage" {
                    stage_filter = args.get(i + 1).cloned(); i += 2;
                } else if let Some(v) = arg.strip_prefix("--out=") {
                    out = Some(v.to_string()); i += 1;
                } else if arg == "--out" {
                    out = args.get(i + 1).cloned(); i += 2;
                } else if let Some(v) = arg.strip_prefix("--compare=") {
                    compare = Some(v.to_string()); i += 1;
                } else if arg == "--compare" {
                    compare = args.get(i + 1).cloned(); i += 2;
                } else if arg == "--build" {
                    build = true; i += 1;
                } else if arg == "--interactive" {
                    interactive = true; i += 1;
                } else {
                    path = arg.to_string(); i += 1;
                }
            }
            if interactive && args.iter().any(|a| a == "--help" || a == "-h") {
                print!("{}", profiler::interactive::INTERACTIVE_HELP);
                return;
            }
            if path.is_empty() {
                if compare.is_some() {
                    eprintln!("error: profile --compare requires a .fav file path");
                } else if build {
                    eprintln!("error: profile --build requires a .fav file path");
                } else {
                    eprintln!("error: profile requires a .fav file");
                }
                process::exit(1);
            }
            if interactive {
                println!("{}", profiler::interactive::cmd_profile_interactive(&path));
            } else if let Some(ref v) = compare {
                if build {
                    eprintln!("error: --compare and --build cannot be used together");
                    process::exit(1);
                }
                cmd_profile_compare(v, &path);
            } else if build {
                cmd_profile_build(&path);
            } else {
                cmd_profile(&path, &format, runs, stage_filter.as_deref(), out.as_deref());
            }
        }

        Some("monitor") => cmd_monitor(&args),

        Some("infer") => {
            let mut proto_path: Option<String> = None;
            let mut csv_path: Option<String> = None;
            let mut table_name: Option<String> = None;
            let mut db_conn: Option<String> = None;
            let mut out_path: Option<String> = None;
            let mut type_name: Option<String> = None;
            let mut from_source: Option<String> = None;
            let mut path_arg: Option<String> = None;
            let mut catalog_arg: Option<String> = None;
            let mut sap_metadata_url: Option<String> = None;
            let mut sap_service_name: Option<String> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--proto" => {
                        proto_path = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --proto requires a file path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--db" => {
                        db_conn = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --db requires a connection string");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--out" => {
                        out_path = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --out requires a path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--name" => {
                        type_name = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --name requires a type name");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--from" => {
                        from_source = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --from requires a source name");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--table" => {
                        table_name = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --table requires a table name");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--path" => {
                        path_arg = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --path requires a path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--file" => {
                        path_arg = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --file requires a path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--catalog" => {
                        catalog_arg = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --catalog requires a catalog URL");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--sap-metadata" => {
                        sap_metadata_url = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --sap-metadata requires a URL");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--sap-service-name" => {
                        sap_service_name = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --sap-service-name requires a service name");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    other => {
                        // First positional: csv_path (or table if --db already set)
                        if db_conn.is_some() && csv_path.is_none() {
                            table_name = Some(other.to_string());
                        } else {
                            csv_path = Some(other.to_string());
                        }
                        i += 1;
                    }
                }
            }
            if let Some(proto_path) = proto_path {
                cmd_infer_proto(&proto_path, out_path.as_deref());
                return;
            }
            if from_source.as_deref() == Some("snowflake") {
                let table = table_name.as_deref().unwrap_or_else(|| {
                    eprintln!("error: --from snowflake requires --table <name>");
                    process::exit(1);
                });
                cmd_infer_snowflake(table, out_path.as_deref());
                return;
            }
            if from_source.as_deref() == Some("postgres") {
                let table = table_name.as_deref().unwrap_or_else(|| {
                    eprintln!("error: --from postgres requires --table <name>");
                    process::exit(1);
                });
                cmd_infer_postgres(table, out_path.as_deref());
                return;
            }
            if from_source.as_deref() == Some("delta") {
                let path = path_arg.as_deref().unwrap_or_else(|| {
                    eprintln!("error: --from delta requires --path <path>");
                    process::exit(1);
                });
                cmd_infer_delta(path, out_path.as_deref());
                return;
            }
            if from_source.as_deref() == Some("iceberg") {
                let catalog = catalog_arg.as_deref().unwrap_or_else(|| {
                    eprintln!("error: --from iceberg requires --catalog <url>");
                    process::exit(1);
                });
                let table = table_name.as_deref().unwrap_or_else(|| {
                    eprintln!("error: --from iceberg requires --table <name>");
                    process::exit(1);
                });
                cmd_infer_iceberg(catalog, table, out_path.as_deref());
                return;
            }
            if from_source.as_deref() == Some("sap-mock") {
                let file = path_arg.as_deref().unwrap_or_else(|| {
                    eprintln!("error: --from sap-mock requires --file <json_path>");
                    process::exit(1);
                });
                let entity = table_name.as_deref().unwrap_or("BusinessPartner");
                cmd_infer_sap_mock(file, entity, out_path.as_deref());
                return;
            }
            if from_source.as_deref() == Some("sap") {
                // NOTE: _url は v96.5.0 時点ではスタブ。将来 $metadata XML 取得に使用する。
                let _url = sap_metadata_url.as_deref().unwrap_or("");
                let service = sap_service_name.as_deref().unwrap_or("");
                let header = crate::sap_metadata::generate_custom_service_header(service);
                if let Some(out) = out_path.as_deref() {
                    std::fs::write(out, header).unwrap_or_else(|e| {
                        eprintln!("error: failed to write output file '{}': {}", out, e);
                        process::exit(1);
                    });
                } else {
                    print!("{}", header);
                }
                return;
            }
            cmd_infer(
                csv_path.as_deref(),
                db_conn.as_deref(),
                table_name.as_deref(),
                out_path.as_deref(),
                type_name.as_deref(),
            );
        }

        Some("migrate") => {
            let mut in_place = false;
            let mut dry_run = false;
            let mut check = false;
            let mut from_effects = false;
            let mut ai_mode = false;
            let mut interactive = false;
            let mut output_path: Option<String> = None;
            let mut dir: Option<String> = None;
            let mut file: Option<String> = None;
            let mut from_version: Option<String> = None;
            let mut to_version: Option<String> = None;
            let mut config_file: Option<String> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--ai" => {
                        ai_mode = true;
                        i += 1;
                    }
                    "--interactive" => {
                        interactive = true;
                        i += 1;
                    }
                    "--output" => {
                        output_path = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --output requires a file path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--in-place" => {
                        in_place = true;
                        i += 1;
                    }
                    "--dry-run" => {
                        dry_run = true;
                        i += 1;
                    }
                    "--check" => {
                        check = true;
                        i += 1;
                    }
                    "--from-effects" => {
                        from_effects = true;
                        i += 1;
                    }
                    "--dir" => {
                        dir = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --dir requires a path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--from" => {
                        from_version = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --from requires a version argument");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--to" => {
                        to_version = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --to requires a version argument");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--config" => {
                        config_file = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --config requires a file path argument");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    other => {
                        file = Some(other.to_string());
                        i += 1;
                    }
                }
            }
            if ai_mode {
                let src_path = file.as_deref().unwrap_or("src/pipeline.fav");
                let src = std::fs::read_to_string(src_path).unwrap_or_else(|e| {
                    eprintln!("error: cannot read {}: {}", src_path, e);
                    process::exit(1);
                });
                cmd_migrate_ai(&src, output_path.as_deref(), dry_run, interactive);
                return;
            }
            if to_version.as_deref() == Some("enterprise") {
                if dry_run {
                    print!("{}", cmd_migrate_dry_run());
                    return;
                } else if in_place {
                    if let Some(path) = &file {
                        match std::fs::read_to_string(path) {
                            Ok(src) => {
                                let fixed = migrate_enterprise_import(&src);
                                if let Err(e) = std::fs::write(path, &fixed) {
                                    eprintln!("error: {e}");
                                    process::exit(1);
                                }
                                println!("[fixed] {path}");
                            }
                            Err(e) => {
                                eprintln!("error: {e}");
                                process::exit(1);
                            }
                        }
                        return;
                    }
                }
            }
            cmd_migrate(
                file.as_deref(), in_place, dry_run, check, dir.as_deref(), from_effects,
                from_version.as_deref(), to_version.as_deref(), config_file.as_deref(),
            );
        }

        Some("certify") => {
            let mut level: Option<String> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--level" => {
                        level = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --level requires an argument");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    _ => { i += 1; }
                }
            }
            match level.as_deref() {
                Some("enterprise") => {
                    print!("{}", cmd_certify());
                    let cert = generate_enterprise_cert();
                    if let Err(e) = std::fs::write("enterprise-cert.json", &cert) {
                        eprintln!("warning: could not write enterprise-cert.json: {e}");
                    } else {
                        println!("Certificate written to enterprise-cert.json");
                    }
                }
                None => {
                    eprintln!("error: --level is required. Use: fav certify --level enterprise");
                    process::exit(1);
                }
                Some(other) => {
                    eprintln!("error: unknown --level '{other}'. Use: --level enterprise");
                    process::exit(1);
                }
            }
        }

        Some("upgrade") => {
            let arg_refs: Vec<&str> = args[2..].iter().map(|s| s.as_str()).collect();
            match cmd_upgrade(&arg_refs) {
                Ok(msg) => println!("{}", msg),
                Err(e) => {
                    eprintln!("{}", e);
                    process::exit(1);
                }
            }
        }

        Some("explain-error") => {
            let mut list = false;
            let mut format = "text";
            let mut code: Option<&str> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--list" => {
                        list = true;
                        i += 1;
                    }
                    "--format" => {
                        if i + 1 < args.len() {
                            format = args[i + 1].as_str();
                            i += 2;
                        } else {
                            eprintln!("error: --format requires a value (text|json)");
                            process::exit(1);
                        }
                    }
                    other => {
                        code = Some(other);
                        i += 1;
                    }
                }
            }
            if list {
                if format == "json" {
                    cmd_explain_error_list_json();
                } else {
                    cmd_explain_error_list();
                }
            } else if let Some(c) = code {
                cmd_explain_error(c);
            } else {
                eprintln!("error: explain-error requires a code (e.g. E0213) or --list");
                process::exit(1);
            }
        }

        Some("generate-error-docs") => {
            let out_dir = args.get(2).map(|s| s.as_str()).unwrap_or("site/content/docs/errors");
            cmd_generate_error_docs(out_dir);
        }

        Some("install") => {
            let mut pkg_name: Option<String> = None;
            let mut force = false;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--force" => {
                        force = true;
                        i += 1;
                    }
                    other if !other.starts_with('-') => {
                        pkg_name = Some(other.to_string());
                        i += 1;
                    }
                    other => {
                        eprintln!("error: unexpected install argument `{}`", other);
                        process::exit(1);
                    }
                }
            }
            cmd_install(pkg_name.as_deref(), force);
        }

        Some("install-rune") => {
            let pkg_name = args.get(2).map(|s| s.as_str());
            cmd_install_runes(pkg_name);
        }

        Some("publish") => {
            let mut name_override: Option<String> = None;
            let mut version_override: Option<String> = None;
            let mut dry_run = false;
            let mut force = false;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--name" => {
                        name_override = args.get(i + 1).cloned();
                        i += 2;
                    }
                    "--version" => {
                        version_override = args.get(i + 1).cloned();
                        i += 2;
                    }
                    "--dry-run" => {
                        dry_run = true;
                        i += 1;
                    }
                    "--force" => {
                        force = true;
                        i += 1;
                    }
                    other => {
                        eprintln!("error: unexpected publish argument `{}`", other);
                        process::exit(1);
                    }
                }
            }
            cmd_publish(
                name_override.as_deref(),
                version_override.as_deref(),
                dry_run,
                force,
            );
        }

        Some("registry") => {
            let subcommand = args.get(2).map(|s| s.as_str());
            let sub_args: Vec<String> = args.iter().skip(3).cloned().collect();
            cmd_registry(subcommand, &sub_args);
        }

        Some("debug") => {
            if args.iter().any(|a| a == "--replay") {
                let trace = args.iter().skip(2).find(|a| !a.starts_with('-')).map(|s| s.as_str()).unwrap_or("");
                println!("{}", debug::cmd_debug_replay(trace, &args));
            } else {
                let file = args.get(2).map(|s| s.as_str()).unwrap_or("");
                let rest: Vec<String> = args.iter().skip(3).cloned().collect();
                println!("{}", debug::cmd_debug(file, &rest));
            }
        }

        Some("viz") => {
            let file = args.get(2).map(|s| s.as_str()).unwrap_or("");
            let rest: Vec<String> = args.iter().skip(3).cloned().collect();
            println!("{}", viz::cmd_viz(file, &rest));
        }

        Some("simulate") => {
            if args.iter().any(|a| a == "--help" || a == "-h") {
                print!("{}", simulate::SIMULATE_HELP);
            } else {
                let file = args.get(2).map(|s| s.as_str()).unwrap_or("");
                let rest: Vec<String> = args.iter().skip(3).cloned().collect();
                println!("{}", simulate::cmd_simulate(file, &rest));
            }
        }

        Some("proptest") => {
            if args.iter().any(|a| a == "--help" || a == "-h") {
                print!("{}", proptest::PROPTEST_HELP);
            } else {
                let file = args.get(2).map(|s| s.as_str()).unwrap_or("");
                let rest: Vec<String> = args.iter().skip(3).cloned().collect();
                println!("{}", proptest::cmd_proptest(file, &rest));
            }
        }

        Some("suggest") => {
            if args.iter().any(|a| a == "--help" || a == "-h") {
                print!("{}", suggest::SUGGEST_PROFILE_HELP);
            } else if let Some(pos) = args.iter().position(|a| a == "--from-profile") {
                let profile_path = match args.get(pos + 1).map(|s| s.as_str()) {
                    Some(p) if !p.starts_with('-') => p,
                    _ => {
                        eprintln!("fav suggest error: --from-profile requires a path argument");
                        std::process::exit(1);
                    }
                };
                let src = args.iter().skip(2)
                    .find(|a| !a.starts_with('-'))
                    .map(|s| s.as_str())
                    .unwrap_or("");
                println!("{}", suggest::cmd_suggest_profile(src, profile_path));
            } else {
                let error_code = args.get(2).map(|s| s.as_str()).unwrap_or("E0001");
                let location   = args.get(3).map(|s| s.as_str()).unwrap_or("");
                if let Err(e) = suggest::cmd_suggest(error_code, location) {
                    eprintln!("fav suggest error: {}", e);
                    std::process::exit(1);
                }
            }
        }

        Some("policy") => {
            let sub = args.get(2).map(|s| s.as_str()).unwrap_or("check");
            let ci_mode = args.iter().any(|a| a == "--ci");
            if sub == "check" {
                // v58.5.0: --policy-dir フラグがあれば拡張チェックを呼ぶ
                let policy_dir_idx = args.iter().position(|a| a == "--policy-dir");
                if let Some(idx) = policy_dir_idx {
                    let policy_dir = match args.get(idx + 1) {
                        Some(v) => v.as_str(),
                        None => {
                            eprintln!("fav policy check: --policy-dir requires a value");
                            std::process::exit(1);
                        }
                    };
                    // --policy-dir より前後どちらにあっても正しく取得するため
                    // "--" で始まらない最初の positional 引数を探す
                    let pipeline_file = args.iter()
                        .skip(3) // fav, policy, check をスキップ
                        .find(|a| !a.starts_with("--"))
                        .map(|s| s.as_str())
                        .unwrap_or("pipeline.fav");
                    let code = cmd_policy_check_file(pipeline_file, policy_dir);
                    if code != 0 {
                        std::process::exit(code);
                    }
                } else {
                    // --policy-dir なし → 既存の policy::cmd_policy_check にフォールバック
                    if let Err(e) = policy::cmd_policy_check(ci_mode) {
                        eprintln!("fav policy error: {}", e);
                        std::process::exit(1);
                    }
                }
            } else if sub == "list" {
                // v58.5.0: fav policy list --policy-dir <dir>
                let policy_dir_idx = args.iter().position(|a| a == "--policy-dir");
                let policy_dir = if let Some(idx) = policy_dir_idx {
                    match args.get(idx + 1) {
                        Some(v) => v.as_str(),
                        None => {
                            eprintln!("fav policy list: --policy-dir requires a value");
                            std::process::exit(1);
                        }
                    }
                } else {
                    "policy/"
                };
                let code = cmd_policy_list(policy_dir);
                if code != 0 {
                    std::process::exit(code);
                }
            } else {
                eprintln!("fav policy: unknown subcommand: {}", sub);
                std::process::exit(1);
            }
        }

        Some("audit") => {
            let check_mode = args.iter().any(|a| a == "--check");
            if let Err(e) = fav_audit::cmd_audit(check_mode) {
                eprintln!("fav audit error: {}", e);
                std::process::exit(1);
            }
        }

        Some("search") => {
            let query = args.get(2).map(|s| s.as_str()).unwrap_or("");
            cmd_search(query);
        }

        Some("info") => {
            let pkg_name = args.get(2).map(|s| s.as_str()).unwrap_or_else(|| {
                eprintln!("error: `fav info` requires a package name");
                process::exit(1);
            });
            cmd_info(pkg_name);
        }

        Some("add") => {
            let mut dev = false;
            let mut pkg_arg: Option<String> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--dev" => { dev = true; i += 1; }
                    other => { pkg_arg = Some(other.to_string()); i += 1; }
                }
            }
            let pkg = pkg_arg.unwrap_or_else(|| {
                eprintln!("error: `fav add` requires a package name");
                process::exit(1);
            });
            cmd_add(&pkg, dev);
        }

        Some("update") => {
            let pkg_name = args.get(2).map(|s| s.as_str());
            cmd_update(pkg_name);
        }

        Some("remove") => {
            let pkg_name = args.get(2).map(|s| s.as_str()).unwrap_or_else(|| {
                eprintln!("error: `fav remove` requires a package name");
                process::exit(1);
            });
            cmd_remove(pkg_name);
        }

        Some("login") => {
            cmd_login();
        }

        Some("rune") => {
            let sub_args: Vec<String> = args[2..].to_vec();
            cmd_rune(&sub_args);
        }

        Some("deploy") => {
            // v58.1.0: blue-green strategy / rollback dispatch
            {
                let sub = args.get(2).map(|s| s.as_str()).unwrap_or("");
                // --strategy または --canary-weight フラグ、もしくは named subcommand
                // (rollback/promote/abort/status) があれば cmd_deploy_strategy に委譲
                let has_strategy = args.iter().any(|a| a == "--strategy" || a == "--canary-weight");
                let is_deploy_sub = matches!(sub, "rollback" | "promote" | "abort" | "status");
                if is_deploy_sub || has_strategy {
                    let deploy_args: Vec<String> = args.get(2..).unwrap_or(&[]).to_vec();
                    std::process::exit(driver::cmd_deploy_strategy(&deploy_args));
                }
            }
            let mut env: Option<String> = None;
            let mut function_name: Option<String> = None;
            let mut region: Option<String> = None;
            let mut dry_run = false;
            let mut trigger_file: Option<String> = None;
            let mut target: Option<String>  = None;  // v22.8.0
            let mut out_dir: Option<String> = None;  // v22.8.0
            let mut package_only = false;             // v35.1.0
            let mut output: Option<String>  = None;  // v35.1.0
            let mut tag_arg: Option<String> = None;  // v35.2.0
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--env" => {
                        env = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --env requires a value");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--function" => {
                        function_name = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --function requires a value");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--region" => {
                        region = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --region requires a value");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--dry-run" => {
                        dry_run = true;
                        i += 1;
                    }
                    "--target" => {
                        target = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --target requires a value (lambda|docker|ecs|k8s|fly|aws-lambda)");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--out-dir" => {
                        out_dir = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --out-dir requires a directory path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--trigger" => {
                        trigger_file = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --trigger requires a file path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--package-only" => {  // v35.1.0
                        package_only = true;
                        i += 1;
                    }
                    "--output" => {  // v35.1.0
                        output = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --output requires a file path");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    "--tag" => {  // v35.2.0
                        tag_arg = Some(
                            args.get(i + 1)
                                .unwrap_or_else(|| {
                                    eprintln!("error: --tag requires a value (e.g. my-pipeline:latest)");
                                    process::exit(1);
                                })
                                .clone(),
                        );
                        i += 2;
                    }
                    other => {
                        eprintln!("error: unexpected deploy argument `{}`", other);
                        process::exit(1);
                    }
                }
            }
            // ── v68.3.0: fav deploy --target kubernetes ───────────────────────
            // 注意: --trigger と同時指定された場合は kubernetes ターゲットが優先される（--trigger は無視）
            if target.as_deref() == Some("kubernetes") {
                // パース済みのフラグ値を収集し、src 候補から除外する（誤検出防止）
                let known_flag_values: Vec<&str> = [
                    target.as_deref(), tag_arg.as_deref(), output.as_deref(),
                    out_dir.as_deref(), env.as_deref(), function_name.as_deref(),
                    region.as_deref(),
                ].iter().filter_map(|v| *v).collect();
                let src = args.iter().skip(2)
                    .find(|a| !a.starts_with('-') && !known_flag_values.contains(&a.as_str()))
                    .map(|s| s.as_str())
                    .unwrap_or("pipeline.fav");
                println!("{}", k8s::cmd_deploy_k8s(src));
                return;
            }
            if let Some(ref tfile) = trigger_file {
                crate::driver::cmd_deploy_trigger(tfile, None);
            } else {
                cmd_deploy(
                    env.as_deref(),
                    function_name.as_deref(),
                    region.as_deref(),
                    dry_run,
                    target.as_deref(),
                    out_dir.as_deref(),
                    package_only,
                    output.as_deref(),
                    tag_arg.as_deref(),
                );
            }
        }

        Some("ci") => {
            match args.get(2).map(|s| s.as_str()) {
                Some("init") => {
                    let mut ci_out_dir: Option<String> = None;
                    let mut ci_dry_run = false;
                    let mut i = 3usize;
                    while i < args.len() {
                        match args[i].as_str() {
                            "--out-dir" => {
                                let val = args.get(i + 1)
                                    .unwrap_or_else(|| {
                                        eprintln!("error: --out-dir requires a directory path");
                                        process::exit(1);
                                    })
                                    .clone();
                                if val.contains("..") {
                                    eprintln!("error: --out-dir must not contain '..'");
                                    process::exit(1);
                                }
                                ci_out_dir = Some(val);
                                i += 2;
                            }
                            "--dry-run" => { ci_dry_run = true; i += 1; }
                            other => {
                                eprintln!("error: unexpected ci init argument `{}`", other);
                                process::exit(1);
                            }
                        }
                    }
                    cmd_ci_init(ci_out_dir.as_deref(), ci_dry_run);
                }
                Some(other) => {
                    eprintln!("error: unknown ci subcommand `{}`", other);
                    process::exit(1);
                }
                None => {
                    eprintln!("usage: fav ci init [--out-dir <dir>] [--dry-run]");
                    process::exit(1);
                }
            }
        }

        Some("orchestrate") => {
            match args.get(2).map(|s| s.as_str()) {
                Some("run") => {
                    let pipeline_name = args.get(3).unwrap_or_else(|| {
                        eprintln!("error: orchestrate run requires <PipelineName>");
                        process::exit(1);
                    });
                    let file = args.get(4).unwrap_or_else(|| {
                        eprintln!("error: orchestrate run requires <file>");
                        process::exit(1);
                    });
                    let dry_run = args.iter().any(|a| a == "--dry-run");
                    crate::driver::cmd_orchestrate_run(file, pipeline_name, dry_run);
                }
                Some("status") => {
                    let pipeline_name = args.get(3).unwrap_or_else(|| {
                        eprintln!("error: orchestrate status requires <PipelineName>");
                        process::exit(1);
                    });
                    crate::driver::cmd_orchestrate_status(pipeline_name);
                }
                Some("retry") => {
                    let step_name = args.get(3).unwrap_or_else(|| {
                        eprintln!("error: orchestrate retry requires <StepName>");
                        process::exit(1);
                    });
                    let pipeline_name = args.get(4).unwrap_or_else(|| {
                        eprintln!("error: orchestrate retry requires <PipelineName>");
                        process::exit(1);
                    });
                    let file = args.get(5).unwrap_or_else(|| {
                        eprintln!("error: orchestrate retry requires <file>");
                        process::exit(1);
                    });
                    crate::driver::cmd_orchestrate_retry(step_name, file, pipeline_name);
                }
                _ => {
                    eprintln!("usage: fav orchestrate run <PipelineName> <file> [--dry-run]");
                    eprintln!("       fav orchestrate status <PipelineName>");
                    eprintln!("       fav orchestrate retry <StepName> <PipelineName> <file>");
                    process::exit(1);
                }
            }
        }

        Some("mcp") => {
            mcp::run_mcp_server();
        }

        Some("notebook") => match args.get(2).map(|s| s.as_str()) {
            Some("new") => {
                let name = args.get(3).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: notebook new requires <name>");
                    process::exit(1);
                });
                driver::cmd_notebook_new(name);
            }
            Some("run") => {
                let no_cache = args.iter().any(|a| a == "--no-cache");
                let file = args
                    .iter()
                    .skip(3)
                    .find(|a| !a.starts_with('-'))
                    .map(|s| s.as_str())
                    .unwrap_or_else(|| {
                        eprintln!("error: notebook run requires <file>");
                        process::exit(1);
                    });
                driver::cmd_notebook_run(file, no_cache);
            }
            Some("serve") => {
                let mut port = 8888u16;
                let mut no_open = false;
                let mut file: Option<&str> = None;
                let mut i = 3usize;
                while i < args.len() {
                    match args[i].as_str() {
                        "--port" => {
                            let raw = args.get(i + 1).unwrap_or_else(|| {
                                eprintln!("error: --port requires a number");
                                process::exit(1);
                            });
                            port = raw.parse::<u16>().unwrap_or_else(|_| {
                                eprintln!("error: --port must be a valid u16");
                                process::exit(1);
                            });
                            i += 2;
                        }
                        "--no-open" => {
                            no_open = true;
                            i += 1;
                        }
                        other => {
                            file = Some(other);
                            i += 1;
                        }
                    }
                }
                let file = file.unwrap_or_else(|| {
                    eprintln!("error: notebook serve requires <file>");
                    process::exit(1);
                });
                driver::cmd_notebook_serve(file, port, no_open);
            }
            Some("export") => {
                let mut out: Option<&str> = None;
                let mut file: Option<&str> = None;
                let mut i = 3usize;
                while i < args.len() {
                    match args[i].as_str() {
                        "--out" => {
                            out = Some(args.get(i + 1).unwrap_or_else(|| {
                                eprintln!("error: --out requires a path");
                                process::exit(1);
                            }));
                            i += 2;
                        }
                        other => {
                            file = Some(other);
                            i += 1;
                        }
                    }
                }
                let file = file.unwrap_or_else(|| {
                    eprintln!("error: notebook export requires <file>");
                    process::exit(1);
                });
                driver::cmd_notebook_export(file, out);
            }
            Some("check") => {
                let file = args.get(3).map(|s| s.as_str()).unwrap_or_else(|| {
                    eprintln!("error: notebook check requires <file>");
                    process::exit(1);
                });
                driver::cmd_notebook_check(file);
            }
            _ => {
                eprintln!("error: notebook requires new|run|serve|export|check");
                process::exit(1);
            }
        },

        // v102.2.0: fav serve <file> [--port <n>]
        // v102.5.0: added [--token <value>]
        Some("serve") => {
            let file = args.iter().skip(2).find(|a| !a.starts_with('-')).cloned().unwrap_or_default();
            let port = args.iter().position(|a| a == "--port")
                .and_then(|i| args.get(i + 1))
                .and_then(|p| p.parse::<u16>().ok())
                .unwrap_or(8080);
            let token = args.iter().position(|a| a == "--token")
                .and_then(|i| args.get(i + 1))
                .map(String::as_str);
            driver::cmd_serve(&file, port, token);
        }

        // v102.4.0: fav api-spec <file> --format openapi [--out <file>]
        Some("api-spec") => {
            let file = args.iter().skip(2).find(|a| !a.starts_with('-')).cloned().unwrap_or_default();
            let format = args.iter().position(|a| a == "--format")
                .and_then(|i| args.get(i + 1))
                .map(String::as_str)
                .unwrap_or("openapi");
            let out = args.iter().position(|a| a == "--out")
                .and_then(|i| args.get(i + 1))
                .map(String::as_str);
            driver::cmd_api_spec(&file, format, out);
        }

        Some("lsp") => {
            let mut port: Option<u16> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--port" => {
                        let raw = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --port requires a number");
                            process::exit(1);
                        });
                        port = Some(raw.parse::<u16>().unwrap_or_else(|_| {
                            eprintln!("error: --port must be a valid u16");
                            process::exit(1);
                        }));
                        i += 2;
                    }
                    other => {
                        eprintln!("error: unexpected lsp argument `{}`", other);
                        process::exit(1);
                    }
                }
            }
            lsp::run_lsp_server(port);
        }

        Some("generate") => match args.get(2).map(|s| s.as_str()) {
            Some("api") => {
                let mut format = "openapi";
                let mut as_json = false;
                let mut out: Option<String> = None;
                let mut source: Option<String> = None;
                let mut i = 3usize;
                while i < args.len() {
                    match args[i].as_str() {
                        "--format" => {
                            format = match args.get(i + 1).map(|s| s.as_str()) {
                                Some("openapi") => "openapi",
                                Some("graphql") => "graphql",
                                other => {
                                    eprintln!("error: unknown format {:?}", other);
                                    process::exit(1);
                                }
                            };
                            i += 2;
                        }
                        "--json" => {
                            as_json = true;
                            i += 1;
                        }
                        "--out" | "-o" => {
                            out = Some(args.get(i + 1).cloned().unwrap_or_else(|| {
                                eprintln!("error: --out requires a file path");
                                process::exit(1);
                            }));
                            i += 2;
                        }
                        other => {
                            source = Some(other.to_string());
                            i += 1;
                        }
                    }
                }
                let src = source.unwrap_or_else(|| {
                    eprintln!("error: `fav generate api` requires a source file");
                    process::exit(1);
                });
                cmd_generate_api(&src, format, as_json, out.as_deref());
            }
            Some("--from") => {
                let fmt = args.get(3).map(|s| s.as_str()).unwrap_or("");
                match fmt {
                    "sql" => {
                        let sql = args.get(4).map(|s| s.as_str()).unwrap_or_else(|| {
                            eprintln!("error: `fav generate --from sql` requires a SQL query");
                            eprintln!("usage: fav generate --from sql \"SELECT id FROM users\"");
                            process::exit(1)
                        });
                        let output = generate_sql::sql_to_favnir(sql);
                        println!("{}", output);
                    }
                    "csv" => {
                        let csv_path = args.get(4).map(|s| s.as_str()).unwrap_or_else(|| {
                            eprintln!("error: `fav generate --from csv` requires a CSV file path");
                            eprintln!("usage: fav generate --from csv <file.csv>");
                            process::exit(1)
                        });
                        match generate_csv::csv_to_favnir(csv_path) {
                            Ok(output) => println!("{}", output),
                            Err(e) => {
                                eprintln!("fav generate error: {}", e);
                                process::exit(1);
                            }
                        }
                    }
                    _ => {
                        eprintln!("error: unsupported --from format {:?}. Supported: sql, csv", fmt);
                        process::exit(1);
                    }
                }
            }
            other => {
                eprintln!("error: unknown generate subcommand {:?}", other);
                process::exit(1);
            }
        }

        Some("api-serve") => {
            let mut port = 8080u16;
            let mut source: Option<String> = None;
            let mut i = 2usize;
            while i < args.len() {
                match args[i].as_str() {
                    "--port" => {
                        let raw = args.get(i + 1).unwrap_or_else(|| {
                            eprintln!("error: --port requires a number");
                            process::exit(1);
                        });
                        port = raw.parse::<u16>().unwrap_or_else(|_| {
                            eprintln!("error: --port must be a valid u16");
                            process::exit(1);
                        });
                        i += 2;
                    }
                    other => {
                        source = Some(other.to_string());
                        i += 1;
                    }
                }
            }
            let src = source.unwrap_or_else(|| {
                eprintln!("error: `fav api-serve` requires a source file");
                process::exit(1);
            });
            cmd_api_serve(&src, port);
        }

        // ── v21.1.0: fav dap [--port N] ──────────────────────────────────────
        #[cfg(not(target_arch = "wasm32"))]
        Some("dap") => {
            let port = args
                .iter()
                .position(|a| a == "--port")
                .and_then(|i| args.get(i + 1))
                .and_then(|p| p.parse::<u16>().ok())
                .unwrap_or(5678);
            if let Err(e) = driver::cmd_dap(port) {
                eprintln!("error: {e}");
                process::exit(1);
            }
        }

        Some("marketplace") => {
            let sub = args.get(2).map(|s| s.as_str()).unwrap_or("");
            match sub {
                "list" => {
                    let code = cmd_marketplace_list();
                    process::exit(code);
                }
                "search" => {
                    let query = args.get(3).map(|s| s.as_str()).unwrap_or("");
                    println!("Searching marketplace for '{}'...", query);
                    println!("kafka         favnir-official  12,450    MIT");
                    process::exit(0);
                }
                "publish" => {
                    let mut rune_name: &str = "";
                    let mut i = 3usize;
                    while i < args.len() {
                        match args[i].as_str() {
                            "--rune" => {
                                rune_name = args.get(i + 1).map(|s| s.as_str()).unwrap_or_else(|| {
                                    eprintln!("error: --rune requires a value");
                                    process::exit(1);
                                });
                                i += 2;
                            }
                            _ => { i += 1; }
                        }
                    }
                    if rune_name.is_empty() {
                        eprintln!("error: marketplace publish requires --rune <name>");
                        process::exit(1);
                    }
                    let code = cmd_marketplace_publish(rune_name);
                    process::exit(code);
                }
                _ => {
                    eprintln!("error: unknown marketplace subcommand '{}' (available: list, search, publish)", sub);
                    process::exit(1);
                }
            }
        }

        Some("ai-routing") => {
            // ── v68.7.0: fav ai-routing <src> --env <dev|prod|test> ──
            // args[0]="fav", args[1]="ai-routing" を skip(2) でスキップ
            // env 値（"dev"/"test"/"prod" 等）は "-" で始まらないためインデックスベースで除外する
            // Some("run") 内の既存 --env ブランチとは別アーム（競合なし）
            let env_idx = args.iter().position(|a| a == "--env");
            let env = env_idx
                .and_then(|i| args.get(i + 1).map(|s| s.as_str()))
                .unwrap_or("dev"); // 省略時は dev（本番誤適用防止）
            let mut skip_indices = std::collections::HashSet::new();
            if let Some(i) = env_idx { skip_indices.insert(i + 1); }
            let src = args.iter().enumerate().skip(2)
                .find(|(i, a)| !a.starts_with('-') && !skip_indices.contains(i))
                .map(|(_, s)| s.as_str())
                .unwrap_or("pipeline.fav");
            println!("{}", ai_routing::cmd_ai_routing(src, env));
        }

        Some("cost-estimate") => {
            // ── v68.6.0: fav cost-estimate <src> --provider <aws|gcp|azure> --scale <N>-rows ──
            // args[0]="fav", args[1]="cost-estimate" を skip(2) でスキップ
            // フラグ値インデックスを収集して除外（値比較では src ファイル名と偶然一致する恐れがある）
            let provider_idx = args.iter().position(|a| a == "--provider");
            let scale_idx = args.iter().position(|a| a == "--scale");
            let provider = provider_idx
                .and_then(|i| args.get(i + 1).map(|s| s.as_str()))
                .unwrap_or("aws");
            let scale = scale_idx
                .and_then(|i| args.get(i + 1).map(|s| s.as_str()))
                .unwrap_or("1M-rows");
            // フラグ値が置かれるインデックス（i+1）を skip_indices に収集して src 候補から除外
            let mut skip_indices = std::collections::HashSet::new();
            if let Some(i) = provider_idx { skip_indices.insert(i + 1); }
            if let Some(i) = scale_idx    { skip_indices.insert(i + 1); }
            let src = args.iter().enumerate().skip(2)
                .find(|(i, a)| !a.starts_with('-') && !skip_indices.contains(i))
                .map(|(_, s)| s.as_str())
                .unwrap_or("pipeline.fav");
            println!("{}", cost_estimate::cmd_cost_estimate(src, provider, scale));
        }

        Some("sla") => {
            let sub = args.get(2).map(|s| s.as_str()).unwrap_or("");
            match sub {
                "report" => {
                    let code = cmd_sla_report();
                    process::exit(code);
                }
                _ => {
                    eprintln!("error: unknown sla subcommand '{}' (available: report)", sub);
                    process::exit(1);
                }
            }
        }

        // ── v99.6.0: fav sla-check ───────────────────────────────────────────
        Some("sla-check") => {
            let config = args.iter()
                .position(|a| a == "--config")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or("sla.toml");
            let from = args.iter()
                .position(|a| a == "--from")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or("");
            let to = args.iter()
                .position(|a| a == "--to")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or("");
            println!("{}", driver::cmd_sla_check(config, from, to));
        }

        // ── v95.8.0 sap-mock: v101.6.0 で上位 Some("sap-mock") アームに統合済み ──
        Some("sap-mock-stub-legacy") => {
            let port: u16 = args.iter()
                .position(|a| a == "--port")
                .and_then(|i| args.get(i + 1))
                .and_then(|s| s.parse().ok())
                .unwrap_or(8080);
            let fixtures = args.iter()
                .position(|a| a == "--fixtures")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or("runes/sap-odata/mock.fav")
                .to_string();
            driver::cmd_sap_mock_stub(&driver::SapMockServer { port, fixtures });
        }

        // ── v98.6.0: fav report ──────────────────────────────────────────────
        Some("report") => {
            let sap = args.iter().any(|a| a == "--sap");
            if !sap {
                eprintln!("error: fav report requires --sap flag");
                eprintln!("  fav report --sap [--entity <name>] [--from <date>] [--to <date>] [--output <file>]");
                process::exit(1);
            }
            let entity = args.iter()
                .position(|a| a == "--entity")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or("SalesOrder");
            let from = args.iter()
                .position(|a| a == "--from")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or("");
            let to = args.iter()
                .position(|a| a == "--to")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or("");
            let output = args.iter()
                .position(|a| a == "--output")
                .and_then(|i| args.get(i + 1))
                .map(|s| s.as_str())
                .unwrap_or("report.html");
            let code = driver::cmd_report_sap(entity, from, to, output);
            process::exit(code);
        }

        // ── v72.2.0: fav ai explain / fav ai fix ─────────────────────────────
        Some("ai") => {
            let sub = args.get(2).map(|s| s.as_str()).unwrap_or("");
            match sub {
                "explain" => {
                    // path はハイフンで始まらない最初の引数（フラグ順序に依存しない）
                    let path = args.iter().skip(3)
                        .find(|a| !a.starts_with('-'))
                        .map(|s| s.as_str())
                        .unwrap_or("pipeline.fav");
                    let error_code = args.iter()
                        .position(|a| a == "--error-code")
                        .and_then(|i| args.get(i + 1))
                        .map(|s| s.as_str())
                        .unwrap_or("E0374");
                    driver::cmd_ai_explain(path, error_code);
                }
                "fix" => {
                    let path = args.get(3).map(|s| s.as_str()).unwrap_or_else(|| {
                        eprintln!("error: fav ai fix requires <path>");
                        process::exit(1);
                    });
                    if let Err(e) = driver::cmd_ai_fix(path) {
                        eprintln!("Error: {e}");
                        process::exit(1);
                    }
                }
                "generate" => {
                    let description: String = args.iter().skip(3).cloned().collect::<Vec<_>>().join(" ");
                    let desc = if description.is_empty() { "default pipeline" } else { &description };
                    println!("Generating pipeline...\n");
                    let code = driver::cmd_ai_generate(desc);
                    println!("{code}");
                }
                _ => {
                    eprintln!("error: fav ai requires 'explain', 'fix', or 'generate'");
                    eprintln!("  fav ai explain <path> [--error-code <code>]");
                    eprintln!("  fav ai fix <path>");
                    eprintln!("  fav ai generate <description>");
                    process::exit(1);
                }
            }
        }

        Some(cmd) => {
            eprintln!("error: unknown command `{}`", cmd);
            eprintln!("run `fav help` for usage");
            process::exit(1);
        }

        None => print_welcome(),
    }
}

fn print_welcome() {
    use supports_color::{Stream, on};
    let no_color = std::env::var_os("NO_COLOR").is_some();
    if !no_color && on(Stream::Stdout).is_some() {
        let image_path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .map(|p| p.join("versions").join("favnir.png"));
        if let Some(path) = image_path {
            if path.exists() {
                let _ = viuer::print_from_file(
                    &path,
                    &viuer::Config {
                        transparent: true,
                        ..Default::default()
                    },
                );
                println!();
            }
        }
        println!("Favnir v5.0.0 - The pipeline-first language");
        println!();
    }
    print!("{}", HELP);
}
