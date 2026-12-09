// Favnir AST
// Tasks: 2-1..2-13

#![allow(dead_code)]

use crate::frontend::lexer::Span;

// ── TypeConstraint (v18.2.0) ──────────────────────────────────────────────────

/// A bound/constraint on a generic type parameter.
#[derive(Debug, Clone, PartialEq)]
pub enum TypeConstraint {
    /// `with Ord` — interface bound (v17.1.0, existing)
    Interface(String),
    /// `with { id: Int, email: String }` — record field constraints (v18.2.0)
    HasField { name: String, ty: TypeExpr },
}

// ── Variance (v18.6.0) ────────────────────────────────────────────────────────

/// Variance annotation on a generic type parameter in an interface.
/// `+T` → Covariant, `-T` → Contravariant, `T` → Invariant (default).
#[derive(Debug, Clone, PartialEq)]
pub enum Variance {
    /// `+T` — may only appear in output (return) positions.
    Covariant,
    /// `-T` — may only appear in input (argument) positions.
    Contravariant,
    /// `T` — no restriction (default).
    Invariant,
}

// ── GenericParam (v17.1.0) ────────────────────────────────────────────────────

/// A generic type parameter with optional bounds, variance (v18.6.0), and const support (v18.7.0).
/// `<T>` → `GenericParam { name: "T", bounds: [], variance: Invariant, is_const: false, .. }`
/// `<+T>` → `GenericParam { name: "T", variance: Covariant, .. }`
/// `<const N: Int>` → `GenericParam { name: "N", is_const: true, const_ty: Some(Named("Int",..")), .. }`
/// `<const N: Int where { N > 0 }>` → same with `const_constraint: Some(BinOp(Gt, N, 0))`
#[derive(Debug, Clone)]
pub struct GenericParam {
    pub name: String,
    pub bounds: Vec<TypeConstraint>,
    pub variance: Variance,
    /// v18.7.0: true for `const N: Int` style const generic params.
    pub is_const: bool,
    /// v18.7.0: type of the const param (e.g. `Int`). None for regular type params.
    pub const_ty: Option<TypeExpr>,
    /// v18.7.0: optional `where { expr }` constraint on the const value.
    pub const_constraint: Option<Box<Expr>>,
}

impl PartialEq for GenericParam {
    fn eq(&self, other: &Self) -> bool {
        self.name == other.name
            && self.bounds == other.bounds
            && self.variance == other.variance
            && self.is_const == other.is_const
            && self.const_ty == other.const_ty
        // const_constraint excluded: Expr does not implement PartialEq
    }
}

impl GenericParam {
    pub fn unbounded(name: impl Into<String>) -> Self {
        Self {
            name: name.into(),
            bounds: vec![],
            variance: Variance::Invariant,
            is_const: false,
            const_ty: None,
            const_constraint: None,
        }
    }
}

/// Extract just the names from a list of GenericParams (for callers that only need names).
pub fn param_names(params: &[GenericParam]) -> Vec<String> {
    params.iter().map(|p| p.name.clone()).collect()
}

// ── Visibility ────────────────────────────────────────────────────────────────

#[derive(Debug, Clone, PartialEq)]
pub enum Visibility {
    Public,
    Internal,
    Private,
}


// ── TypeExpr (2-2) ────────────────────────────────────────────────────────────

/// A type expression in source code.
///
/// Named("List", [Named("Row", [], ..)], ..)  ↁE List<Row>
/// Optional(Named("User", [], ..), ..)         ↁE User?
/// Fallible(Named("User", [], ..), ..)         ↁE User!
/// Arrow(A, B, ..)                             ↁE A -> B
#[derive(Debug, Clone, PartialEq)]
pub enum TypeExpr {
    Named(String, Vec<TypeExpr>, Span),
    Optional(Box<TypeExpr>, Span),
    Fallible(Box<TypeExpr>, Span),
    Arrow(Box<TypeExpr>, Box<TypeExpr>, Span),
    TrfFn {
        input: Box<TypeExpr>,
        output: Box<TypeExpr>,
        span: Span,
    },
    /// `R & { field: Type }` — intersection type (v18.2.0)
    Intersection(Box<TypeExpr>, Box<TypeExpr>, Span),
    /// `{ field: Type, ... }` — inline anonymous record type (v18.2.0)
    /// v56.3.0: optional row variable `{ field: Type | r }`
    RecordType(Vec<(String, TypeExpr)>, Option<String>, Span),
    /// `schema "source:identifier"` — schema type import (v18.4.0)
    Schema(String, Span),
    /// `T -o U` — linear function type (v18.5.0)
    LinearArrow(Box<TypeExpr>, Box<TypeExpr>, Span),
    /// `100` — integer constant in type argument position, e.g. `f::<100>(...)` (v18.7.0)
    ConstInt(i64, Span),
    /// `_` — type placeholder inferred by the type checker (v61.7.0)
    Hole(Span),
}

impl TypeExpr {
    pub fn span(&self) -> &Span {
        match self {
            TypeExpr::Named(_, _, s) => s,
            TypeExpr::Optional(_, s) => s,
            TypeExpr::Fallible(_, s) => s,
            TypeExpr::Arrow(_, _, s) => s,
            TypeExpr::TrfFn { span, .. } => span,
            TypeExpr::Intersection(_, _, s) => s,
            TypeExpr::RecordType(_, _, s) => s,
            TypeExpr::Schema(_, s) => s,
            TypeExpr::LinearArrow(_, _, s) => s,
            TypeExpr::ConstInt(_, s) => s,
            TypeExpr::Hole(s) => s,
        }
    }

    /// v56.3.0: human-readable display string (used in LSP hover / tests).
    pub fn display(&self) -> String {
        match self {
            TypeExpr::Named(name, args, _) => {
                // v71.1.0: decode dimension-encoded names (e.g. `Vec#1536` → `Vec[1536]`)
                let (base, dim_suffix) = if let Some(idx) = name.find('#') {
                    let base = &name[..idx];
                    let dim_raw = &name[idx + 1..];
                    let dim = if let Some(var) = dim_raw.strip_prefix('?') {
                        format!("[{}]", var)
                    } else {
                        format!("[{}]", dim_raw)
                    };
                    (base.to_string(), dim)
                } else {
                    (name.clone(), String::new())
                };
                if args.is_empty() {
                    format!("{}{}", base, dim_suffix)
                } else {
                    let s: Vec<_> = args.iter().map(|a| a.display()).collect();
                    format!("{}<{}>{}", base, s.join(", "), dim_suffix)
                }
            }
            TypeExpr::RecordType(fields, row_var, _) => {
                let field_strs: Vec<_> = fields
                    .iter()
                    .map(|(n, t)| format!("{}: {}", n, t.display()))
                    .collect();
                match row_var {
                    Some(r) => format!("{{ {} | {} }}", field_strs.join(", "), r),
                    None => format!("{{ {} }}", field_strs.join(", ")),
                }
            }
            TypeExpr::Arrow(a, b, _) => format!("{} -> {}", a.display(), b.display()),
            TypeExpr::Optional(inner, _) => format!("{}?", inner.display()),
            TypeExpr::Fallible(inner, _) => format!("{}!", inner.display()),
            TypeExpr::Hole(_) => "_".to_string(), // v61.7.0
            _ => "...".to_string(),
        }
    }
}

// ── Field ─────────────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct FieldAttr {
    pub name: String,
    pub arg: Option<String>,
    pub span: Span,
}

#[derive(Debug, Clone)]
pub struct Field {
    pub name: String,
    pub ty: TypeExpr,
    pub attrs: Vec<FieldAttr>,
    pub span: Span,
}

// ── Variant (2-4) ─────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub enum Variant {
    /// `Guest`
    Unit(String, Span),
    /// `ok(User)` or `Add(Expr, Expr)`
    Tuple(String, Vec<TypeExpr>, Span),
    /// `Authenticated { user: User }`
    Record(String, Vec<Field>, Span),
}

impl Variant {
    pub fn name(&self) -> &str {
        match self {
            Variant::Unit(n, _) => n,
            Variant::Tuple(n, _, _) => n,
            Variant::Record(n, _, _) => n,
        }
    }

    pub fn span(&self) -> &Span {
        match self {
            Variant::Unit(_, s) => s,
            Variant::Tuple(_, _, s) => s,
            Variant::Record(_, _, s) => s,
        }
    }
}

// ── TypeBody / TypeDef (2-3) ──────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub enum TypeBody {
    Record(Vec<Field>),
    Sum(Vec<Variant>),
    Alias(TypeExpr),
    /// `type UserId(Int)` — nominal wrapper type
    Wrapper(TypeExpr),
}

/// `type User = { ... }` or `type Session = | Guest | Authenticated { ... }`
#[derive(Debug, Clone)]
pub struct TypeDef {
    pub visibility: Option<Visibility>,
    pub name: String,
    pub type_params: Vec<GenericParam>, // e.g. ["T", "U"] for type Pair<T, U>
    pub with_interfaces: Vec<String>,
    pub invariants: Vec<Expr>,
    pub is_opaque: bool,   // v43.11.0: opaque type キーワード（デフォルト false）
    pub is_phantom: bool,  // v71.3.0: phantom type キーワード（デフォルト false）
    pub body: TypeBody,
    pub span: Span,
}

// ── Param ─────────────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct Param {
    pub name: String,
    pub ty: TypeExpr,
    pub constraint: Option<Box<Expr>>,
    pub span: Span,
}

// ── Literal ───────────────────────────────────────────────────────────────────

#[derive(Debug, Clone, PartialEq)]
pub enum Lit {
    Int(i64),
    Float(f64),
    Str(String),
    Bool(bool),
    Unit,
}

#[derive(Debug, Clone)]
pub enum FStringPart {
    Lit(String),
    Expr(Box<Expr>),
}

// ── Pattern (2-10) ────────────────────────────────────────────────────────────

/// Field pattern inside `{ ... }`.
/// `{ name }` is shorthand for `{ name: name }`  Epattern is None in that case.
#[derive(Debug, Clone)]
pub enum PatternField {
    Pun(String, Span),
    Alias(String, Box<Pattern>, Span),
    Wildcard(Span),
}

impl PatternField {
    pub fn span(&self) -> &Span {
        match self {
            PatternField::Pun(_, span)
            | PatternField::Alias(_, _, span)
            | PatternField::Wildcard(span) => span,
        }
    }
}

#[derive(Debug, Clone)]
pub enum Pattern {
    /// `_`
    Wildcard(Span),
    /// `42`, `"hi"`, `true`, `()`
    Lit(Lit, Span),
    /// `user`  (plain name  Ebinds the value)
    Bind(String, Span),
    /// `ok(p)` or `Guest` (no payload)
    Variant(String, Option<Box<Pattern>>, Span),
    /// `{ name, email }` or `{ name: p }`
    Record(Vec<PatternField>, Span),
    /// `"a" | "b" | "c"` — or-pattern (v17.2.0)
    /// v61.3.0: per-arm guard 付き OR パターン。guard = None は従来通り。
    Or(Vec<(Pattern, Option<Expr>)>, Span),
    /// `[]` / `[x]` / `[head, ..tail]` / `[a, b, ..rest]` — list-pattern (v17.2.0)
    List {
        head: Vec<Pattern>,
        tail: Option<String>,
        span: Span,
    },
    /// `name @ sub_pattern` — as-pattern (v56.6.0)
    /// 値全体を `name` に束縛しつつ `sub_pattern` でマッチする。
    As(String, Box<Pattern>, Span),
}

impl Pattern {
    pub fn span(&self) -> &Span {
        match self {
            Pattern::Wildcard(s) => s,
            Pattern::Lit(_, s) => s,
            Pattern::Bind(_, s) => s,
            Pattern::Variant(_, _, s) => s,
            Pattern::Record(_, s) => s,
            Pattern::Or(_, s) => s,
            Pattern::List { span, .. } => span,
            Pattern::As(_, _, s) => s,
        }
    }
}

// ── CompClause (v17.3.0) ─────────────────────────────────────────────────────

/// A clause in a list or result comprehension.
#[derive(Debug, Clone)]
pub enum CompClause {
    /// `var <- src` — source binding
    For { var: String, src: Box<Expr>, span: Span },
    /// `guard_expr` — filter condition
    Guard(Box<Expr>),
}

// ── MatchArm (2-11) ───────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct MatchArm {
    pub pattern: Pattern,
    pub guard: Option<Box<Expr>>, // v0.5.0: optional `where guard_expr`
    pub body: Expr,
    pub span: Span,
}

// ── Expr (2-9) ────────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub enum Expr {
    /// `42`, `"hello"`, `true`, `()`
    Lit(Lit, Span),

    /// `foo`, `ParseCsv`
    Ident(String, Span),

    /// `expr |> expr |> expr`  (always 2 or more elements)
    Pipeline(Vec<Expr>, Span),

    /// `f(a, b)`
    Apply(Box<Expr>, Vec<Expr>, Span),

    /// `f<T, U>`
    TypeApply(Box<Expr>, Vec<TypeExpr>, Span),

    /// `expr.field`
    FieldAccess(Box<Expr>, String, Span),

    /// `{ stmt* expr }`
    Block(Box<Block>),

    /// `match expr { arm+ }`
    Match(Box<Expr>, Vec<MatchArm>, Span),

    /// `assert_matches(expr, pattern)`
    AssertMatches(Box<Expr>, Box<Pattern>, Span),

    /// `collect { stmt* expr }`
    Collect(Box<Block>, Span),

    /// `assert_schema<T>(value)` — runtime schema validation (v52.1.0)
    AssertSchema {
        ty_name: String,
        arg: Box<Expr>,
        span: Span,
    },

    /// `if cond { ... } else { ... }`
    If(Box<Expr>, Box<Block>, Option<Box<Block>>, Span),

    /// `|x, y| expr`
    Closure(Vec<String>, Box<Expr>, Span),

    /// binary operators: +, -, *, /, ==, !=, <, >, <=, >=
    BinOp(BinOp, Box<Expr>, Box<Expr>, Span),

    /// `TypeName { field: expr, ... }`  Erecord construction
    RecordConstruct(String, Vec<(String, Expr)>, Span),
    /// record spread: `{ ...base, key: expr }` (v16.3.0)
    RecordSpread(Box<Expr>, Vec<(String, Expr)>, Span),
    /// `{ base | field: val, ... }` — record update 式 (v61.4.0)
    /// base の型の全フィールドを継承し、fields で指定したフィールドを上書きする。
    RecordUpdate {
        base: Box<Expr>,
        fields: Vec<(String, Expr)>,
        span: Span,
    },
    /// String interpolation (f"..." or f"""...""").
    /// multiline = true if the source used triple-quote syntax. (v61.5.0)
    FString(Vec<FStringPart>, bool /* multiline */, Span),

    /// `emit expr`  Epublish an event
    EmitExpr(Box<Expr>, Span),

    /// `expr?` — error propagation (v9.7.0)
    Question(Box<Expr>, Span),

    /// `[expr | x <- src, guard]` — list comprehension (v17.3.0)
    ListComp {
        expr: Box<Expr>,
        clauses: Vec<CompClause>,
        span: Span,
    },

    /// `[? expr | x <- src]` — result comprehension with error propagation (v17.3.0)
    ResultComp {
        expr: Box<Expr>,
        clauses: Vec<CompClause>,
        span: Span,
    },
}

impl Expr {
    pub fn span(&self) -> &Span {
        match self {
            Expr::Lit(_, s) => s,
            Expr::Ident(_, s) => s,
            Expr::Pipeline(_, s) => s,
            Expr::Apply(_, _, s) => s,
            Expr::TypeApply(_, _, s) => s,
            Expr::FieldAccess(_, _, s) => s,
            Expr::Block(b) => &b.span,
            Expr::Match(_, _, s) => s,
            Expr::AssertMatches(_, _, s) => s,
            Expr::If(_, _, _, s) => s,
            Expr::Closure(_, _, s) => s,
            Expr::BinOp(_, _, _, s) => s,
            Expr::RecordConstruct(_, _, s) => s,
            Expr::RecordSpread(_, _, s) => s,
            Expr::RecordUpdate { span, .. } => span,
            Expr::FString(_, _, s) => s,
            Expr::EmitExpr(_, s) => s,
            Expr::Collect(_, s) => s,
            Expr::Question(_, s) => s,
            Expr::ListComp { span, .. } => span,
            Expr::ResultComp { span, .. } => span,
            Expr::AssertSchema { span, .. } => span,
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub enum BinOp {
    Add,
    Sub,
    Mul,
    Div,
    Eq,
    NotEq,
    Lt,
    Gt,
    LtEq,
    GtEq,
    And,
    Or,
    NullCoalesce, // ?? (v1.9.0)
}

// ── Stmt ──────────────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub enum Stmt {
    Bind(BindStmt),
    Expr(Expr),
    /// `chain x <- expr`  Emonadic bind with early-exit on failure (v0.5.0)
    Chain(ChainStmt),
    /// `yield expr;`  Epush a value into the enclosing collect block (v0.5.0)
    Yield(YieldStmt),
    /// `return expr`  early exit from fn/stage body (v45.1.0)
    Return(ReturnStmt),
    /// `for x in list { body }`  Eiteration statement (v1.9.0)
    ForIn(ForInStmt),
    /// `forall x: Type [where { guard }] { body }`  property-based test (v17.7.0)
    Forall(ForallStmt),
    /// `expect rows { not_empty; all(|r| r.amount >= 0.0) }` — データ品質ルール（v36.2.0）
    Expect(ExpectStmt),
}

// ── ForallStmt (v17.7.0) ──────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct ForallStmt {
    pub vars: Vec<ForallVar>,
    pub guard: Option<Expr>,
    pub body: Block,
    pub span: Span,
}

#[derive(Debug, Clone)]
pub struct ForallVar {
    pub name: String,
    pub ty: TypeExpr,
    pub span: Span,
}

// ── ForInStmt (v1.9.0) ────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct ForInStmt {
    pub var: String,
    pub iter: Expr,
    pub body: Block,
    pub span: Span,
}

// ── BindStmt (2-8) ────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct BindStmt {
    pub pattern: Pattern,
    pub annotated_ty: Option<TypeExpr>,
    pub expr: Expr,
    pub span: Span,
}

// ── ChainStmt / YieldStmt (v0.5.0) ───────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct ChainStmt {
    pub name: String,
    pub expr: Expr,
    pub span: Span,
}

#[derive(Debug, Clone)]
pub struct YieldStmt {
    pub expr: Expr,
    pub span: Span,
}

// -- ReturnStmt (v45.1.0) --

#[derive(Debug, Clone)]
pub struct ReturnStmt {
    pub expr: Expr,
    pub span: Span,
}

impl Stmt {
    pub fn span(&self) -> &Span {
        match self {
            Stmt::Bind(b) => &b.span,
            Stmt::Expr(e) => e.span(),
            Stmt::Chain(c) => &c.span,
            Stmt::Yield(y) => &y.span,
            Stmt::Return(r) => &r.span,
            Stmt::ForIn(f) => &f.span,
            Stmt::Forall(f) => &f.span,
            Stmt::Expect(e) => &e.span,
        }
    }
}

// ── Block ─────────────────────────────────────────────────────────────────────

/// `{ stmt* expr }`
/// The final `expr` is the block's value.
#[derive(Debug, Clone)]
pub struct Block {
    pub stmts: Vec<Stmt>,
    pub expr: Box<Expr>,
    pub span: Span,
}

// ── StreamingAnnotation (v19.1.0) ────────────────────────────────────────────

/// `#[streaming(chunk_size = 1000)]` or `#[streaming]` on seq pipeline definitions.
/// v26.4.0: `backpressure = true` parameter added.
#[derive(Debug, Clone)]
pub struct StreamingAnnotation {
    pub chunk_size: Option<i64>,
    pub backpressure: Option<bool>,  // v26.4.0: stored as annotation; bounded channel impl in v27.x
    pub span: Span,
}

// ── ApiAnnotation (v18.8.0) ───────────────────────────────────────────────────

/// `#[api(method = "GET", path = "/users/:id")]` annotation on fn definitions.
#[derive(Debug, Clone)]
pub struct ApiAnnotation {
    pub method: String, // "GET", "POST", "PUT", "DELETE", "PATCH"
    pub path: String,   // "/users/:id"
    pub span: Span,
}

// ── ApiDecl (v102.1.0) ────────────────────────────────────────────────────────

/// `api Name { METHOD /path -> ResponseType }` — REST エンドポイント宣言ブロック。
#[derive(Debug, Clone)]
pub struct ApiRoute {
    pub method: String,              // "GET" | "POST" | "PUT" | "PATCH" | "DELETE"
    pub path: String,                // "/partners/{id: String}" など
    pub response_type: String,       // "Page<BusinessPartner>" など
    pub request_type: Option<String>, // POST with NewBusinessPartner など
    pub span: Span,
}

#[derive(Debug, Clone)]
pub struct ApiDecl {
    pub name: String,
    pub auth: Option<String>, // v102.5.0: "Bearer" など。None = 認証なし
    pub routes: Vec<ApiRoute>,
    pub span: Span,
}

// ── DataProductDecl (v103.1.0) ────────────────────────────────────────────────

/// `data_product Name { owner: "team" sla: "99.9%" schema: Type }` — データ製品宣言。
#[derive(Debug, Clone)]
pub struct DataProductDecl {
    pub name: String,
    pub owner: Option<String>,
    pub version: Option<String>,  // v103.5.0: データ製品バージョン（例: "1.0.0"）
    pub sla: Option<String>,
    pub schema: Option<String>,
    pub span: Span,
}

// ── PipelineDef (v22.5.0) ─────────────────────────────────────────────────────

/// v22.5.0: A single step in a pipeline DAG.
#[derive(Debug, Clone)]
pub struct PipelineStep {
    /// Step ラベル（`step "load_raw"` の `"load_raw"`）
    pub name: String,
    /// 実行する seq 宣言名（`= seq LoadRaw` の `LoadRaw`）
    pub seq_name: String,
    /// このステップが依存するステップ名（`after "load_raw"` の `"load_raw"`）
    pub after: Vec<String>,
    pub span: Span,
}

/// v22.5.0: `pipeline Name { step ... }` ブロック。
#[derive(Debug, Clone)]
pub struct PipelineDef {
    pub name: String,
    pub steps: Vec<PipelineStep>,
    pub span: Span,
}

// ── TriggerAnnotation (v22.4.0) ───────────────────────────────────────────────

/// `#[trigger(event = "s3:ObjectCreated", bucket = "raw-data")]` annotation on seq definitions.
#[derive(Debug, Clone)]
pub struct TriggerAnnotation {
    /// イベント種別: "s3:ObjectCreated", "kafka:message", "sqs:message" など
    pub event: String,
    /// S3 バケット名（s3:* イベント用）
    pub bucket: Option<String>,
    /// Kafka / SQS トピック / キュー名（kafka:* / sqs:* イベント用）
    pub topic: Option<String>,
    pub span: Span,
}

// ── SLA Annotations (v22.6.0) ────────────────────────────────────────────────

/// `#[timeout(seconds = 30)]` annotation on stage definitions.
#[derive(Debug, Clone)]
pub struct TimeoutAnnotation {
    pub seconds: f64,
    pub span: Span,
}

/// `#[retry(max = 3, backoff = "exponential")]` annotation on stage definitions.
/// `backoff` は `"exponential"` / `"linear"` / `"none"` のいずれか。
#[derive(Debug, Clone)]
pub struct RetryAnnotation {
    pub max: u32,
    pub backoff: String,
    pub span: Span,
}

/// v107.1.0: `RetryPolicy` — 指数バックオフ・ジッター・最大試行回数を持つリトライポリシー型。
/// NOTE: v107.1.0 はスタブ定義。後続バージョンで parser.rs / vm.rs との本統合予定。
#[derive(Debug, Clone)]
pub struct RetryPolicy {
    pub max_attempts: u32,
    pub base_delay_ms: u64,
    pub max_delay_ms: u64,
    pub backoff: String,
    pub jitter: bool,
    pub retryable_on: Vec<u32>, // HTTP ステータスコード（例: 429, 503, 500）
    pub span: Span,
}

/// `#[circuit_breaker(threshold = 0.5, window = 60)]` annotation on stage definitions.
/// `threshold` は 0.0 超〜1.0 以下、`window` は秒単位（正の整数）。
#[derive(Debug, Clone)]
pub struct CircuitBreakerAnnotation {
    pub threshold: f64,
    pub window: u64,
    pub span: Span,
}

/// v42.5.0: `#[max_inflight(n)]` annotation on stage definitions.
/// n は同時処理上限（正の整数 ≥ 1）。runtime 強制は v44.x 以降。
#[derive(Debug, Clone)]
pub struct MaxInflightAnnotation {
    pub n: u64,
    pub span: Span,
}

// ── FnDef (2-5) ───────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct FnDef {
    pub visibility: Option<Visibility>,
    pub is_async: bool,
    pub name: String,
    pub type_params: Vec<GenericParam>, // e.g. ["T", "U"] for fn f<T, U>(...)
    pub params: Vec<Param>,
    pub return_ty: Option<TypeExpr>,
    pub body: Block,
    pub span: Span,
    pub api_annotation: Option<ApiAnnotation>, // v18.8.0: #[api(method, path)]
    /// v24.4.0: `#[deprecated]` アノテーション付き関数
    pub deprecated: bool,
    /// v46.1.0: `#[test]` アノテーション付き関数
    pub is_test: bool,
}

// ── TrfDef (2-6) ──────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct TrfDef {
    pub visibility: Option<Visibility>,
    pub is_async: bool,
    pub name: String,
    pub type_params: Vec<GenericParam>, // e.g. ["T", "U"] for trf F<T, U>: ...
    pub input_ty: TypeExpr,
    pub output_ty: TypeExpr,
    pub params: Vec<Param>,
    pub body: Block,
    /// v19.1.0: `#[stateful]` annotation — stage maintains state between chunks.
    pub stateful: bool,
    /// v19.5.0: `#[arrow]` annotation — stage uses Arrow RecordBatch internally.
    pub arrow: bool,
    /// v22.1.0: `#[checkpoint]` annotation — stage output is persisted to a checkpoint file.
    pub checkpoint: bool,
    /// v22.6.0: `#[timeout(seconds = N)]` annotation.
    pub timeout: Option<TimeoutAnnotation>,
    /// v22.6.0: `#[retry(max = N, backoff = "...")]` annotation.
    pub retry_ann: Option<RetryAnnotation>,
    /// v22.6.0: `#[circuit_breaker(threshold = F, window = N)]` annotation.
    pub circuit_breaker: Option<CircuitBreakerAnnotation>,
    /// v42.5.0: `#[max_inflight(n)]` annotation.
    pub max_inflight: Option<MaxInflightAnnotation>,
    pub span: Span,
}

#[derive(Debug, Clone)]
pub struct AbstractTrfDef {
    pub visibility: Option<Visibility>,
    pub name: String,
    pub type_params: Vec<GenericParam>,
    pub input_ty: TypeExpr,
    pub output_ty: TypeExpr,
    pub span: Span,
}

// ── FlwDef (2-7) ──────────────────────────────────────────────────────────────

/// Merge mode for `par [A, B] |> Merge.ordered` / `Merge.any` (v51.2.0).
#[derive(Debug, Clone, PartialEq)]
pub enum MergeMode {
    /// Collect results in declaration order (default).
    Ordered,
    /// Collect results in completion order (intentional separation for future tokio support).
    Any,
}

/// A single step in a FlwDef pipeline.
#[derive(Debug, Clone)]
pub enum FlwStep {
    /// Single stage: `StageName`
    Stage(String),
    /// Parallel group: `par [A, B, ...]`
    Par(Vec<String>),
    /// Distributed parallel group: `par_distributed [A, B, ...]` — v22.2.0
    ParDistributed(Vec<String>),
    /// Side-effect tap: `|> tap(observer_fn)` — passes value through unchanged (v16.8.0)
    Tap(Box<Expr>),
    /// Debug tap: `|> inspect` — prints value via vmvalue_repr and passes through (v16.8.0)
    Inspect,
    /// Merge par results: `|> Merge.ordered` / `|> Merge.any` (v51.2.0)
    Merge(MergeMode),
}

impl FlwStep {
    /// Return all stage names referenced by this step.
    pub fn stage_names(&self) -> Vec<&str> {
        match self {
            FlwStep::Stage(s) => vec![s.as_str()],
            FlwStep::Par(names) | FlwStep::ParDistributed(names) => names.iter().map(|s| s.as_str()).collect(),
            FlwStep::Tap(_) | FlwStep::Inspect | FlwStep::Merge(_) => vec![],
        }
    }

    /// Render as a display string (e.g. `par [A, B]` or `A`).
    pub fn display_str(&self) -> String {
        match self {
            FlwStep::Stage(s) => s.clone(),
            FlwStep::Par(names) => format!("par [{}]", names.join(", ")),
            FlwStep::ParDistributed(names) => format!("par_distributed [{}]", names.join(", ")),
            FlwStep::Tap(_) => "tap(...)".to_string(),
            FlwStep::Inspect => "inspect".to_string(),
            FlwStep::Merge(MergeMode::Ordered) => "Merge.ordered".to_string(),
            FlwStep::Merge(MergeMode::Any) => "Merge.any".to_string(),
        }
    }
}

#[derive(Debug, Clone)]
pub struct FlwDef {
    pub name: String,
    /// Ordered list of steps (single stage or parallel group).
    pub steps: Vec<FlwStep>,
    /// If Some, this pipeline threads a ctx argument to each stage call.
    /// e.g. `seq Pipeline(ctx) = A |> B |> C` → ctx_param = Some("ctx")
    pub ctx_param: Option<String>,
    /// v19.1.0: `#[streaming]` annotation — enables chunk-based evaluation.
    pub streaming: Option<StreamingAnnotation>,
    /// v22.4.0: `#[trigger(...)]` annotation — event-driven pipeline trigger.
    pub trigger: Option<TriggerAnnotation>,
    pub span: Span,
}

#[derive(Debug, Clone)]
pub struct FlwSlot {
    pub name: String,
    pub abstract_trf_ty: Option<TypeExpr>,
    pub input_ty: TypeExpr,
    pub output_ty: TypeExpr,
    pub span: Span,
}

#[derive(Debug, Clone)]
pub struct AbstractFlwDef {
    pub visibility: Option<Visibility>,
    pub name: String,
    pub type_params: Vec<GenericParam>,
    pub slots: Vec<FlwSlot>,
    pub span: Span,
}

#[derive(Debug, Clone)]
pub enum SlotImpl {
    Global(String),
    Local(String),
}

#[derive(Debug, Clone)]
pub struct FlwBindingDef {
    pub visibility: Option<Visibility>,
    pub name: String,
    pub template: String,
    pub type_args: Vec<TypeExpr>,
    pub bindings: Vec<(String, SlotImpl)>,
    pub span: Span,
}

// ── CapDef / ImplDef (v0.4.0) ─────────────────────────────────────────────────

/// A single field declaration inside `cap Eq<T> = { equals: T -> T -> Bool }`.
#[derive(Debug, Clone)]
pub struct CapField {
    pub name: String,
    pub ty: TypeExpr,
    pub span: Span,
}

/// A single method declaration inside an `interface`.
#[derive(Debug, Clone)]
pub struct InterfaceMethod {
    pub name: String,
    pub ty: TypeExpr,
    pub span: Span,
}

/// `interface Show { show: Self -> String }`
/// `interface Source<+T> { fn next() -> Option<T> }` (v18.6.0)
#[derive(Debug, Clone)]
pub struct InterfaceDecl {
    pub visibility: Option<Visibility>,
    pub name: String,
    pub super_interface: Option<String>,
    pub type_params: Vec<GenericParam>,  // v18.6.0: `<+T>` / `<-T>` / `<T>`
    pub methods: Vec<InterfaceMethod>,
    pub span: Span,
}

/// `impl Show, Eq for UserRow { ... }` or auto-synthesized `impl Show for UserRow`.
#[derive(Debug, Clone)]
pub struct InterfaceImplDecl {
    pub interface_names: Vec<String>,
    pub type_name: String,
    pub type_params: Vec<GenericParam>,
    pub methods: Vec<(String, Expr)>,
    pub is_auto: bool,
    pub span: Span,
}

/// `cap Eq<T> = { equals: T -> T -> Bool }`  Ecapability definition.
#[derive(Debug, Clone)]
pub struct CapDef {
    pub visibility: Option<Visibility>,
    pub name: String,
    pub type_params: Vec<GenericParam>, // ["T"] for cap Eq<T>
    pub fields: Vec<CapField>,
    pub span: Span,
}

/// `impl Eq<Int> { fn equals(a: Int, b: Int) -> Bool { ... } }`  Ecapability implementation.
#[derive(Debug, Clone)]
pub struct ImplDef {
    pub cap_name: String,
    pub type_args: Vec<TypeExpr>, // [Int] for impl Eq<Int>
    pub methods: Vec<FnDef>,
    pub span: Span,
}

// ── TestDef (v0.8.0) ─────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct TestDef {
    pub name: String, // description string literal
    pub body: Block,
    pub span: Span,
}

// ── BenchDef (v1.8.0) ────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct BenchDef {
    pub description: String,
    pub body: Block,
    pub span: Span,
}


// ── RuneUseNames (v4.1.0) ────────────────────────────────────────────────────

/// Which names to import from a sibling rune module file.
#[derive(Debug, Clone, PartialEq)]
pub enum RuneUseNames {
    /// `use connection.{ connect, close }`
    Specific(Vec<String>),
    /// `use query.*`
    Wildcard,
}

// ── EffectDef stub (v1.5.0; Effect enum removed in v35.4.0) ──────────────────
// Kept as a stub so that `effect Foo` declarations in source still parse
// without cascading compile errors across the codebase.

#[derive(Debug, Clone)]
pub struct EffectDef {
    pub visibility: Option<Visibility>,
    pub name: String,
    pub span: Span,
}

// ── Item (2-1) ────────────────────────────────────────────────────────────────

/// import 構文の種別（v48.1.0）
#[derive(Debug, Clone, PartialEq)]
pub enum ImportKind {
    /// fav.toml [runes] に宣言されたパッケージ: `import kafka`
    Package,
    /// ./ から始まる相対パス: `import "./src/helpers"` (v48.2.0 以降)
    Local,
    /// 従来の文字列パス: `import rune "kafka"` / `import "models/user"`
    Legacy,
}

#[derive(Debug, Clone)]
#[allow(clippy::large_enum_variant)]
pub enum Item {
    TypeDef(TypeDef),
    EffectDef(EffectDef),
    FnDef(FnDef),
    TrfDef(TrfDef),
    AbstractTrfDef(AbstractTrfDef),
    FlwDef(FlwDef),
    PipelineDef(PipelineDef), // v22.5.0
    AbstractFlwDef(AbstractFlwDef),
    FlwBindingDef(FlwBindingDef),
    NamespaceDecl(String, Span), // namespace data.users
    UseDecl(Vec<String>, Span),  // use data.users.create ↁE["data","users","create"]
    /// `use connection.{ connect, close }` or `use query.*` — rune-internal file import (v4.1.0)
    RuneUse {
        module: String,
        names: RuneUseNames,
        span: Span,
    },
    ImportDecl {
        path: String,
        alias: Option<String>,
        is_rune: bool,
        is_public: bool,
        kind: ImportKind,   // v48.1.0
        is_wildcard: bool,  // v56.7.0: `import "path" as alias.*`
        span: Span,
    },
    InterfaceDecl(InterfaceDecl),
    InterfaceImplDecl(InterfaceImplDecl),
    CapDef(CapDef),   // cap Eq<T> = { ... }
    ImplDef(ImplDef), // impl Eq<Int> { ... }
    TestDef(TestDef),   // test "description" { ... }
    TestGroup {         // test_group "name" { test ... }  (v16.7.0)
        name: String,
        tests: Vec<TestDef>,
        span: Span,
    },
    BenchDef(BenchDef), // bench "description" { ... }  (v1.8.0)
    AliasDecl {
        name: String,
        params: Vec<String>,
        ty: TypeExpr,
        span: Span,
    },
    /// `use String as S` — namespace alias (v16.6.0)
    UseAlias {
        original: String,
        alias: String,
        span: Span,
    },
    /// `schema Orders { id: Int, amount: Float }` — インライン schema 定義（v36.1.0）
    SchemaDef(SchemaDef),
    /// `cep pattern Name { ... }` — CEP パターン宣言 (v42.1.0)
    CepPatternDef(CepPatternDef),
    /// `const NAME: Type = expr` — コンパイル時定数宣言（v71.4.0）
    ConstDef(ConstDef),
    /// `api Name { GET /path -> Type }` — REST エンドポイント宣言（v102.1.0）
    ApiDecl(ApiDecl),
    /// `data_product Name { owner: ... }` — データ製品宣言（v103.1.0）
    DataProduct(DataProductDecl),
}

// ── CepPatternDef (v42.1.0) ──────────────────────────────────────────────────

/// CEP パターン式 (v42.2.0)
#[derive(Debug, Clone)]
pub enum CepExpr {
    /// 単純イベント名: `Login`
    Event(String),
    /// 順序結合: `seq(Login, Purchase)`
    Seq(Vec<CepExpr>),
    /// 選択: `any(DiskFull, OOM, NetworkDown)`
    Any(Vec<CepExpr>),
    /// 否定: `not(Login)`
    Not(Box<CepExpr>),
}

/// 単一イベント節: `Login within 60` (v42.1.0); expr 拡張 v42.2.0
#[derive(Debug, Clone)]
pub struct CepClause {
    pub expr: CepExpr,          // v42.2.0: event: String → expr: CepExpr
    pub within_secs: Option<i64>,
    pub span: Span,
}

/// `cep pattern Name { clause... }` — CEP パターン宣言 (v42.1.0)
#[derive(Debug, Clone)]
pub struct CepPatternDef {
    pub name: String,
    pub body: Vec<CepClause>,
    pub span: Span,
}

// ── ConstDef (v71.4.0) ───────────────────────────────────────────────────────

/// `const NAME: Type = expr` — コンパイル時定数宣言（v71.4.0）
#[derive(Debug, Clone)]
pub struct ConstDef {
    pub name: String,
    pub ty: TypeExpr,
    pub value: Expr,
    pub span: Span,
}

// ── SchemaDef (v36.1.0) ──────────────────────────────────────────────────────

/// インライン schema 定義: `schema Orders { id: Int, amount: Float }` (v36.1.0)
#[derive(Debug, Clone)]
pub struct SchemaDef {
    pub name: String,
    pub fields: Vec<(String, TypeExpr)>,
    pub span: Span,
}

// ── ExpectStmt (v36.2.0) ─────────────────────────────────────────────────────

/// `expect <target> { <rules> }` — データ品質ルール宣言（v36.2.0）
#[derive(Debug, Clone)]
pub struct ExpectStmt {
    pub target: Box<Expr>,
    pub rules: Vec<Expr>,
    pub span: Span,
}

impl Item {
    pub fn span(&self) -> &Span {
        match self {
            Item::TypeDef(t) => &t.span,
            Item::EffectDef(e) => &e.span,
            Item::FnDef(f) => &f.span,
            Item::TrfDef(t) => &t.span,
            Item::AbstractTrfDef(t) => &t.span,
            Item::FlwDef(f) => &f.span,
            Item::AbstractFlwDef(f) => &f.span,
            Item::FlwBindingDef(f) => &f.span,
            Item::NamespaceDecl(_, s) => s,
            Item::UseDecl(_, s) => s,
            Item::RuneUse { span, .. } => span,
            Item::ImportDecl { span, .. } => span,
            Item::InterfaceDecl(d) => &d.span,
            Item::InterfaceImplDecl(d) => &d.span,
            Item::CapDef(c) => &c.span,
            Item::ImplDef(i) => &i.span,
            Item::TestDef(t) => &t.span,
            Item::TestGroup { span, .. } => span,
            Item::BenchDef(b) => &b.span,
            Item::AliasDecl { span, .. } => span,
            Item::UseAlias { span, .. } => span,
            Item::PipelineDef(pd) => &pd.span,
            Item::SchemaDef(s) => &s.span,
            Item::CepPatternDef(c) => &c.span,
            Item::ConstDef(c) => &c.span,  // v71.4.0
            Item::ApiDecl(a) => &a.span,       // v102.1.0
            Item::DataProduct(d) => &d.span,   // v103.1.0
        }
    }
}

// ── Program ───────────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct Program {
    /// Declared module path (`namespace data.users`). None = derived from file path.
    pub namespace: Option<String>,
    /// Import declarations (`use data.users.create`).
    pub uses: Vec<Vec<String>>,
    pub items: Vec<Item>,
}
