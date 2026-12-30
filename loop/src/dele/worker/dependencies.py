"""v110.1.0 専用の文脈と適用範囲。基準から依存を解決し、対照パッチには依存しない。"""

from collections import Counter
from dataclasses import dataclass
from typing import cast

from dele.errors import ConfigError
from dele.precheck.cargo import ManifestError, canonical_toml, load_cargo_toml
from dele.state.model import FailReason
from dele.worker.model import Message, WorkerRequest

MANIFEST = "fav/Cargo.toml"
LOCK = "fav/Cargo.lock"
MODEL = "qwen3-coder:30b"
REMOVE = frozenset({"tonic", "prost", "petgraph"})
_NATIVE = 'cfg(not(target_arch = "wasm32"))'
type Key = tuple[str, str]


def _table(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ManifestError("表が必要です")
    return cast(dict[str, object], value)


def _array(value: object) -> list[object]:
    if not isinstance(value, list):
        raise ManifestError("配列が必要です")
    return cast(list[object], value)


def _word(value: object) -> str:
    if not isinstance(value, str) or value.split() != [value]:
        raise ManifestError("名前または版が不正です")
    return value


@dataclass(frozen=True, slots=True)
class Package:
    metadata: str
    dependencies: frozenset[Key]


def _packages(data: bytes) -> dict[Key, Package]:
    doc = load_cargo_toml(data)
    if set(doc) != {"version", "package"} or type(doc["version"]) is not int or doc["version"] != 4:
        raise ManifestError("Cargo.lock の形式が基準と違います")
    entries: dict[Key, dict[str, object]] = {}
    names: dict[str, list[Key]] = {}
    for item in _array(doc["package"]):
        row = _table(item)
        name = _word(row.get("name"))
        key = name, _word(row.get("version"))
        if key in entries:
            raise ManifestError("同名同版のパッケージが重複しています")
        entries[key] = row
        names.setdefault(name, []).append(key)
    graph: dict[Key, Package] = {}
    for key, row in entries.items():
        edges: set[Key] = set()
        for ref in _array(row.pop("dependencies", [])):
            if not isinstance(ref, str):
                raise ManifestError("依存先の名前がありません")
            match ref.split():
                case [name] if len(names.get(name, ())) == 1:
                    target = names[name][0]
                case [name, version] if (name, version) in entries:
                    target = (name, version)
                case _:
                    raise ManifestError("依存先を一つに解決できません")
            if target in edges:
                raise ManifestError("依存先が重複しています")
            edges.add(target)
        graph[key] = Package(canonical_toml(row), frozenset(edges))
    return graph


def _retained(graph: dict[Key, Package], root: Key) -> dict[Key, Package]:
    direct = graph[root].dependencies
    if Counter(name for name, _ in direct if name in REMOVE) != Counter(REMOVE):
        raise ManifestError("削除対象の直接依存が基準と一致しません")
    kept = frozenset(key for key in direct if key[0] not in REMOVE)
    result = {root: Package(graph[root].metadata, kept)}
    pending = list(kept)
    while pending:
        key = pending.pop()
        if key not in result:
            result[key] = graph[key]
            pending.extend(graph[key].dependencies)
    return result


def _excerpt(data: bytes, graph: dict[Key, Package], retained: dict[Key, Package], root: Key) -> str:
    before = Counter(name for name, _ in graph)
    after = Counter(name for name, _ in retained)
    # 複数版が 1 版になると、その名前を指す側でも lock の版表記が外れる。
    simplified = {n for n, count in before.items() if count > 1 and after[n] == 1}
    selected = {root} | (graph.keys() - retained.keys())
    selected.update(k for k, row in retained.items() if any(dep[0] in simplified for dep in row.dependencies))
    lines = data.decode("utf-8").splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.strip() == "[[package]]"]
    if len(starts) != len(graph):
        raise ManifestError("パッケージの範囲を特定できません")
    ranges: list[tuple[int, int]] = []
    for key, start, end in zip(graph, starts, starts[1:] + [len(lines)], strict=True):
        if key not in selected:
            continue
        left, right = max(0, start - 3), min(len(lines), end + 3)
        if ranges and ranges[-1][1] >= left:
            left = ranges.pop()[0]
        ranges.append((left, right))
    return "".join(f"--- {LOCK} L{left+1}-L{right} ---\n" + "".join(lines[left:right]) for left, right in ranges)


@dataclass(frozen=True, slots=True)
class DependencyTask:
    """基準を一度だけ読み、指示と、適用前に照合する変更後の意味を保持する。"""

    manifest: str
    excerpt: str
    expected_manifest: str
    expected_packages: dict[Key, Package]

    @classmethod
    def from_base(cls, manifest: bytes, lock: bytes, count: int) -> "DependencyTask":
        try:
            doc = load_cargo_toml(manifest)
            root = "fav", _word(_table(doc.get("package")).get("version"))
            native = _table(_table(doc.get("target")).get(_NATIVE))
            dependencies = _table(native.get("dependencies"))
            graph = _packages(lock)
            if len(graph) != count or root not in graph or not REMOVE <= dependencies.keys():
                raise ManifestError("基準のパッケージが一致しません")
            for key in REMOVE:
                del dependencies[key]
            remaining = _retained(graph, root)
            return cls(manifest.decode("utf-8"), _excerpt(lock, graph, remaining, root), canonical_toml(doc), remaining)
        except ManifestError as error:
            raise ConfigError("v110.1.0 の基準の依存関係を読めません") from error

    def check(self, manifest: bytes, lock: bytes) -> None:
        if canonical_toml(load_cargo_toml(manifest)) != self.expected_manifest:
            raise ManifestError("Cargo.toml の変更が指定の直接依存 3 件の削除と一致しません")
        if _packages(lock) != self.expected_packages:
            raise ManifestError("Cargo.lock の依存関係・版・取得元またはチェックサムが一致しません")

    def request(self, roadmap: str, task: str, previous: FailReason | None) -> WorkerRequest:
        description = (
            "指定された直接依存 3 件を削除し、対応する Cargo.lock を整理してください。"
            "変更できるのは fav/Cargo.toml と fav/Cargo.lock のみ。依存の版・取得元・機能を変更しないでください。"
            "返答は git apply で適用できる unified diff 全文のみ。パスには a/ と b/ を付け、"
            "前後の文脈と正確な行数を含めてください。説明・コードフェンス・抜粋の見出しを含めないでください。"
            "lock は元の行番号（両端を含む）を付けた抜粋です。省略部分は変更しないでください。"
        )
        content = f"--- {roadmap} ---\n{task}\n\n--- {MANIFEST} ---\n{self.manifest}\n{self.excerpt}"
        if previous is not None:
            content += f"\n前回の不合格の分類は {previous.value}。もう一度、基準から作り直してください。\n"
        return WorkerRequest(
            role="実装", model_id=MODEL, files=(roadmap, MANIFEST, LOCK), num_ctx=32768, max_tokens=8192,
            temperature=0.0, seed=1, messages=(Message("system", description), Message("user", content)),
        )
