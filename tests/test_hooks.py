import os, subprocess
from tests.conftest import SYN_TERM, fake_token

BLOCK = lambda r: r.returncode != 0 and "git-guard ✗" in r.stderr


def test_denylist_name_blocks_and_clean_passes(mk):
    r = mk(); r.write("pipeline.yaml")
    res = r.commit("pipeline.yaml"); assert BLOCK(res) and "denylist" in res.stderr
    r2 = mk(); r2.write("ok.txt")
    assert r2.commit("ok.txt").returncode == 0


def test_env_blocked_but_example_allowed(mk):
    r = mk(); r.write(".env")
    assert BLOCK(r.commit(".env"))
    r2 = mk(); r2.write(".env.example")
    assert r2.commit(".env.example").returncode == 0


def test_repo_config_denies_profile_yaml(mk):
    r = mk(); r.write("profile.yaml")
    assert r.commit("profile.yaml").returncode == 0           # в общем минимуме нет
    r2 = mk(); r2.write(".git-guard.yaml", "deny_names:\n  - profile.yaml\ndeny_dirs:\n  - reports\n"); r2.write("profile.yaml"); r2.write("reports/a.txt")
    assert BLOCK(r2.commit("profile.yaml"))
    assert BLOCK(r2.commit("reports/a.txt"))


def test_too_many_files_blocks_and_override(mk):
    r = mk()
    fs = [f"f{i}.txt" for i in range(31)]
    for f in fs: r.write(f)
    assert BLOCK(r.commit(*fs))
    assert r.commit(env_extra={"GUARD_ALLOW_BIG": "1"}).returncode == 0
    r2 = mk(); fs = [f"f{i}.txt" for i in range(30)]
    for f in fs: r2.write(f)
    assert r2.commit(*fs).returncode == 0


ART = "files_limit_exempt:\n  - apps/mobile/assets/v2/**\n"


def test_art_paths_exempt_from_files_limit(mk):
    r = mk(); r.write(".git-guard.yaml", ART)
    fs = [f"apps/mobile/assets/v2/l{i // 50}/p{i}.png" for i in range(284)]
    for f in fs: r.write(f)
    assert r.commit(".git-guard.yaml", *fs).returncode == 0          # 284 арта + конфиг — проходит


def test_files_outside_art_paths_still_limited(mk):
    r = mk(); r.write(".git-guard.yaml", ART); assert r.commit(".git-guard.yaml").returncode == 0
    fs = [f"src/f{i}.py" for i in range(31)]
    for f in fs: r.write(f)
    res = r.commit(*fs); assert BLOCK(res) and "files>30" in res.stderr
    r2 = mk(); r2.write(".git-guard.yaml", ART); assert r2.commit(".git-guard.yaml").returncode == 0
    fs = [f"apps/mobile/assets/v2/p{i}.png" for i in range(100)] + [f"src/f{i}.py" for i in range(31)]
    for f in fs: r2.write(f)
    res = r2.commit(*fs); assert BLOCK(res) and "files>30" in res.stderr  # смешанный — отказ
    r3 = mk(); fs = [f"apps/mobile/assets/v2/p{i}.png" for i in range(31)]  # без конфига исключения нет
    for f in fs: r3.write(f)
    assert BLOCK(r3.commit(*fs))


def test_art_paths_keep_size_limit(mk):
    r = mk(); r.write(".git-guard.yaml", ART); r.write("apps/mobile/assets/v2/big.png", size=1_100_000)
    res = r.commit(".git-guard.yaml", "apps/mobile/assets/v2/big.png"); assert BLOCK(res) and "size>1MB" in res.stderr


def test_big_file_blocks_and_override(mk):
    r = mk(); r.write("big.txt", size=1_100_000)
    assert BLOCK(r.commit("big.txt"))
    assert r.commit(env_extra={"GUARD_ALLOW_BIG": "1"}).returncode == 0


def test_suspicious_paths_block(mk):
    for rel in ("Users/x/a.txt", "AppData/Local/a.txt", "Chrome-profile/a.txt"):
        r = mk(); r.write(rel)
        assert BLOCK(r.commit(rel)), rel
    r = mk(); r.write("src/profile_view.py")                  # файл, не каталог — чисто
    assert r.commit("src/profile_view.py").returncode == 0


def test_secret_blocks_and_clean_passes(mk):
    r = mk(); r.write("a.txt", f"token = {fake_token()}\n")
    res = r.commit("a.txt"); assert BLOCK(res) and "secret:" in res.stderr and fake_token() not in res.stderr
    r2 = mk(); r2.write("a.txt", "hello\n")
    assert r2.commit("a.txt").returncode == 0


def test_term_blocks_whole_word_case_insensitive_never_printed(mk):
    r = mk(); r.write("n.txt", f"met {SYN_TERM.upper()} today\n")
    res = r.commit("n.txt"); assert BLOCK(res) and SYN_TERM not in res.stderr.lower()
    r2 = mk(); r2.write("n.txt", f"{SYN_TERM}es are fine\n")   # не целое слово
    assert r2.commit("n.txt").returncode == 0


def test_term_in_tests_blocks_everywhere(mk):
    r = mk(); r.write("tests/fixtures/a.txt", f"{SYN_TERM}\n")
    res = r.commit("tests/fixtures/a.txt")
    assert BLOCK(res) and "term" in res.stderr


def test_term_allow_with_reason_passes_without_reason_errors(mk):
    r = mk(); r.write(".git-guard.yaml", "allow_terms:\n  - tests/fixtures/*.txt | синтетика\n")
    r.write("tests/fixtures/a.txt", f"{SYN_TERM}\n"); r.write("src/b.txt", f"{SYN_TERM}\n")
    res = r.commit("tests/fixtures/a.txt"); assert res.returncode == 0 and "allowed: синтетика" in res.stderr
    assert BLOCK(r.commit("src/b.txt"))                          # allow только на свой путь
    r2 = mk(); r2.write(".git-guard.yaml", "allow_terms:\n  - tests/*.txt\n"); r2.write("a.txt")
    res = r2.commit("a.txt"); assert BLOCK(res) and "config-error" in res.stderr


import pytest
@pytest.mark.parametrize("yaml", [
    "deny_names: [a.yaml, b.yaml]\n",            # flow-список
    "deny_names:\n\t- a.yaml\n",                  # табуляция
    "deny_names:\n  sub:\n    - a\n",            # вложенность
    "unknown_key:\n  - a\n",                     # опечатка в ключе
    "max_files: много\n",                         # неверный тип
    "base: &x\n  - a\n",                          # якорь
])
def test_unsupported_config_blocks_commit(mk, yaml):
    r = mk(); r.write(".git-guard.yaml", yaml); r.write("a.txt")
    res = r.commit("a.txt"); assert BLOCK(res) and "config-error" in res.stderr


def test_valid_config_clean_commit_passes(mk):
    r = mk(); r.write(".git-guard.yaml", "# ok\ndeny_names:\n  - x.yaml   # коммент\nmax_files: 40\n"); r.write("a.txt")
    assert r.commit(".git-guard.yaml", "a.txt").returncode == 0


def test_other_hook_wrappers_only_chain_repo_hook(mk):
    r = mk(); r.write("a.txt"); r.write("pipeline.yaml")
    r.write(".githooks/commit-msg", "#!/bin/sh\ngrep -q WIP \"$1\" && exit 1\nexit 0\n"); os.chmod(r.p / ".githooks/commit-msg", 0o755)
    assert r.commit("a.txt", msg="WIP x").returncode != 0        # хук репо через обёртку
    assert r.commit("a.txt", msg="ok").returncode == 0
    r2 = mk(); r2.write("a.txt")                                   # без хука репо обёртка молчит
    assert r2.commit("a.txt").returncode == 0


def test_repo_hook_chained(mk):
    r = mk(); r.write(".githooks/pre-commit", "#!/bin/sh\nexit 1\n"); os.chmod(r.p / ".githooks/pre-commit", 0o755)
    r.write("a.txt")
    assert r.commit("a.txt").returncode != 0                   # свой хук репо заблокировал
    (r.p / ".githooks/pre-commit").write_text("#!/bin/sh\nexit 0\n")
    assert r.commit("a.txt").returncode == 0


def test_excluded_repo_skipped(mk):
    r = mk(); ex = mk.tmp / "ex.txt"; ex.write_text(f"{r.p}\n")
    r.write("pipeline.yaml")
    res = r.commit("pipeline.yaml", env_extra={"GUARD_EXCLUDE_FILE": str(ex)})
    assert res.returncode == 0 and "excluded" in res.stderr


def _pair(mk):
    r = mk(); bare = mk.tmp / "bare.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    r.git("remote", "add", "origin", str(bare))
    r.write("base.txt"); assert r.commit("base.txt").returncode == 0
    r.git("push", "-q", "origin", "main")
    return r


def test_prepush_blocks_bad_commit_in_range(mk):
    r = _pair(mk)
    r.write("pipeline.yaml"); r.commit("pipeline.yaml", hooks=False)     # плохой коммит мимо хука
    r.write("ok.txt"); assert r.commit("ok.txt").returncode == 0          # поверх чистый
    res = r.git("push", "origin", "main", check=False)
    assert res.returncode != 0 and "denylist" in res.stderr


def test_prepush_new_branch_secret_blocks(mk):
    r = _pair(mk); r.git("switch", "-q", "-c", "feat")
    r.write("a.txt", f"token = {fake_token()}\n"); r.commit("a.txt", hooks=False)
    res = r.git("push", "origin", "feat", check=False)
    assert res.returncode != 0 and "secret:" in res.stderr


def test_prepush_clean_range_passes(mk):
    r = _pair(mk)
    r.write("ok.txt"); assert r.commit("ok.txt").returncode == 0
    assert r.git("push", "origin", "main", check=False).returncode == 0


def test_prepush_already_on_remote_not_checked(mk):
    # ложное срабатывание 19.12 (argo land на hermes): next пересобирается от main, и диапазон старый next..новый next
    # захватывал уже слитые коммиты main (files>30) — push в next отклонялся
    r = _pair(mk); r.git("push", "-q", "origin", "main:next")
    r.write("pipeline.yaml"); r.commit("pipeline.yaml", hooks=False)     # плохой коммит, уже в main на удалённом
    r.git("push", "-q", "origin", "main", hooks=False)
    r.git("switch", "-q", "-c", "next", "main")
    r.write("ok.txt"); assert r.commit("ok.txt").returncode == 0
    assert r.git("push", "origin", "next", check=False).returncode == 0
