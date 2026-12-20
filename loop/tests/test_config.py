import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
from support import GitHelper

import dele.config
from dele.config import (
    ENV_STATE_DIR,
    Config,
    ConfigError,
    HomeGetter,
    Source,
    default_state_dir,
    find_repo_root,
    load_config,
    resolve_config,
)
from dele.paths import find_git_dirs

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows のパスの書き方に固有")


@dataclass(frozen=True)
class Layout:
    """テスト用のディレクトリ構成。プロセスのカレントとは別の場所に作る。"""

    root: Path
    cwd: Path
    home: Path
    repo: Path
    local: Path

    def home_getter(self) -> HomeGetter:
        home = self.home
        return lambda: home


@pytest.fixture
def layout(tmp_path: Path) -> Layout:
    root = tmp_path.resolve()
    cwd = root / "cwd"
    home = root / "home"
    repo = root / "repo"
    local = root / "local"
    for directory in (cwd, home, local):
        directory.mkdir()
    (repo / ".git").mkdir(parents=True)
    return Layout(root=root, cwd=cwd, home=home, repo=repo, local=local)


def resolve(
    layout: Layout,
    *,
    cli: str | None = None,
    config: str | None = None,
    env: dict[str, str] | None = None,
    platform: str = "win32",
    with_repo: bool = True,
) -> Config:
    return resolve_config(
        cli_state_dir=cli,
        config_path=config,
        env={"LOCALAPPDATA": str(layout.local)} if env is None else env,
        cwd=layout.cwd,
        platform=platform,
        home=layout.home_getter(),
        repo_root=layout.repo if with_repo else None,
    )


def write_config(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def no_home() -> Path:
    raise RuntimeError("Could not determine home directory.")


def test_injected_cwd_differs_from_process_cwd(layout: Layout) -> None:
    # 注入したカレントとプロセスのカレントが同じだと、相対パスの基準の誤りを見逃す
    assert layout.cwd != Path.cwd().resolve()


# --- 優先順位 ---


def test_default_is_used_when_nothing_is_specified(layout: Layout) -> None:
    config = resolve(layout)

    assert config.state_dir == layout.local / "dele"
    assert config.state_dir_source is Source.DEFAULT
    assert config.config_file is None
    assert config.repo_root == layout.repo


def test_config_file_beats_default(layout: Layout) -> None:
    config_file = write_config(layout.root / "conf" / "dele.toml", '[paths]\nstate_dir = "from-file"\n')

    config = resolve(layout, config=str(config_file))

    assert config.state_dir == layout.root / "conf" / "from-file"
    assert config.state_dir_source is Source.FILE
    assert config.config_file == config_file


def test_env_beats_config_file(layout: Layout) -> None:
    config_file = write_config(layout.root / "dele.toml", '[paths]\nstate_dir = "from-file"\n')
    env = {"LOCALAPPDATA": str(layout.local), ENV_STATE_DIR: str(layout.root / "from-env")}

    config = resolve(layout, config=str(config_file), env=env)

    assert config.state_dir == layout.root / "from-env"
    assert config.state_dir_source is Source.ENV


def test_cli_beats_env_and_config_file(layout: Layout) -> None:
    config_file = write_config(layout.root / "dele.toml", '[paths]\nstate_dir = "from-file"\n')
    env = {"LOCALAPPDATA": str(layout.local), ENV_STATE_DIR: str(layout.root / "from-env")}

    config = resolve(layout, cli=str(layout.root / "from-cli"), config=str(config_file), env=env)

    assert config.state_dir == layout.root / "from-cli"
    assert config.state_dir_source is Source.CLI


def test_empty_env_var_is_treated_as_unset(layout: Layout) -> None:
    config = resolve(layout, env={"LOCALAPPDATA": str(layout.local), ENV_STATE_DIR: ""})

    assert config.state_dir_source is Source.DEFAULT


def test_config_file_is_validated_even_when_overridden(layout: Layout) -> None:
    config_file = write_config(layout.root / "dele.toml", "[paths]\nstat_dir = 'typo'\n")

    with pytest.raises(ConfigError, match="paths.stat_dir"):
        resolve(layout, cli=str(layout.root / "from-cli"), config=str(config_file))


def test_overridden_config_file_value_is_checked_for_overlap(layout: Layout) -> None:
    config_file = write_config(layout.repo / "dele.toml", '[paths]\nstate_dir = "state"\n')

    with pytest.raises(ConfigError, match="重なっています"):
        resolve(layout, cli=str(layout.root / "from-cli"), config=str(config_file))


def test_overridden_env_value_is_checked_for_overlap(layout: Layout) -> None:
    env = {"LOCALAPPDATA": str(layout.local), ENV_STATE_DIR: str(layout.repo)}

    with pytest.raises(ConfigError, match="重なっています"):
        resolve(layout, cli=str(layout.root / "from-cli"), env=env)


# --- 既定値 ---


def test_windows_default_requires_localappdata(layout: Layout) -> None:
    with pytest.raises(ConfigError, match="LOCALAPPDATA が設定されていません"):
        resolve(layout, env={})


def test_windows_default_rejects_empty_localappdata(layout: Layout) -> None:
    with pytest.raises(ConfigError, match="LOCALAPPDATA が設定されていません"):
        resolve(layout, env={"LOCALAPPDATA": ""})


def test_windows_default_rejects_relative_localappdata(layout: Layout) -> None:
    with pytest.raises(ConfigError, match="絶対パスではありません"):
        resolve(layout, env={"LOCALAPPDATA": "relative"})


def test_missing_localappdata_is_fine_when_state_dir_is_given(layout: Layout) -> None:
    config = resolve(layout, cli=str(layout.root / "state"), env={})

    assert config.state_dir == layout.root / "state"


def test_posix_default_uses_absolute_xdg_state_home(layout: Layout) -> None:
    # Windows では "/xdg" は絶対パスではないので、tmp_path から作った絶対パスを使う
    xdg = layout.root / "xdg"

    assert default_state_dir({"XDG_STATE_HOME": str(xdg)}, "linux", layout.home_getter()) == xdg / "dele"


@pytest.mark.parametrize("xdg", [None, "", "relative"])
def test_posix_default_falls_back_to_local_state(layout: Layout, xdg: str | None) -> None:
    env = {} if xdg is None else {"XDG_STATE_HOME": xdg}

    expected = layout.home / ".local" / "state" / "dele"
    assert default_state_dir(env, "linux", layout.home_getter()) == expected
    assert resolve(layout, env=env, platform="linux").state_dir == expected


# --- ホームディレクトリ ---


def test_home_is_not_needed_for_absolute_paths(layout: Layout) -> None:
    config = resolve_config(
        cli_state_dir=str(layout.root / "state"),
        config_path=None,
        env={},
        cwd=layout.cwd,
        platform="linux",
        home=no_home,
        repo_root=layout.repo,
    )

    assert config.state_dir == layout.root / "state"


@pytest.mark.parametrize(("cli", "platform"), [("~/state", "win32"), (None, "linux")])
def test_missing_home_is_a_config_error_when_needed(layout: Layout, cli: str | None, platform: str) -> None:
    with pytest.raises(ConfigError, match="ホームディレクトリを決められません"):
        resolve_config(
            cli_state_dir=cli,
            config_path=None,
            env={},
            cwd=layout.cwd,
            platform=platform,
            home=no_home,
            repo_root=layout.repo,
        )


# --- 相対パスと ~ ---


def test_relative_cli_path_uses_injected_cwd(layout: Layout) -> None:
    assert resolve(layout, cli="state").state_dir == layout.cwd / "state"


def test_relative_env_path_uses_injected_cwd(layout: Layout) -> None:
    env = {"LOCALAPPDATA": str(layout.local), ENV_STATE_DIR: "state-env"}

    assert resolve(layout, env=env).state_dir == layout.cwd / "state-env"


def test_relative_path_in_config_file_uses_its_directory(layout: Layout) -> None:
    write_config(layout.cwd / "conf" / "dele.toml", '[paths]\nstate_dir = "../state"\n')

    config = resolve(layout, config="conf/dele.toml")

    assert config.config_file == layout.cwd / "conf" / "dele.toml"
    assert config.state_dir == layout.cwd / "state"


@pytest.mark.parametrize(
    ("raw", "parts"),
    [("~", ()), ("~/state", ("state",)), ("~\\state", ("state",))],
)
def test_tilde_expands_to_injected_home(layout: Layout, raw: str, parts: tuple[str, ...]) -> None:
    assert resolve(layout, cli=raw).state_dir == layout.home.joinpath(*parts)


def test_tilde_in_config_file_and_config_path(layout: Layout) -> None:
    write_config(layout.home / "dele.toml", '[paths]\nstate_dir = "~/from-file"\n')

    config = resolve(layout, config="~/dele.toml")

    assert config.config_file == layout.home / "dele.toml"
    assert config.state_dir == layout.home / "from-file"


def test_tilde_user_form_is_rejected(layout: Layout) -> None:
    with pytest.raises(ConfigError, match="~user"):
        resolve(layout, cli="~someone/state")


# --- パスの文字列の誤り ---


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("", "--state-dir が空です"),
        ("a\nb", "制御文字"),
        ("a\x00b", "制御文字"),
        ("x\ud800y", "UTF-8 で表せない"),
        ("%LOCALAPPDATA%\\dele", "環境変数"),
        ("$HOME/dele", "環境変数"),
        ("${HOME}/dele", "環境変数"),
        (" ", "末尾が空白"),
        ("state.", "末尾が空白か「.」"),
        (str(Path("a ") / "state"), "末尾が空白"),
        (str(Path("a.") / "state"), "末尾が空白か「.」"),
    ],
)
def test_invalid_path_strings_are_rejected(layout: Layout, raw: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        resolve(layout, cli=raw)


@windows_only
@pytest.mark.parametrize("raw", ["Q:state", "C:state", "\\state"])
def test_drive_relative_and_root_relative_paths_are_rejected(layout: Layout, raw: str) -> None:
    with pytest.raises(ConfigError, match="ドライブ相対・ルート相対"):
        resolve(layout, cli=raw)


# --- 設定ファイルの誤り ---


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[pathz]\nstate_dir = "x"\n', "知らないキーがあります: 'pathz'"),
        ('[paths]\nstat_dir = "x"\n', "知らないキーがあります: 'paths.stat_dir'"),
        ('paths = "x"\n', "表でなければなりません"),
        ("[paths]\nstate_dir = 1\n", "文字列でなければなりません"),
        ('[paths]\nstate_dir = ""\n', "が空です"),
        ("[paths\n", "TOML として読めません"),
        ("x = " + "[" * 5000 + "]" * 5000 + "\n", "入れ子が深すぎます"),
    ],
)
def test_invalid_config_file_is_rejected(layout: Layout, text: str, message: str) -> None:
    config_file = write_config(layout.root / "dele.toml", text)

    with pytest.raises(ConfigError, match=message):
        resolve(layout, config=str(config_file))


def test_unknown_key_with_control_characters_is_escaped(layout: Layout) -> None:
    config_file = write_config(layout.root / "dele.toml", '"\\u001b[2J" = 1\n')

    with pytest.raises(ConfigError) as error:
        resolve(layout, config=str(config_file))

    assert "\x1b" not in str(error.value)
    assert "\\x1b[2J" in str(error.value)


def test_too_large_config_file_is_rejected(layout: Layout) -> None:
    config_file = write_config(layout.root / "dele.toml", "# " + "x" * (1024 * 1024) + "\n")

    with pytest.raises(ConfigError, match="大きすぎます"):
        resolve(layout, config=str(config_file))


def test_missing_config_file_is_rejected(layout: Layout) -> None:
    with pytest.raises(ConfigError, match="設定ファイルを読めません"):
        resolve(layout, config=str(layout.root / "missing.toml"))


def test_directory_as_config_file_is_rejected(layout: Layout) -> None:
    with pytest.raises(ConfigError, match="設定ファイルを読めません"):
        resolve(layout, config=str(layout.root))


def test_cp932_config_file_is_rejected(layout: Layout) -> None:
    config_file = layout.root / "dele.toml"
    config_file.write_bytes('[paths]\nstate_dir = "D:/データ"\n'.encode("cp932"))

    with pytest.raises(ConfigError, match="UTF-8 ではありません"):
        resolve(layout, config=str(config_file))


def test_bom_config_file_is_rejected(layout: Layout) -> None:
    config_file = layout.root / "dele.toml"
    config_file.write_bytes(b"\xef\xbb\xbf" + b'[paths]\nstate_dir = "x"\n')

    with pytest.raises(ConfigError, match="BOM 付き"):
        resolve(layout, config=str(config_file))


@pytest.mark.parametrize("text", ["", "[paths]\n"])
def test_config_file_without_state_dir_falls_through(layout: Layout, text: str) -> None:
    config_file = write_config(layout.root / "dele.toml", text)

    config = resolve(layout, config=str(config_file))

    assert config.state_dir_source is Source.DEFAULT
    assert config.config_file == config_file


# --- リポジトリとの重なり ---


@pytest.mark.parametrize("name", ["inside", "root", "ancestor"])
def test_overlap_with_repo_is_rejected(layout: Layout, name: str) -> None:
    state = {
        "inside": layout.repo / "state",
        "root": layout.repo,
        "ancestor": layout.root,
    }[name]

    with pytest.raises(ConfigError, match="重なっています"):
        resolve(layout, cli=str(state))


def test_overlap_message_names_both_normalized_paths(layout: Layout) -> None:
    raw = str(layout.repo / "x" / ".." / "state")

    with pytest.raises(ConfigError) as error:
        resolve(layout, cli=raw)

    message = str(error.value)
    assert str(layout.repo / "state") in message
    assert str(layout.repo) in message
    assert ".." not in message


@windows_only
def test_overlap_ignores_case_on_windows(layout: Layout) -> None:
    # resolve() は実在する部分の大文字と小文字を直すので、実在しない部分で比べる
    repo = layout.root / "Ghost-Repo"
    state = layout.root / "ghost-repo" / "state"

    with pytest.raises(ConfigError, match="重なっています"):
        resolve_config(
            cli_state_dir=str(state),
            config_path=None,
            env={},
            cwd=layout.cwd,
            platform="win32",
            home=layout.home_getter(),
            repo_root=repo,
        )


@windows_only
@pytest.mark.parametrize("kind", ["extended-inside", "extended-ancestor", "trailing-space"])
def test_windows_path_forms_cannot_bypass_overlap(layout: Layout, kind: str) -> None:
    raw = {
        "extended-inside": "\\\\?\\" + str(layout.repo / "state"),
        "extended-ancestor": "\\\\?\\" + str(layout.root),
        "trailing-space": str(layout.root) + "\\repo \\state",
    }[kind]

    with pytest.raises(ConfigError, match="重なっています|末尾が空白"):
        resolve(layout, cli=raw)


@windows_only
@pytest.mark.parametrize("kind", ["unc", "extended-unc", "volume"])
def test_unc_and_device_forms_are_rejected(layout: Layout, kind: str) -> None:
    drive_less = str(layout.repo)[2:]  # C: を除いた部分
    raw = {
        "unc": "\\\\localhost\\C$" + drive_less,
        "extended-unc": "\\\\?\\UNC\\localhost\\C$" + drive_less,
        "volume": "\\\\?\\Volume{00000000-0000-0000-0000-000000000000}\\state",
    }[kind]

    with pytest.raises(ConfigError, match="ドライブ文字で始まるパス"):
        resolve(layout, cli=raw)


@windows_only
def test_overlap_through_junction_is_rejected(layout: Layout) -> None:
    link = layout.root / "link"
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(layout.repo)],
        check=True,
        capture_output=True,
        stdin=subprocess.DEVNULL,
    )

    with pytest.raises(ConfigError, match="重なっています"):
        resolve(layout, cli=str(link / "state"))


def test_sibling_with_same_prefix_is_not_overlap(layout: Layout) -> None:
    sibling = layout.root / "repo-state"

    assert resolve(layout, cli=str(sibling)).state_dir == sibling


def test_overlap_is_not_checked_without_repo(layout: Layout) -> None:
    config = resolve(layout, cli=str(layout.repo / "state"), with_repo=False)

    assert config.state_dir == layout.repo / "state"
    assert config.repo_root is None


# --- リポジトリのルートの探し方 ---


def test_find_repo_root_with_git_directory(layout: Layout) -> None:
    nested = layout.repo / "a" / "b"
    nested.mkdir(parents=True)

    assert find_repo_root(nested) == layout.repo


def test_find_repo_root_with_git_file(layout: Layout) -> None:
    # git worktree では .git がファイルになる
    worktree = layout.root / "worktree"
    (worktree / "sub").mkdir(parents=True)
    (worktree / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")

    assert find_repo_root(worktree / "sub") == worktree


# --- 実際の環境から値を集める部分 ---


def test_load_config_uses_real_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_STATE_DIR, str(tmp_path / "state"))

    config = load_config(state_dir=None, config_path=None)

    assert config.state_dir == (tmp_path / "state").resolve()
    assert config.state_dir_source is Source.ENV
    assert config.repo_root is not None
    assert (config.repo_root / "loop" / "pyproject.toml").is_file()


def test_load_config_resolves_relative_paths_from_process_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(ENV_STATE_DIR, "state")

    config = load_config(state_dir=None, config_path=None)

    assert config.state_dir == (tmp_path / "state").resolve()


def test_load_config_expands_tilde_with_real_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv(ENV_STATE_DIR, raising=False)

    config = load_config(state_dir="~/state", config_path=None)

    assert config.state_dir == (home / "state").resolve()


def test_load_config_does_not_need_home_for_absolute_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("USERPROFILE", "HOME", "HOMEDRIVE", "HOMEPATH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv(ENV_STATE_DIR, raising=False)

    config = load_config(state_dir=str(tmp_path / "state"), config_path=None)

    assert config.state_dir == (tmp_path / "state").resolve()


# --- git ディレクトリとの重なり（v0.2.0） ---


@pytest.mark.parametrize("where", ["git_dir", "common_dir"])
def test_state_dir_must_not_overlap_git_dirs_of_a_worktree(layout: Layout, git_helper: GitHelper, where: str) -> None:
    # worktree では本当の git ディレクトリがルートの外にある
    repo = git_helper.init_repo(layout.root / "main", {"a.txt": "a\n"})
    worktree = git_helper.add_worktree(repo, layout.root / "wt")
    git_dir, common_dir = find_git_dirs(worktree)
    state = {"git_dir": git_dir, "common_dir": common_dir}[where] / "state"

    with pytest.raises(ConfigError, match="重なっています"):
        resolve_config(
            cli_state_dir=str(state),
            config_path=None,
            env={},
            cwd=layout.cwd,
            platform="win32",
            home=layout.home_getter(),
            repo_root=worktree,
        )


def test_config_records_git_dirs(layout: Layout) -> None:
    config = resolve(layout, cli=str(layout.root / "state"))

    assert config.git_dirs == ((layout.repo / ".git").resolve(),)


def test_load_config_without_a_checkout_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def not_found(_start: Path) -> Path | None:
        return None

    monkeypatch.setattr(dele.config, "find_repo_root", not_found)

    with pytest.raises(ConfigError, match="チェックアウトが見つかりません"):
        load_config(state_dir=str(tmp_path / "state"), config_path=None)


def test_effective_state_dir_keeps_original_path(layout: Layout) -> None:
    file = write_config(layout.cwd / "sub" / "dele.toml", '[paths]\nstate_dir="../state"\n')
    cases = [
        (resolve(layout), layout.local / "dele"),
        (resolve(layout, cli="~/sub/../state"), layout.home / "sub" / ".." / "state"),
        (resolve(layout, env={ENV_STATE_DIR: "a/../b"}), layout.cwd / "a" / ".." / "b"),
        (resolve(layout, config=str(file)), file.parent / ".." / "state"),
    ]
    for config, given in cases:
        assert config.state_dir_given == given
        assert config.state_dir == given.resolve()
