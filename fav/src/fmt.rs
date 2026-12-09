// src/fmt.rs — Favnir source formatter (Phase 2, v0.8.0)
//
// Entry point: `format_program(prog: &Program) -> String`
// Produces canonical Favnir source with 4-space indentation.

use crate::ast::*;

// ── public API ────────────────────────────────────────────────────────────────

/// v60.7.0: フォーマット設定（.favfmt ファイルから読み込む）
pub struct FmtConfig {
    /// 行長制限（将来バージョンで折り返しに使用予定、現在は保持のみ）
    pub max_line_length: usize,
    /// インデント幅（将来バージョンで Formatter に注入予定、現在は保持のみ）
    pub indent_width: usize,
    /// `//` コメント行を保持するか（v60.7.0 で有効）
    pub preserve_comments: bool,
    /// 末尾カンマポリシー（将来バージョンで使用予定、現在は保持のみ）
    pub trailing_comma: String,
}

impl Default for FmtConfig {
    fn default() -> Self {
        FmtConfig {
            max_line_length: 100,
            indent_width: 4,
            preserve_comments: true,
            trailing_comma: "always".to_string(),
        }
    }
}

impl FmtConfig {
    /// `.favfmt` TOML 文字列をパースして FmtConfig を生成する
    pub fn from_toml_str(s: &str) -> Self {
        let mut cfg = FmtConfig::default();
        for line in s.lines() {
            let line = line.trim();
            if line.starts_with('#') || line.is_empty() {
                continue;
            }
            if let Some((k, v)) = line.split_once('=') {
                match k.trim() {
                    "max_line_length" => {
                        if let Ok(n) = v.trim().parse::<usize>() {
                            cfg.max_line_length = n;
                        }
                    }
                    "indent_width" => {
                        if let Ok(n) = v.trim().parse::<usize>() {
                            cfg.indent_width = n;
                        }
                    }
                    "preserve_comments" => {
                        cfg.preserve_comments = v.trim() == "true";
                    }
                    "trailing_comma" => {
                        cfg.trailing_comma =
                            v.trim().trim_matches('"').to_string();
                    }
                    _ => {}
                }
            }
        }
        cfg
    }
}

pub fn format_program(prog: &Program) -> String {
    let mut f = Formatter::new();
    f.program(prog)
}

/// v60.7.0: コメント保持・設定適用付きフォーマット
pub fn format_with_config(prog: &Program, source: &str, config: &FmtConfig) -> String {
    let formatted = format_program(prog);
    if config.preserve_comments {
        reinsert_comments(source, &formatted)
    } else {
        formatted
    }
}

/// オリジナルソース中の `//` コメント行をフォーマット済みソースに再挿入する
fn reinsert_comments(original: &str, formatted: &str) -> String {
    // フォーマッタが式を複数行に展開することがあるため、行全体の完全一致ではなく
    // 「ブレース前のプレフィックス」を anchor として前方一致マッチを行う。
    fn make_anchor(s: &str) -> String {
        let t = s.trim();
        // `{` より前の部分をアンカーとして使用する（フォーマッタが展開した場合でも先頭行が一致する）
        let pos = t.find('{').unwrap_or(t.len());
        let prefix = t[..pos].trim_end();
        if prefix.len() >= 4 {
            prefix.to_string()
        } else {
            // `}` のような短い行はアンカーとして使用しない（誤マッチを防ぐ）
            String::new()
        }
    }

    // (anchor, コメント行リスト) の順序付きリストを構築
    let mut comment_blocks: Vec<(String, Vec<String>)> = Vec::new();
    let mut pending: Vec<String> = Vec::new();

    for line in original.lines() {
        let trimmed = line.trim();
        if trimmed.starts_with("//") {
            pending.push(line.to_string());
        } else if !pending.is_empty() {
            let anchor = make_anchor(trimmed);
            if !anchor.is_empty() {
                comment_blocks.push((anchor, std::mem::take(&mut pending)));
            } else {
                // anchor が短すぎる（`}` 等）→ trailing として末尾に追記
                pending.clear();
            }
        }
    }
    // ファイル末尾のコメント（次の非コメント行なし）
    let trailing: Vec<String> = pending;

    // フォーマット済みソースにコメントを挿入
    let mut result: Vec<String> = Vec::new();
    let mut used = vec![false; comment_blocks.len()];

    for line in formatted.lines() {
        let key = make_anchor(line.trim());
        // 未使用のコメントブロックのうち、anchor が key のプレフィックスと一致する最初のものを挿入
        for (i, (anchor, comments)) in comment_blocks.iter().enumerate() {
            if !used[i] && !anchor.is_empty() && key.starts_with(anchor.as_str()) {
                for c in comments {
                    result.push(c.clone());
                }
                used[i] = true;
                break;
            }
        }
        result.push(line.to_string());
    }
    for c in &trailing {
        result.push(c.clone());
    }

    let mut out = result.join("\n");
    if !out.ends_with('\n') {
        out.push('\n');
    }
    out
}

// ── Formatter ─────────────────────────────────────────────────────────────────

struct Formatter {
    indent: usize,
}

impl Formatter {
    fn new() -> Self {
        Formatter { indent: 0 }
    }

    fn pad(&self) -> String {
        "    ".repeat(self.indent)
    }

    // ── Program ───────────────────────────────────────────────────────────────

    fn program(&mut self, prog: &Program) -> String {
        let mut parts: Vec<String> = Vec::new();

        if let Some(ns) = &prog.namespace {
            parts.push(format!("namespace {}", ns));
        }
        for use_path in &prog.uses {
            parts.push(format!("use {}", use_path.join(".")));
        }

        for item in &prog.items {
            parts.push(self.item(item));
        }

        let mut out = parts.join("\n\n");
        if !out.ends_with('\n') {
            out.push('\n');
        }
        out
    }

    // ── Item ──────────────────────────────────────────────────────────────────

    fn item(&mut self, item: &Item) -> String {
        match item {
            Item::NamespaceDecl(ns, _) => format!("namespace {}", ns),
            Item::UseDecl(path, _) => format!("use {}", path.join(".")),
            Item::RuneUse { module, names, .. } => {
                let ns = match names {
                    RuneUseNames::Specific(ns) => format!("{{ {} }}", ns.join(", ")),
                    RuneUseNames::Wildcard => "*".to_string(),
                };
                format!("use {}.{}", module, ns)
            }
            Item::ImportDecl {
                path,
                alias,
                is_public,
                is_wildcard,
                kind,
                ..
            } => {
                let public = if *is_public { "public " } else { "" };
                // v56.7.0: wildcard imports format as `as alias.*`
                let alias = match alias {
                    Some(a) if *is_wildcard => format!(" as {}.*", a),
                    Some(a) => format!(" as {}", a),
                    None => String::new(),
                };
                // v48.2.0: kind に応じて出力形式を切り替える（ラウンドトリップ保証）
                match kind {
                    crate::ast::ImportKind::Package => format!("{public}import {path}{alias}"),
                    _ => format!(r#"{public}import "{path}"{alias}"#),
                }
            }
            Item::EffectDef(ed) => self.effect_def(ed),
            Item::TypeDef(td) => self.type_def(td),
            Item::FnDef(fd) => self.fn_def(fd),
            Item::TrfDef(td) => self.trf_def(td),
            Item::AbstractTrfDef(td) => self.abstract_trf_def(td),
            Item::FlwDef(fd) => self.flw_def(fd),
            Item::AbstractFlwDef(fd) => self.abstract_flw_def(fd),
            Item::FlwBindingDef(fd) => self.flw_binding_def(fd),
            Item::InterfaceDecl(id) => self.interface_decl(id),
            Item::InterfaceImplDecl(d) => self.interface_impl_decl(d),
            Item::CapDef(cd) => self.cap_def(cd),
            Item::ImplDef(id) => self.impl_def(id),
            Item::TestDef(td) => self.test_def(td),
            Item::TestGroup { name, tests, .. } => {
                format!("test_group \"{}\" {{ {} tests }}", name, tests.len())
            }
            Item::BenchDef(bd) => self.bench_def(bd),
            Item::AliasDecl { name, params, ty, .. } => {
                if params.is_empty() {
                    format!("alias {} = {}", name, self.type_expr(ty))
                } else {
                    format!("alias {}<{}> = {}", name, params.join(", "), self.type_expr(ty))
                }
            }
            Item::UseAlias { original, alias, .. } => {
                format!("use {} as {}", original, alias)
            }
            Item::PipelineDef(pd) => format!("pipeline {} {{ ... }}", pd.name), // v22.5.0: fmt スタブ
            Item::SchemaDef(sd) => format!("schema {} {{ ... }}", sd.name), // v36.1.0: fmt スタブ
            Item::CepPatternDef(cd) => format!("cep pattern {} {{ ... }}", cd.name), // v42.1.0: fmt スタブ
            Item::ConstDef(cd) => format!("const {}: {} = {}", cd.name, self.type_expr(&cd.ty), self.expr(&cd.value)), // v71.4.0
            Item::ApiDecl(ad) => format!("api {} {{ ... }}", ad.name), // v102.1.0: fmt スタブ
            Item::DataProduct(dp) => format!("data_product {} {{ ... }}", dp.name), // v103.1.0: fmt スタブ
        }
    }

    fn effect_def(&mut self, ed: &EffectDef) -> String {
        let vis = fmt_visibility(ed.visibility.as_ref());
        format!("{}effect {}", vis, ed.name)
    }

    // ── TypeDef ───────────────────────────────────────────────────────────────

    fn type_def(&mut self, td: &TypeDef) -> String {
        let vis = fmt_visibility(td.visibility.as_ref());
        let params = fmt_type_params(&td.type_params);
        match &td.body {
            TypeBody::Record(fields) => {
                let field_strs: Vec<String> = fields
                    .iter()
                    .map(|f| format!("    {}: {}", f.name, self.type_expr(&f.ty)))
                    .collect();
                format!(
                    "{}type {}{} = {{\n{}\n}}",
                    vis,
                    td.name,
                    params,
                    field_strs.join("\n")
                )
            }
            TypeBody::Sum(variants) => {
                let var_strs: Vec<String> = variants
                    .iter()
                    .map(|v| format!("    | {}", self.variant(v)))
                    .collect();
                format!(
                    "{}type {}{} =\n{}",
                    vis,
                    td.name,
                    params,
                    var_strs.join("\n")
                )
            }
            TypeBody::Alias(target) => {
                let prefix = if td.is_phantom {
                    "phantom "
                } else if td.is_opaque {
                    "opaque "
                } else {
                    ""
                };
                format!(
                    "{}type {}{} = {}{}",
                    vis,
                    td.name,
                    params,
                    prefix,
                    self.type_expr(target)
                )
            }
            TypeBody::Wrapper(inner) => {
                let with_part = if td.with_interfaces.is_empty() {
                    String::new()
                } else {
                    format!(" with {}", td.with_interfaces.join(", "))
                };
                format!("{}type {}({}){}", vis, td.name, self.type_expr(inner), with_part)
            }
        }
    }

    fn variant(&mut self, v: &Variant) -> String {
        match v {
            Variant::Unit(name, _) => name.clone(),
            Variant::Tuple(name, tys, _) => {
                let args: Vec<String> = tys.iter().map(|ty| self.type_expr(ty)).collect();
                format!("{}({})", name, args.join(", "))
            }
            Variant::Record(name, fields, _) => {
                let fs: Vec<String> = fields
                    .iter()
                    .map(|f| format!("{}: {}", f.name, self.type_expr(&f.ty)))
                    .collect();
                format!("{} {{ {} }}", name, fs.join("  "))
            }
        }
    }

    // ── FnDef ─────────────────────────────────────────────────────────────────

    fn fn_def(&mut self, fd: &FnDef) -> String {
        // v46.1.0: emit #[test] annotation before fn
        let test_prefix = if fd.is_test { "#[test]\n" } else { "" };
        let vis = fmt_visibility(fd.visibility.as_ref());
        let params = fmt_type_params(&fd.type_params);
        let args = self.params(&fd.params);
        if let Some(ret_ty) = &fd.return_ty {
            let ret = self.type_expr(ret_ty);
            let body = self.block(&fd.body);
            format!(
                "{}{}fn {}{}{}{} {}",
                test_prefix,
                vis,
                fd.name,
                params,
                args,
                ret_arrow(&ret),
                body
            )
        } else {
            let body = if fd.body.stmts.is_empty() {
                format!("= {}", self.expr(&fd.body.expr))
            } else {
                self.block(&fd.body)
            };
            format!(
                "{}{}fn {}{}{} {}",
                test_prefix, vis, fd.name, params, args, body
            )
        }
    }

    fn params(&mut self, params: &[Param]) -> String {
        let ps: Vec<String> = params
            .iter()
            .map(|p| format!("{}: {}", p.name, self.type_expr(&p.ty)))
            .collect();
        format!("({})", ps.join(", "))
    }

    // ── TrfDef ────────────────────────────────────────────────────────────────

    fn trf_def(&mut self, td: &TrfDef) -> String {
        let vis = fmt_visibility(td.visibility.as_ref());
        let type_params = fmt_type_params(&td.type_params);
        let input = self.type_expr(&td.input_ty);
        let output = self.type_expr(&td.output_ty);
        let body = self.block(&td.body);
        // stage syntax: stage Name<T>: Input -> Output = |params| { body }
        // params are lambda params (just names, types come from input_ty)
        let lambda = if td.params.is_empty() {
            String::new()
        } else {
            let names: Vec<&str> = td.params.iter().map(|p| p.name.as_str()).collect();
            format!("|{}| ", names.join(", "))
        };
        format!(
            "{}stage {}{}: {} -> {} = {}{}",
            vis, td.name, type_params, input, output, lambda, body
        )
    }

    fn abstract_trf_def(&mut self, td: &AbstractTrfDef) -> String {
        let vis = fmt_visibility(td.visibility.as_ref());
        let input = self.type_expr(&td.input_ty);
        let output = self.type_expr(&td.output_ty);
        format!(
            "{}abstract stage {}: {} -> {}",
            vis, td.name, input, output
        )
    }

    // ── FlwDef ────────────────────────────────────────────────────────────────

    fn flw_def(&mut self, fd: &FlwDef) -> String {
        let steps: Vec<String> = fd.steps.iter().map(|s| s.display_str()).collect();
        let ctx_part = fd.ctx_param.as_ref().map(|p| format!("({})", p)).unwrap_or_default();
        format!("seq {}{} = {}", fd.name, ctx_part, steps.join(" |> "))
    }

    fn abstract_flw_def(&mut self, fd: &AbstractFlwDef) -> String {
        let vis = fmt_visibility(fd.visibility.as_ref());
        let params = fmt_type_params(&fd.type_params);
        let slots: Vec<String> = fd
            .slots
            .iter()
            .map(|slot| {
                format!(
                    "    {}: {} -> {}",
                    slot.name,
                    self.type_expr(&slot.input_ty),
                    self.type_expr(&slot.output_ty),
                )
            })
            .collect();
        format!(
            "{}abstract seq {}{} {{\n{}\n}}",
            vis,
            fd.name,
            params,
            slots.join("\n")
        )
    }

    fn flw_binding_def(&mut self, fd: &FlwBindingDef) -> String {
        let vis = fmt_visibility(fd.visibility.as_ref());
        let type_args = if fd.type_args.is_empty() {
            String::new()
        } else {
            format!(
                "<{}>",
                fd.type_args
                    .iter()
                    .map(|t| self.type_expr(t))
                    .collect::<Vec<_>>()
                    .join(", ")
            )
        };
        let bindings: Vec<String> = fd
            .bindings
            .iter()
            .map(|(slot, imp)| format!("    {} <- {}", slot, fmt_slot_impl(imp)))
            .collect();
        format!(
            "{}seq {} = {}{} {{\n{}\n}}",
            vis,
            fd.name,
            fd.template,
            type_args,
            bindings.join("\n")
        )
    }

    fn interface_decl(&mut self, id: &InterfaceDecl) -> String {
        let vis = fmt_visibility(id.visibility.as_ref());
        let super_part = id
            .super_interface
            .as_ref()
            .map(|s| format!(" : {}", s))
            .unwrap_or_default();
        let methods: Vec<String> = id
            .methods
            .iter()
            .map(|m| format!("    {}: {}", m.name, self.type_expr(&m.ty)))
            .collect();
        format!(
            "{}interface {}{} {{\n{}\n}}",
            vis,
            id.name,
            super_part,
            methods.join("\n")
        )
    }

    fn interface_impl_decl(&mut self, id: &InterfaceImplDecl) -> String {
        let ifaces = id.interface_names.join(", ");
        if id.is_auto {
            format!("impl {} for {}", ifaces, id.type_name)
        } else {
            let methods: Vec<String> = id
                .methods
                .iter()
                .map(|(name, expr)| format!("    {} = {}", name, self.expr(expr)))
                .collect();
            format!(
                "impl {} for {} {{\n{}\n}}",
                ifaces,
                id.type_name,
                methods.join("\n")
            )
        }
    }

    // ── CapDef ────────────────────────────────────────────────────────────────

    fn cap_def(&mut self, cd: &CapDef) -> String {
        let vis = fmt_visibility(cd.visibility.as_ref());
        let params = fmt_type_params(&cd.type_params);
        let fields: Vec<String> = cd
            .fields
            .iter()
            .map(|f| format!("    {}: {}", f.name, self.type_expr(&f.ty)))
            .collect();
        format!(
            "{}cap {}{} = {{\n{}\n}}",
            vis,
            cd.name,
            params,
            fields.join("\n")
        )
    }

    // ── ImplDef ───────────────────────────────────────────────────────────────

    fn impl_def(&mut self, id: &ImplDef) -> String {
        let type_args: Vec<String> = id.type_args.iter().map(|t| self.type_expr(t)).collect();
        let type_args_str = if type_args.is_empty() {
            String::new()
        } else {
            format!("<{}>", type_args.join(", "))
        };
        self.indent += 1;
        let methods: Vec<String> = id
            .methods
            .iter()
            .map(|m| {
                let s = self.fn_def(m);
                format!("{}{}", self.pad(), s)
            })
            .collect();
        self.indent -= 1;
        format!(
            "impl {}{} {{\n{}\n}}",
            id.cap_name,
            type_args_str,
            methods.join("\n\n")
        )
    }

    // ── TestDef ───────────────────────────────────────────────────────────────

    fn test_def(&mut self, td: &TestDef) -> String {
        let body = self.block(&td.body);
        format!("test {:?} {}", td.name, body)
    }

    fn bench_def(&mut self, bd: &BenchDef) -> String {
        let body = self.block(&bd.body);
        format!("bench {:?} {}", bd.description, body)
    }

    // ── Block ─────────────────────────────────────────────────────────────────

    fn block(&mut self, block: &Block) -> String {
        // Empty block with just a unit literal → `{}`
        if block.stmts.is_empty() {
            if let Expr::Lit(Lit::Unit, _) = block.expr.as_ref() {
                return "{}".to_string();
            }
        }

        self.indent += 1;
        let pad = self.pad();

        let mut lines: Vec<String> = Vec::new();
        for stmt in &block.stmts {
            lines.push(format!("{}{}", pad, self.stmt(stmt)));
        }
        // Final expression
        let final_expr = self.expr(&block.expr);
        lines.push(format!("{}{}", pad, final_expr));

        self.indent -= 1;
        let close_pad = self.pad();

        format!("{{\n{}\n{}}}", lines.join("\n"), close_pad)
    }

    // ── Stmt ──────────────────────────────────────────────────────────────────

    fn stmt(&mut self, stmt: &Stmt) -> String {
        match stmt {
            Stmt::Bind(b) => {
                let pat = self.pattern(&b.pattern);
                let ann = b
                    .annotated_ty
                    .as_ref()
                    .map(|ty| format!(": {}", self.type_expr(ty)))
                    .unwrap_or_default();
                let expr = self.expr(&b.expr);
                format!("bind {}{} <- {};", pat, ann, expr)
            }
            Stmt::Expr(e) => {
                format!("{};", self.expr(e))
            }
            Stmt::Chain(c) => {
                let expr = self.expr(&c.expr);
                format!("chain {} <- {};", c.name, expr)
            }
            Stmt::Yield(y) => {
                let expr = self.expr(&y.expr);
                format!("yield {};", expr)
            }
            Stmt::Return(r) => {
                let expr = self.expr(&r.expr);
                format!("return {}", expr)
            }
            Stmt::ForIn(f) => {
                let iter = self.expr(&f.iter);
                let body = self.block(&f.body);
                format!("for {} in {} {}", f.var, iter, body)
            }
            Stmt::Forall(f) => {
                let var = &f.vars[0];
                let ty = self.type_expr(&var.ty);
                let body = self.block(&f.body);
                if let Some(g) = &f.guard {
                    let guard = self.expr(g);
                    format!("forall {}: {} where {{ {} }} {}", var.name, ty, guard, body)
                } else {
                    format!("forall {}: {} {}", var.name, ty, body)
                }
            }
            Stmt::Expect(_) => String::new(), // v36.2.0 — fmt は v36.3 以降
        }
    }

    // ── Expr ──────────────────────────────────────────────────────────────────

    fn expr(&mut self, expr: &Expr) -> String {
        match expr {
            Expr::Lit(lit, _) => fmt_lit(lit),

            Expr::Ident(name, _) => name.clone(),

            Expr::Pipeline(steps, _) => {
                let parts: Vec<String> = steps.iter().map(|e| self.expr(e)).collect();
                parts.join(" |> ")
            }

            Expr::Apply(func, args, _) => {
                let f = self.expr(func);
                let as_: Vec<String> = args.iter().map(|a| self.expr(a)).collect();
                format!("{}({})", f, as_.join(", "))
            }

            Expr::TypeApply(func, type_args, _) => {
                let f = self.expr(func);
                let as_: Vec<String> = type_args.iter().map(|a| self.type_expr(a)).collect();
                format!("{}<{}>", f, as_.join(", "))
            }

            Expr::FieldAccess(obj, field, _) => {
                format!("{}.{}", self.expr(obj), field)
            }

            Expr::Block(b) => self.block(b),

            Expr::Match(scrutinee, arms, _) => {
                let s = self.expr(scrutinee);
                self.indent += 1;
                let pad = self.pad();
                let arm_strs: Vec<String> = arms
                    .iter()
                    .map(|arm| {
                        let pat = self.pattern(&arm.pattern);
                        let guard = arm
                            .guard
                            .as_ref()
                            .map(|g| format!(" where {}", self.expr(g)))
                            .unwrap_or_default();
                        let body = self.expr(&arm.body);
                        format!("{}{}{} => {}", pad, pat, guard, body)
                    })
                    .collect();
                self.indent -= 1;
                let close_pad = self.pad();
                format!("match {} {{\n{}\n{}}}", s, arm_strs.join("\n"), close_pad)
            }

            Expr::AssertMatches(expr, pattern, _) => {
                format!(
                    "assert_matches({}, {})",
                    self.expr(expr),
                    self.pattern(pattern)
                )
            }

            Expr::Collect(block, _) => {
                let b = self.block(block);
                format!("collect {}", b)
            }

            Expr::If(cond, then_block, else_block, _) => {
                let c = self.expr(cond);
                let t = self.block(then_block);
                match else_block {
                    Some(eb) => {
                        let e = self.block(eb);
                        format!("if {} {} else {}", c, t, e)
                    }
                    None => format!("if {} {}", c, t),
                }
            }

            Expr::Closure(params, body, _) => {
                let ps = params.join(", ");
                let b = self.expr(body);
                format!("|{}| {}", ps, b)
            }

            Expr::BinOp(op, lhs, rhs, _) => {
                let l = self.expr_paren_if_needed(lhs, op);
                let r = self.expr_paren_if_needed(rhs, op);
                format!("{} {} {}", l, fmt_binop(op), r)
            }

            Expr::RecordConstruct(name, fields, _) => {
                let fs: Vec<String> = fields
                    .iter()
                    .map(|(k, v)| format!("{}: {}", k, self.expr(v)))
                    .collect();
                format!("{} {{ {} }}", name, fs.join("  "))
            }

            Expr::FString(parts, multiline, _) => {
                if *multiline {
                    // f"""...""" 形式：インデントを保持。`"""` のみエスケープ
                    let mut out = String::from("f\"\"\"");
                    for part in parts {
                        match part {
                            FStringPart::Lit(s) => out.push_str(&fmt_fstring_triple_lit(s)),
                            FStringPart::Expr(expr) => {
                                out.push('{');
                                out.push_str(&self.expr(expr));
                                out.push('}');
                            }
                        }
                    }
                    out.push_str("\"\"\"");
                    out
                } else {
                    // f"..." 形式（正規化）
                    let mut out = String::from("f\"");
                    for part in parts {
                        match part {
                            FStringPart::Lit(s) => out.push_str(&fmt_fstring_lit(s)),
                            FStringPart::Expr(expr) => {
                                out.push('{');
                                out.push_str(&self.expr(expr));
                                out.push('}');
                            }
                        }
                    }
                    out.push('"');
                    out
                }
            }

            Expr::RecordSpread(base, updates, _) => {
                let fields: Vec<String> = updates
                    .iter()
                    .map(|(k, v)| format!("{}: {}", k, self.expr(v)))
                    .collect();
                if fields.is_empty() {
                    format!("{{ ...{} }}", self.expr(base))
                } else {
                    format!("{{ ...{}, {} }}", self.expr(base), fields.join(", "))
                }
            }

            Expr::RecordUpdate { base, fields, .. } => {
                let field_strs: Vec<String> = fields
                    .iter()
                    .map(|(k, v)| format!("{}: {}", k, self.expr(v)))
                    .collect();
                if field_strs.is_empty() {
                    format!("{{ {} | }}", self.expr(base))
                } else {
                    format!("{{ {} | {} }}", self.expr(base), field_strs.join(", "))
                }
            }

            Expr::EmitExpr(inner, _) => {
                format!("emit {}", self.expr(inner))
            }

            Expr::Question(inner, _) => {
                format!("{}?", self.expr(inner))
            }

            Expr::ListComp { expr, clauses, .. } => {
                let clauses_str = clauses
                    .iter()
                    .map(|c| match c {
                        crate::ast::CompClause::For { var, src, .. } => {
                            format!("{} <- {}", var, self.expr(src))
                        }
                        crate::ast::CompClause::Guard(g) => self.expr(g),
                    })
                    .collect::<Vec<_>>()
                    .join(", ");
                format!("[{} | {}]", self.expr(expr), clauses_str)
            }

            Expr::ResultComp { expr, clauses, .. } => {
                let clauses_str = clauses
                    .iter()
                    .map(|c| match c {
                        crate::ast::CompClause::For { var, src, .. } => {
                            format!("{} <- {}", var, self.expr(src))
                        }
                        crate::ast::CompClause::Guard(g) => self.expr(g),
                    })
                    .collect::<Vec<_>>()
                    .join(", ");
                format!("[? {} | {}]", self.expr(expr), clauses_str)
            }

            Expr::AssertSchema { ty_name, arg, .. } => {
                format!("assert_schema<{}>({})", ty_name, self.expr(arg))
            }
        }
    }

    /// Wrap in parens if needed for correct precedence inside a binop.
    fn expr_paren_if_needed(&mut self, expr: &Expr, _parent_op: &BinOp) -> String {
        match expr {
            // Binary operations always parenthesized to be safe
            Expr::BinOp(_, _, _, _) => format!("({})", self.expr(expr)),
            _ => self.expr(expr),
        }
    }

    // ── Pattern ───────────────────────────────────────────────────────────────

    fn pattern(&mut self, pat: &Pattern) -> String {
        match pat {
            Pattern::Wildcard(_) => "_".to_string(),
            Pattern::Lit(lit, _) => fmt_lit(lit),
            Pattern::Bind(name, _) => name.clone(),
            Pattern::Variant(name, inner, _) => match inner {
                None => name.clone(),
                Some(p) => format!("{}({})", name, self.pattern(p)),
            },
            Pattern::Record(fields, _) => {
                let fs: Vec<String> = fields
                    .iter()
                    .map(|fp| match fp {
                        PatternField::Pun(name, _) => name.clone(),
                        PatternField::Alias(name, p, _) => format!("{}: {}", name, self.pattern(p)),
                        PatternField::Wildcard(_) => "_".to_string(),
                    })
                    .collect();
                format!("{{ {} }}", fs.join(", "))
            }
            Pattern::Or(arms, _) => {
                arms.iter().map(|(p, guard)| {
                    let s = self.pattern(p);
                    if let Some(g) = guard {
                        format!("({} if {})", s, self.expr(g))
                    } else {
                        s
                    }
                }).collect::<Vec<_>>().join(" | ")
            }
            Pattern::List { head, tail, .. } => {
                let mut parts: Vec<String> = head.iter().map(|p| self.pattern(p)).collect();
                if let Some(name) = tail {
                    parts.push(format!("..{}", name));
                }
                format!("[{}]", parts.join(", "))
            }
            // as-pattern (v56.6.0)
            Pattern::As(name, inner, _) => format!("{} @ {}", name, self.pattern(inner)),
        }
    }

    // ── TypeExpr ──────────────────────────────────────────────────────────────

    fn type_expr(&self, ty: &TypeExpr) -> String {
        match ty {
            TypeExpr::Named(name, args, _) => {
                // v71.1.0: decode dimension-encoded names back to human-readable form.
                // `Vec#1536` with args [Float] → `Vec<Float>[1536]`
                // `Vec#?N`  with args [Float] → `Vec<Float>[N]`
                let (base_name, dim_suffix) = if let Some(idx) = name.find('#') {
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
                    format!("{}{}", base_name, dim_suffix)
                } else {
                    let as_: Vec<String> = args.iter().map(|a| self.type_expr(a)).collect();
                    format!("{}<{}>{}", base_name, as_.join(", "), dim_suffix)
                }
            }
            TypeExpr::Optional(inner, _) => format!("{}?", self.type_expr(inner)),
            TypeExpr::Fallible(inner, _) => format!("{}!", self.type_expr(inner)),
            TypeExpr::Arrow(from, to, _) => {
                format!("{} -> {}", self.type_expr(from), self.type_expr(to))
            }
            TypeExpr::TrfFn {
                input,
                output,
                ..
            } => {
                format!(
                    "{} -> {}",
                    self.type_expr(input),
                    self.type_expr(output),
                )
            }
            TypeExpr::Intersection(lhs, rhs, _) => {
                format!("{} & {}", self.type_expr(lhs), self.type_expr(rhs))
            }
            TypeExpr::RecordType(fields, row_var, _) => {
                let parts: Vec<String> = fields
                    .iter()
                    .map(|(n, t)| format!("{}: {}", n, self.type_expr(t)))
                    .collect();
                match row_var {
                    Some(r) => format!("{{ {} | {} }}", parts.join(", "), r),
                    None => format!("{{ {} }}", parts.join(", ")),
                }
            }
            TypeExpr::Schema(uri, _) => format!("schema \"{}\"", uri),
            TypeExpr::LinearArrow(a, b, _) => format!("{} -o {}", self.type_expr(a), self.type_expr(b)),
            TypeExpr::ConstInt(n, _) => format!("{}", n),
            TypeExpr::Hole(_) => "_".to_string(), // v61.7.0
        }
    }
}

// ── free helpers ──────────────────────────────────────────────────────────────

fn fmt_visibility(vis: Option<&Visibility>) -> &'static str {
    match vis {
        Some(Visibility::Public) => "public ",
        Some(Visibility::Internal) => "internal ",
        Some(Visibility::Private) => "private ",
        None => "",
    }
}

fn fmt_type_expr_simple(ty: &TypeExpr) -> String {
    use crate::ast::TypeExpr;
    match ty {
        TypeExpr::Named(name, args, _) if args.is_empty() => name.clone(),
        TypeExpr::Named(name, args, _) => {
            let as_: Vec<String> = args.iter().map(fmt_type_expr_simple).collect();
            format!("{}<{}>", name, as_.join(", "))
        }
        TypeExpr::Optional(inner, _) => format!("{}?", fmt_type_expr_simple(inner)),
        TypeExpr::Fallible(inner, _) => format!("{}!", fmt_type_expr_simple(inner)),
        TypeExpr::Arrow(from, to, _) => {
            format!("{} -> {}", fmt_type_expr_simple(from), fmt_type_expr_simple(to))
        }
        TypeExpr::Intersection(lhs, rhs, _) => {
            format!("{} & {}", fmt_type_expr_simple(lhs), fmt_type_expr_simple(rhs))
        }
        TypeExpr::RecordType(fields, row_var, _) => {
            let parts: Vec<String> = fields.iter().map(|(n, t)| format!("{}: {}", n, fmt_type_expr_simple(t))).collect();
            match row_var {
                Some(r) => format!("{{ {} | {} }}", parts.join(", "), r),
                None => format!("{{ {} }}", parts.join(", ")),
            }
        }
        TypeExpr::TrfFn { input, output, .. } => {
            format!("{} -> {}", fmt_type_expr_simple(input), fmt_type_expr_simple(output))
        }
        TypeExpr::Schema(uri, _) => format!("schema \"{}\"", uri),
        TypeExpr::LinearArrow(a, b, _) => format!("{} -o {}", fmt_type_expr_simple(a), fmt_type_expr_simple(b)),
        TypeExpr::ConstInt(n, _) => format!("{}", n),
        TypeExpr::Hole(_) => "_".to_string(), // v61.7.0
    }
}

fn fmt_type_params(params: &[crate::ast::GenericParam]) -> String {
    if params.is_empty() {
        String::new()
    } else {
        let parts: Vec<String> = params
            .iter()
            .map(|p| {
                if p.bounds.is_empty() {
                    p.name.clone()
                } else {
                    use crate::ast::TypeConstraint;
                    let bounds_str: Vec<String> = p.bounds.iter().map(|b| match b {
                        TypeConstraint::Interface(name) => format!("with {}", name),
                        TypeConstraint::HasField { name, ty } => {
                            format!("with {{ {}: {} }}", name, fmt_type_expr_simple(ty))
                        }
                    }).collect();
                    format!("{} {}", p.name, bounds_str.join(" "))
                }
            })
            .collect();
        format!("<{}>", parts.join(", "))
    }
}

fn fmt_fstring_lit(s: &str) -> String {
    let mut out = String::new();
    for ch in s.chars() {
        match ch {
            '{' => out.push_str("\\{"),
            '\n' => out.push_str("\\n"),
            '\t' => out.push_str("\\t"),
            '\r' => out.push_str("\\r"),
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            _ => out.push(ch),
        }
    }
    out
}

/// f"""...""" 内の Lit エスケープ（v61.5.0）
/// 改行はそのまま保持し、`"""` のみ `\"\"\"` にエスケープしてラウンドトリップを保証する。
fn fmt_fstring_triple_lit(s: &str) -> String {
    // `"""` を `\"\"\"` に置換してトリプルクォート終端の誤認識を防ぐ
    s.replace("\"\"\"", "\\\"\\\"\\\"")
}

fn fmt_slot_impl(imp: &SlotImpl) -> &str {
    match imp {
        SlotImpl::Global(name) | SlotImpl::Local(name) => name.as_str(),
    }
}

fn ret_arrow(ret: &str) -> String {
    if ret == "Unit" {
        " -> Unit".to_string()
    } else {
        format!(" -> {}", ret)
    }
}

fn fmt_lit(lit: &Lit) -> String {
    match lit {
        Lit::Int(n) => n.to_string(),
        Lit::Float(f) => {
            // Preserve decimal point
            let s = format!("{}", f);
            if s.contains('.') {
                s
            } else {
                format!("{}.0", s)
            }
        }
        Lit::Str(s) => format!("{:?}", s),
        Lit::Bool(b) => b.to_string(),
        Lit::Unit => "()".to_string(),
    }
}

fn fmt_binop(op: &BinOp) -> &'static str {
    match op {
        BinOp::Add => "+",
        BinOp::Sub => "-",
        BinOp::Mul => "*",
        BinOp::Div => "/",
        BinOp::And => "&&",
        BinOp::Or => "||",
        BinOp::Eq => "==",
        BinOp::NotEq => "!=",
        BinOp::Lt => "<",
        BinOp::Gt => ">",
        BinOp::LtEq => "<=",
        BinOp::GtEq => ">=",
        BinOp::NullCoalesce => "??",
    }
}

// ── tests ─────────────────────────────────────────────────────────────────────

#[cfg(test)]
mod tests {
    use super::format_program;
    use crate::frontend::parser::Parser;

    fn assert_idempotent(source: &str) {
        let prog1 = Parser::parse_str(source, "test.fav").expect("parse 1");
        let formatted = format_program(&prog1);
        let prog2 = Parser::parse_str(&formatted, "test.fav").expect("parse 2 (formatted)");
        let formatted2 = format_program(&prog2);
        assert_eq!(
            formatted, formatted2,
            "formatter is not idempotent.\nFirst pass:\n{}\nSecond pass:\n{}",
            formatted, formatted2
        );
    }

    #[test]
    fn fmt_simple_fn_is_idempotent() {
        assert_idempotent(
            r#"
public fn main() -> Unit {
    IO.println("Hello, Favnir!")
}
"#,
        );
    }

    #[test]
    fn fmt_sum_type_is_idempotent() {
        assert_idempotent(
            r#"
type Direction =
    | North
    | South
    | East
    | West

fn direction_name(d: Direction) -> String {
    match d {
        North => "North"
        South => "South"
        East => "East"
        West => "West"
    }
}
"#,
        );
    }

    #[test]
    fn fmt_trf_flw_is_idempotent() {
        assert_idempotent(
            r#"
stage Double: Int -> Int = |x| {
    x + x
}

seq Quadruple = Double |> Double

public fn main() -> Int {
    2 |> Quadruple
}
"#,
        );
    }

    #[test]
    fn fmt_if_else_is_idempotent() {
        assert_idempotent(
            r#"
fn abs(n: Int) -> Int {
    if n < 0 {
        0 - n
    } else {
        n
    }
}
"#,
        );
    }

    #[test]
    fn fmt_closure_and_bind_is_idempotent() {
        assert_idempotent(
            r#"
public fn main() -> Int {
    bind f <- |x| x + 1
    f(10)
}
"#,
        );
    }

    #[test]
    fn fmt_record_type_is_idempotent() {
        assert_idempotent(
            r#"
type User = {
    name: String
    age: Int
}
"#,
        );
    }

    #[test]
    fn fmt_test_def_is_idempotent() {
        assert_idempotent(
            r#"
fn add(a: Int, b: Int) -> Int {
    a + b
}

test "add works" {
    assert_eq(add(1, 2), 3)
}
"#,
        );
    }
}
