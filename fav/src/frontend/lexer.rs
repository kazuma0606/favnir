// Favnir Lexer
// Tasks: 1-1 (Token), 1-2 (Span), 1-3..1-12 (tokenization), 1-13 (tests)

// ── Span ─────────────────────────────────────────────────────────────────────

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct Span {
    pub file: String,
    pub start: usize, // byte offset (start)
    pub end: usize,   // byte offset (end, exclusive)
    pub line: u32,    // 1-based
    pub col: u32,     // 1-based
}

impl Span {
    pub fn new(file: impl Into<String>, start: usize, end: usize, line: u32, col: u32) -> Self {
        Span {
            file: file.into(),
            start,
            end,
            line,
            col,
        }
    }

    /// A zero-position span used when the source location is not available.
    pub fn dummy() -> Self {
        Span {
            file: String::new(),
            start: 0,
            end: 0,
            line: 0,
            col: 0,
        }
    }
}

// ── TokenKind ────────────────────────────────────────────────────────────────

#[derive(Debug, Clone, PartialEq)]
pub enum TokenKind {
    // Keywords
    Type,
    Fn,
    Trf,
    Abstract,
    Flw,
    Bind,
    Match,
    If,
    Else,
    Public,
    Internal,
    Private,
    Namespace,
    Use,
    Import,
    Interface,
    With,
    Invariant,
    Effect,
    Cap,
    Impl,
    For,
    Forall,
    In,
    Par,
    Stage,
    Seq,
    Chain,
    Yield,
    Return,
    Collect,
    Where,
    Test,
    TestGroup,
    Async,
    Bench,
    Alias,
    As,
    Pipeline, // v22.5.0: `pipeline` block keyword
    Api,         // v102.1.0: `api` block keyword
    DataProduct, // v103.1.0: `data_product` block keyword

    // Effect keywords
    Pure,
    Io,
    Emit, // lowercase `emit` expression keyword

    // Symbols
    LArrow,           // <-
    PipeGt,           // |>
    Pipe,             // |
    PipePipe,         // ||
    Arrow,            // ->
    Bang,             // !
    Question,         // ?
    QuestionQuestion, // ??
    Amp,              // &
    AmpAmp,           // &&
    Colon,            // :
    Comma,            // ,
    Dot,              // .
    Hash,             // #
    LBrace,           // {
    RBrace,           // }
    LBracket,         // [
    RBracket,         // ]
    LParen,           // (
    RParen,           // )
    LAngle,           // <
    RAngle,           // >
    Eq,               // =
    FatArrow,         // =>
    Underscore,       // _

    // Arithmetic / comparison operators
    Plus,      // +
    Minus,     // -
    Star,      // *
    Slash,     // /
    EqEq,      // ==
    BangEq,    // !=
    LtEq,      // <=
    GtEq,      // >=
    Semicolon, // ;
    DotDotDot,    // ... (record spread, v16.3.0)
    DotDot,       // .. (list-pattern rest, v17.2.0)
    LinearArrow,  // -o (linear function type, v18.5.0)
    At,           // @  (v56.6.0: as-pattern)

    // Literals
    Int(i64),
    Float(f64),
    Str(String),
    FStringRaw(String),
    /// Triple-quote f-string raw content: f"""...""" (v61.5.0)
    FStringTripleRaw(String),
    Bool(bool),

    // Identifier
    Ident(String),

    // EOF
    Eof,
}

// ── Token ────────────────────────────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct Token {
    pub kind: TokenKind,
    pub span: Span,
}

impl Token {
    pub fn new(kind: TokenKind, span: Span) -> Self {
        Token { kind, span }
    }
}

// ── LexError ─────────────────────────────────────────────────────────────────

#[derive(Debug)]
pub struct LexError {
    pub message: String,
    pub span: Span,
}

impl LexError {
    pub fn new(message: impl Into<String>, span: Span) -> Self {
        LexError {
            message: message.into(),
            span,
        }
    }
}

impl std::fmt::Display for LexError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "error: {}\n  --> {}:{}:{}",
            self.message, self.span.file, self.span.line, self.span.col
        )
    }
}

// ── Lexer ────────────────────────────────────────────────────────────────────

pub struct Lexer {
    source: Vec<char>,
    file: String,
    pos: usize,
    line: u32,
    col: u32,
}

impl Lexer {
    pub fn new(source: &str, file: impl Into<String>) -> Self {
        Lexer {
            source: source.chars().collect(),
            file: file.into(),
            pos: 0,
            line: 1,
            col: 1,
        }
    }

    pub fn tokenize(&mut self) -> Result<Vec<Token>, LexError> {
        let mut tokens = Vec::new();
        loop {
            self.skip_whitespace_and_comments();
            if self.is_eof() {
                tokens.push(Token::new(TokenKind::Eof, self.span_here()));
                break;
            }
            tokens.push(self.next_token()?);
        }
        Ok(tokens)
    }

    // ── helpers ──────────────────────────────────────────────────────────────

    fn is_eof(&self) -> bool {
        self.pos >= self.source.len()
    }

    fn peek(&self) -> Option<char> {
        self.source.get(self.pos).copied()
    }

    fn peek2(&self) -> Option<char> {
        self.source.get(self.pos + 1).copied()
    }

    fn peek3(&self) -> Option<char> {
        self.source.get(self.pos + 2).copied()
    }

    fn advance(&mut self) -> char {
        let c = self.source[self.pos];
        self.pos += 1;
        if c == '\n' {
            self.line += 1;
            self.col = 1;
        } else {
            self.col += 1;
        }
        c
    }

    fn span_here(&self) -> Span {
        Span::new(&self.file, self.pos, self.pos, self.line, self.col)
    }

    fn span_from(&self, start_pos: usize, start_line: u32, start_col: u32) -> Span {
        Span::new(&self.file, start_pos, self.pos, start_line, start_col)
    }

    // ── whitespace / comments ─────────────────────────────────────────────────

    fn skip_whitespace_and_comments(&mut self) {
        loop {
            match self.peek() {
                Some(' ') | Some('\t') | Some('\r') | Some('\n') => {
                    self.advance();
                }
                Some('/') if self.peek2() == Some('/') => {
                    while !self.is_eof() && self.peek() != Some('\n') {
                        self.advance();
                    }
                }
                _ => break,
            }
        }
    }

    // ── main dispatch ─────────────────────────────────────────────────────────

    fn next_token(&mut self) -> Result<Token, LexError> {
        let sp = self.pos;
        let sl = self.line;
        let sc = self.col;

        let c = self.peek().unwrap();

        let kind = match c {
            // v61.5.0: f"""...""" — pos+1/+2/+3 すべてが '"' であることを確認
            'f' if self.peek2() == Some('"')
                && self.peek3() == Some('"')
                && self.source.get(self.pos + 3).copied() == Some('"') =>
            {
                self.advance(); // 'f'
                self.advance(); // '"' (1st)
                self.advance(); // '"' (2nd)
                self.advance(); // '"' (3rd)
                TokenKind::FStringTripleRaw(self.lex_fstring_triple(sp, sl, sc)?)
            }
            // f"..." （single-quote） — triple-quote 条件に該当しない場合すべて
            // f"" (空), f"hello", f""x 等も含む
            'f' if self.peek2() == Some('"')
                && !(self.peek3() == Some('"')
                    && self.source.get(self.pos + 3).copied() == Some('"')) =>
            {
                self.advance(); // 'f'
                self.advance(); // '"'
                TokenKind::FStringRaw(self.lex_fstring_raw(sp, sl, sc)?)
            }
            '$' if self.peek2() == Some('"') => {
                self.advance();
                self.advance();
                TokenKind::FStringRaw(self.lex_fstring_raw(sp, sl, sc)?)
            }
            '{' => {
                self.advance();
                TokenKind::LBrace
            }
            '}' => {
                self.advance();
                TokenKind::RBrace
            }
            '(' => {
                self.advance();
                TokenKind::LParen
            }
            ')' => {
                self.advance();
                TokenKind::RParen
            }
            '?' => {
                self.advance();
                if self.pos < self.source.len() && self.source[self.pos] == '?' {
                    self.advance();
                    TokenKind::QuestionQuestion
                } else {
                    TokenKind::Question
                }
            }
            '&' => {
                self.advance();
                if self.peek() == Some('&') {
                    self.advance();
                    TokenKind::AmpAmp
                } else {
                    TokenKind::Amp
                }
            }
            ':' => {
                self.advance();
                TokenKind::Colon
            }
            ',' => {
                self.advance();
                TokenKind::Comma
            }
            '.' if self.peek2() == Some('.') && self.peek3() == Some('.') => {
                self.advance(); // '.'
                self.advance(); // '.'
                self.advance(); // '.'
                TokenKind::DotDotDot
            }
            '.' if self.peek2() == Some('.') => {
                self.advance(); // '.'
                self.advance(); // '.'
                TokenKind::DotDot
            }
            '.' => {
                self.advance();
                TokenKind::Dot
            }
            '#' => {
                self.advance();
                TokenKind::Hash
            }
            '[' => {
                self.advance();
                TokenKind::LBracket
            }
            ']' => {
                self.advance();
                TokenKind::RBracket
            }
            '+' => {
                self.advance();
                TokenKind::Plus
            }
            '*' => {
                self.advance();
                TokenKind::Star
            }
            ';' => {
                self.advance();
                TokenKind::Semicolon
            }

            '=' => {
                self.advance();
                if self.peek() == Some('=') {
                    self.advance();
                    TokenKind::EqEq
                } else if self.peek() == Some('>') {
                    self.advance();
                    TokenKind::FatArrow
                } else {
                    TokenKind::Eq
                }
            }

            '!' => {
                self.advance();
                if self.peek() == Some('=') {
                    self.advance();
                    TokenKind::BangEq
                } else {
                    TokenKind::Bang
                }
            }

            '<' => {
                self.advance();
                match self.peek() {
                    Some('-') => {
                        self.advance();
                        TokenKind::LArrow
                    }
                    Some('=') => {
                        self.advance();
                        TokenKind::LtEq
                    }
                    _ => TokenKind::LAngle,
                }
            }

            '>' => {
                self.advance();
                if self.peek() == Some('=') {
                    self.advance();
                    TokenKind::GtEq
                } else {
                    TokenKind::RAngle
                }
            }

            '-' => {
                self.advance();
                if self.peek() == Some('>') {
                    self.advance();
                    TokenKind::Arrow
                } else if self.peek() == Some('o') {
                    // `-o` is linear arrow only when followed by a word boundary
                    let next_after = self.peek2();
                    let is_word_boundary = next_after
                        .map(|c: char| !c.is_alphanumeric() && c != '_')
                        .unwrap_or(true);
                    if is_word_boundary {
                        self.advance(); // consume 'o'
                        TokenKind::LinearArrow
                    } else {
                        TokenKind::Minus
                    }
                } else {
                    TokenKind::Minus
                }
            }

            '|' => {
                self.advance();
                if self.peek() == Some('>') {
                    self.advance();
                    TokenKind::PipeGt
                } else if self.peek() == Some('|') {
                    self.advance();
                    TokenKind::PipePipe
                } else {
                    TokenKind::Pipe
                }
            }

            '/' => {
                self.advance();
                TokenKind::Slash
            }

            '"' => self.lex_string()?,

            '0'..='9' => self.lex_number()?,

            '_' => {
                self.advance();
                if self
                    .peek()
                    .map(|ch| ch.is_alphanumeric() || ch == '_')
                    .unwrap_or(false)
                {
                    let mut name = String::from('_');
                    while self
                        .peek()
                        .map(|ch| ch.is_alphanumeric() || ch == '_')
                        .unwrap_or(false)
                    {
                        name.push(self.advance());
                    }
                    TokenKind::Ident(name)
                } else {
                    TokenKind::Underscore
                }
            }

            c if c.is_alphabetic() => self.lex_ident_or_keyword(),

            '@' => {
                self.advance();
                TokenKind::At // v56.6.0: as-pattern
            }

            other => {
                self.advance();
                let span = self.span_from(sp, sl, sc);
                return Err(LexError::new(
                    format!("unexpected character '{}'", other),
                    span,
                ));
            }
        };

        Ok(Token::new(kind, self.span_from(sp, sl, sc)))
    }

    // ── identifier / keyword ──────────────────────────────────────────────────

    fn lex_ident_or_keyword(&mut self) -> TokenKind {
        let mut name = String::new();
        while self
            .peek()
            .map(|c| c.is_alphanumeric() || c == '_')
            .unwrap_or(false)
        {
            name.push(self.advance());
        }
        match name.as_str() {
            "type" => TokenKind::Type,
            "fn" => TokenKind::Fn,
            "trf" => TokenKind::Trf,
            "abstract" => TokenKind::Abstract,
            "flw" => TokenKind::Flw,
            "bind" => TokenKind::Bind,
            "match" => TokenKind::Match,
            "if" => TokenKind::If,
            "else" => TokenKind::Else,
            "public" => TokenKind::Public,
            "internal" => TokenKind::Internal,
            "private" => TokenKind::Private,
            "namespace" => TokenKind::Namespace,
            "use" => TokenKind::Use,
            "import" => TokenKind::Import,
            "interface" => TokenKind::Interface,
            "with" => TokenKind::With,
            "invariant" => TokenKind::Invariant,
            "effect" => TokenKind::Effect,
            "cap" => TokenKind::Cap,
            "impl" => TokenKind::Impl,
            "for" => TokenKind::For,
            "forall" => TokenKind::Forall,
            "in" => TokenKind::In,
            "par" => TokenKind::Par,
            "stage" => TokenKind::Stage,
            "seq" => TokenKind::Seq,
            "chain" => TokenKind::Chain,
            "yield" => TokenKind::Yield,
            "return" => TokenKind::Return,
            "collect" => TokenKind::Collect,
            "where" => TokenKind::Where,
            "test" => TokenKind::Test,
            "test_group" => TokenKind::TestGroup,
            "async" => TokenKind::Async,
            "bench" => TokenKind::Bench,
            "alias" => TokenKind::Alias,
            "as" => TokenKind::As,
            "pipeline" => TokenKind::Pipeline,
            "api" => TokenKind::Api,
            "data_product" => TokenKind::DataProduct,
            "Pure" => TokenKind::Pure,
            "Io" => TokenKind::Io,
            "emit" => TokenKind::Emit,
            "true" => TokenKind::Bool(true),
            "false" => TokenKind::Bool(false),
            _ => TokenKind::Ident(name),
        }
    }

    // ── number ────────────────────────────────────────────────────────────────

    fn lex_number(&mut self) -> Result<TokenKind, LexError> {
        // v23.2.0: 16 進数リテラル（0x / 0X）
        // next_token() は advance しないため、入場時に '0' は pos にある
        if self.peek() == Some('0') && matches!(self.peek2(), Some('x') | Some('X')) {
            self.advance(); // '0'
            self.advance(); // 'x' or 'X'
            let mut hex = String::new();
            while self.peek().map(|c| c.is_ascii_hexdigit()).unwrap_or(false) {
                hex.push(self.advance());
            }
            if hex.is_empty() {
                return Err(LexError::new(
                    "invalid hex literal: expected hex digits after '0x'",
                    self.span_here(),
                ));
            }
            return i64::from_str_radix(&hex, 16).map(TokenKind::Int).map_err(|_| {
                LexError::new(
                    format!("hex literal '0x{}' overflows i64", hex),
                    self.span_here(),
                )
            });
        }

        let mut s = String::new();
        let mut is_float = false;

        // v45.7.0: accept `_` as digit separator (e.g. 1_000_000).
        // `_` is consumed but not pushed to `s`, so parse::<i64/f64>() works unchanged.
        // Trailing/consecutive underscores (e.g. `1_`, `1__000`) are silently accepted by
        // design — Favnir does not enforce strict separator rules.
        while self.peek().map(|c| c.is_ascii_digit() || c == '_').unwrap_or(false) {
            let ch = self.advance();
            if ch != '_' { s.push(ch); }
        }

        if self.peek() == Some('.') && self.peek2().map(|c| c.is_ascii_digit()).unwrap_or(false) {
            is_float = true;
            s.push(self.advance()); // '.'
            while self.peek().map(|c| c.is_ascii_digit() || c == '_').unwrap_or(false) {
                let ch = self.advance();
                if ch != '_' { s.push(ch); }
            }
        }

        if is_float {
            s.parse::<f64>()
                .map(TokenKind::Float)
                .map_err(|_| LexError::new(format!("invalid float '{}'", s), self.span_here()))
        } else {
            s.parse::<i64>()
                .map(TokenKind::Int)
                .map_err(|_| LexError::new(format!("invalid integer '{}'", s), self.span_here()))
        }
    }

    // ── string ────────────────────────────────────────────────────────────────

    fn lex_string(&mut self) -> Result<TokenKind, LexError> {
        self.advance(); // opening "
        let mut s = String::new();
        loop {
            match self.peek() {
                None => {
                    return Err(LexError::new(
                        "unterminated string literal",
                        self.span_here(),
                    ));
                }
                Some('"') => {
                    self.advance();
                    break;
                }
                Some('\\') => {
                    self.advance();
                    match self.peek() {
                        Some('n') => {
                            self.advance();
                            s.push('\n');
                        }
                        Some('t') => {
                            self.advance();
                            s.push('\t');
                        }
                        Some('r') => {
                            self.advance();
                            s.push('\r');
                        }
                        Some('"') => {
                            self.advance();
                            s.push('"');
                        }
                        Some('\\') => {
                            self.advance();
                            s.push('\\');
                        }
                        Some(c) => {
                            let span = self.span_here();
                            return Err(LexError::new(format!("unknown escape '\\{}'", c), span));
                        }
                        None => {
                            return Err(LexError::new(
                                "unterminated string escape",
                                self.span_here(),
                            ));
                        }
                    }
                }
                Some(_) => {
                    s.push(self.advance());
                }
            }
        }
        Ok(TokenKind::Str(s))
    }

    fn lex_fstring_raw(
        &mut self,
        start_pos: usize,
        start_line: u32,
        start_col: u32,
    ) -> Result<String, LexError> {
        let mut out = String::new();
        let mut depth = 0usize;
        while let Some(c) = self.peek() {
            match c {
                '"' if depth == 0 => {
                    self.advance();
                    return Ok(out);
                }
                '\\' => {
                    out.push(self.advance());
                    if self.peek().is_none() {
                        return Err(LexError::new(
                            "unterminated string interpolation escape",
                            self.span_from(start_pos, start_line, start_col),
                        ));
                    }
                    out.push(self.advance());
                }
                '{' => {
                    depth += 1;
                    out.push(self.advance());
                }
                '}' => {
                    depth = depth.saturating_sub(1);
                    out.push(self.advance());
                }
                _ => out.push(self.advance()),
            }
        }
        Err(LexError::new(
            "unterminated string interpolation literal",
            self.span_from(start_pos, start_line, start_col),
        ))
    }

    fn lex_fstring_triple(
        &mut self,
        start_pos: usize,
        start_line: u32,
        start_col: u32,
    ) -> Result<String, LexError> {
        let mut out = String::new();
        let mut depth = 0usize;
        loop {
            match self.peek() {
                None => {
                    return Err(LexError::new(
                        "unterminated triple-quote string interpolation",
                        self.span_from(start_pos, start_line, start_col),
                    ));
                }
                Some('"') if depth == 0 && self.peek2() == Some('"') && self.peek3() == Some('"') => {
                    self.advance(); // '"'
                    self.advance(); // '"'
                    self.advance(); // '"'
                    return Ok(out);
                }
                Some('\\') => {
                    out.push(self.advance());
                    if self.peek().is_some() {
                        out.push(self.advance());
                    }
                }
                Some('{') => {
                    depth += 1;
                    out.push(self.advance());
                }
                Some('}') => {
                    depth = depth.saturating_sub(1);
                    out.push(self.advance());
                }
                Some(_) => {
                    out.push(self.advance());
                }
            }
        }
    }
}

// ── Tests ─────────────────────────────────────────────────────────────────────

#[cfg(test)]
mod tests {
    use super::*;

    fn lex(src: &str) -> Vec<TokenKind> {
        Lexer::new(src, "test")
            .tokenize()
            .expect("lex error")
            .into_iter()
            .map(|t| t.kind)
            .collect()
    }

    fn lex_err(src: &str) -> String {
        Lexer::new(src, "test")
            .tokenize()
            .expect_err("expected lex error")
            .message
    }

    // keywords
    #[test]
    fn test_keywords() {
        let kinds = lex(
            "type fn trf abstract flw bind match if else public internal private namespace use import interface with invariant effect cap impl for forall",
        );
        assert_eq!(
            kinds,
            vec![
                TokenKind::Type,
                TokenKind::Fn,
                TokenKind::Trf,
                TokenKind::Abstract,
                TokenKind::Flw,
                TokenKind::Bind,
                TokenKind::Match,
                TokenKind::If,
                TokenKind::Else,
                TokenKind::Public,
                TokenKind::Internal,
                TokenKind::Private,
                TokenKind::Namespace,
                TokenKind::Use,
                TokenKind::Import,
                TokenKind::Interface,
                TokenKind::With,
                TokenKind::Invariant,
                TokenKind::Effect,
                TokenKind::Cap,
                TokenKind::Impl,
                TokenKind::For,
                TokenKind::Forall,
                TokenKind::Eof,
            ]
        );
    }

    // v0.5.0 keywords
    #[test]
    fn test_v05_keywords() {
        let kinds = lex("chain yield collect where");
        assert_eq!(
            kinds,
            vec![
                TokenKind::Chain,
                TokenKind::Yield,
                TokenKind::Collect,
                TokenKind::Where,
                TokenKind::Eof,
            ]
        );
    }

    #[test]
    fn test_effect_keywords() {
        let kinds = lex("Pure Io");
        assert_eq!(kinds, vec![TokenKind::Pure, TokenKind::Io, TokenKind::Eof]);
    }

    #[test]
    fn import_keyword_is_tokenized() {
        let toks = lex("import");
        assert_eq!(toks, vec![TokenKind::Import, TokenKind::Eof]);
    }

    // symbols
    #[test]
    fn test_symbols() {
        let kinds = lex("<- |> | || -> ! ? ?? & && : , . # [ ] { } ( ) = _");
        assert_eq!(
            kinds,
            vec![
                TokenKind::LArrow,
                TokenKind::PipeGt,
                TokenKind::Pipe,
                TokenKind::PipePipe,
                TokenKind::Arrow,
                TokenKind::Bang,
                TokenKind::Question,
                TokenKind::QuestionQuestion,
                TokenKind::Amp,
                TokenKind::AmpAmp,
                TokenKind::Colon,
                TokenKind::Comma,
                TokenKind::Dot,
                TokenKind::Hash,
                TokenKind::LBracket,
                TokenKind::RBracket,
                TokenKind::LBrace,
                TokenKind::RBrace,
                TokenKind::LParen,
                TokenKind::RParen,
                TokenKind::Eq,
                TokenKind::Underscore,
                TokenKind::Eof,
            ]
        );
    }

    #[test]
    fn test_angle_brackets() {
        let kinds = lex("< >");
        assert_eq!(
            kinds,
            vec![TokenKind::LAngle, TokenKind::RAngle, TokenKind::Eof]
        );
    }

    #[test]
    fn test_operators() {
        let kinds = lex("+ - * / == != <= >=");
        assert_eq!(
            kinds,
            vec![
                TokenKind::Plus,
                TokenKind::Minus,
                TokenKind::Star,
                TokenKind::Slash,
                TokenKind::EqEq,
                TokenKind::BangEq,
                TokenKind::LtEq,
                TokenKind::GtEq,
                TokenKind::Eof,
            ]
        );
    }

    // integer literals
    #[test]
    fn test_int_literal() {
        let kinds = lex("42 0 1000");
        assert_eq!(
            kinds,
            vec![
                TokenKind::Int(42),
                TokenKind::Int(0),
                TokenKind::Int(1000),
                TokenKind::Eof,
            ]
        );
    }

    // float literals
    #[test]
    fn test_float_literal() {
        let kinds = lex("3.14 0.5");
        assert_eq!(
            kinds,
            vec![
                TokenKind::Float(3.14),
                TokenKind::Float(0.5),
                TokenKind::Eof,
            ]
        );
    }

    // string literals
    #[test]
    fn test_string_literal() {
        let kinds = lex(r#""hello" "world""#);
        assert_eq!(
            kinds,
            vec![
                TokenKind::Str("hello".into()),
                TokenKind::Str("world".into()),
                TokenKind::Eof,
            ]
        );
    }

    #[test]
    fn test_string_escapes() {
        let kinds = lex(r#""\n\t\"\\""#);
        assert_eq!(
            kinds,
            vec![TokenKind::Str("\n\t\"\\".into()), TokenKind::Eof,]
        );
    }

    #[test]
    fn test_fstring_raw_token() {
        let kinds = lex(r#"$"Hello {name}!""#);
        assert_eq!(
            kinds,
            vec![
                TokenKind::FStringRaw("Hello {name}!".into()),
                TokenKind::Eof,
            ]
        );
    }

    /// v61.5.0: f"""...""" が FStringTripleRaw トークンを生成することを確認
    #[test]
    fn test_fstring_triple_raw_token() {
        let kinds = lex("f\"\"\"Hello {name}!\"\"\"");
        assert_eq!(
            kinds,
            vec![
                TokenKind::FStringTripleRaw("Hello {name}!".into()),
                TokenKind::Eof,
            ]
        );
    }

    /// v61.5.0: f"hello" は単一クォート FStringRaw であり FStringTripleRaw ではない
    #[test]
    fn test_fstring_double_quote_is_not_triple() {
        let kinds = lex(r#"f"hello""#);
        assert!(
            matches!(kinds.first(), Some(TokenKind::FStringRaw(s)) if s == "hello"),
            "f\"hello\" should produce FStringRaw, got {:?}",
            kinds
        );
        assert!(!matches!(kinds.first(), Some(TokenKind::FStringTripleRaw(_))));
    }

    // bool literals
    #[test]
    fn test_bool_literal() {
        let kinds = lex("true false");
        assert_eq!(
            kinds,
            vec![
                TokenKind::Bool(true),
                TokenKind::Bool(false),
                TokenKind::Eof,
            ]
        );
    }

    // identifiers
    #[test]
    fn test_identifiers() {
        let kinds = lex("foo bar_baz _private MyType");
        assert_eq!(
            kinds,
            vec![
                TokenKind::Ident("foo".into()),
                TokenKind::Ident("bar_baz".into()),
                TokenKind::Ident("_private".into()),
                TokenKind::Ident("MyType".into()),
                TokenKind::Eof,
            ]
        );
    }

    // underscore as wildcard
    #[test]
    fn test_underscore_standalone() {
        let kinds = lex("_");
        assert_eq!(kinds, vec![TokenKind::Underscore, TokenKind::Eof]);
    }

    // comment skipping
    #[test]
    fn test_comment_skip() {
        let kinds = lex("foo // this is a comment\nbar");
        assert_eq!(
            kinds,
            vec![
                TokenKind::Ident("foo".into()),
                TokenKind::Ident("bar".into()),
                TokenKind::Eof,
            ]
        );
    }

    // whitespace skipping
    #[test]
    fn test_whitespace_skip() {
        let kinds = lex("  foo   \t  bar  \n  baz  ");
        assert_eq!(
            kinds,
            vec![
                TokenKind::Ident("foo".into()),
                TokenKind::Ident("bar".into()),
                TokenKind::Ident("baz".into()),
                TokenKind::Eof,
            ]
        );
    }

    // error: unexpected character
    #[test]
    fn test_unexpected_char() {
        // @ is now a valid token (v56.6.0); use $ instead
        let msg = lex_err("foo $ bar");
        assert!(msg.contains("unexpected character '$'"));
    }

    // error: unterminated string
    #[test]
    fn test_unterminated_string() {
        let msg = lex_err("\"hello");
        assert!(msg.contains("unterminated string literal"));
    }

    // error: unknown escape
    #[test]
    fn test_unknown_escape() {
        let msg = lex_err(r#""\q""#);
        assert!(msg.contains("unknown escape"));
    }

    // span: line and column
    #[test]
    fn test_span_line_col() {
        let tokens = Lexer::new("foo\nbar", "f.fav").tokenize().unwrap();
        assert_eq!(tokens[0].span.line, 1);
        assert_eq!(tokens[0].span.col, 1);
        assert_eq!(tokens[1].span.line, 2);
        assert_eq!(tokens[1].span.col, 1);
    }

    // a realistic snippet
    #[test]
    fn test_trf_snippet() {
        let src = "trf ParseCsv: String -> List<Row> = |text| { text }";
        let kinds = lex(src);
        assert_eq!(
            kinds,
            vec![
                TokenKind::Trf,
                TokenKind::Ident("ParseCsv".into()),
                TokenKind::Colon,
                TokenKind::Ident("String".into()),
                TokenKind::Arrow,
                TokenKind::Ident("List".into()),
                TokenKind::LAngle,
                TokenKind::Ident("Row".into()),
                TokenKind::RAngle,
                TokenKind::Eq,
                TokenKind::Pipe,
                TokenKind::Ident("text".into()),
                TokenKind::Pipe,
                TokenKind::LBrace,
                TokenKind::Ident("text".into()),
                TokenKind::RBrace,
                TokenKind::Eof,
            ]
        );
    }
}
