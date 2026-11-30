# git-guard — state

## DoD
- [x] 0. Аудит: репо в ~/apps, gitleaks по истории, термины по истории; отчёт без значений; ничего не исправлено
- [x] 1. ~/.config/git/ignore: .env*, *.local.*, профили Chrome/Lighthouse, AppData/, *.pem, *.key (diff показан)
- [x] 2. Python git_guard/ + bash-хуки ≤5 строк (pre-commit, pre-push), лимиты, пути, denylist, gitleaks, термины, хук репо; core.hooksPath
- [x] 3. pytest во временных репо: каждый блок ✗ + чистый коммит ✓
- [x] 4. ~/.claude/CLAUDE.md, раздел «Git»
- [x] 5. Шаблон GitHub Action (gitleaks) — файл, без установки

Правило: стоп после каждого шага.

## Решения
- Термины: ~/.config/git-guard/terms.txt (приватный, не в git). Источники: ключи верхнего уровня pipeline.yaml + колонка company из job-radar/index.csv. Значения полей не берутся.
- Поиск терминов: граница слова, без регистра; термины <3 символов пропускаются (считаются).
- Логика — Python 3 stdlib, хуки — тонкие bash-обёртки.
- Аудит обходит только ~/apps/*/ с каталогом .git; worktree (.git-файл) пропущены — история общая.
- AgentDeck — чужой форк, вне контура: ~/.config/git-guard/exclude-repos.txt (пути репо; аудит и хуки пропускают с пометкой excluded). Находки не рассматриваются, .gitleaksignore там не создаётся.
- Подтверждено владельцем: jev PAT недействителен (401); job-radar tests/fixtures/{profile,facts}.yaml — синтетика (term-находки в tests/fixtures ложные).
- Denylist: общий минимум в config/default.yaml (pipeline.yaml, log.jsonl, .env* кроме example/sample/template); profile.yaml, facts.yaml, reports/ — только через .git-guard.yaml репо.
- .gitleaksignore по fingerprint — в jev (PAT); правки в чужих репо — отдельные ветки, без push, diff показать.

## Follow-ups (2026-11-30, из установки на atlas; не начаты)
Источник: лог portfolio `docs/log/2026-11-30-site-v2.1.md` (строки B0), процедура agent-wiki `procedures/git-guard-install.md` (PR #81).
- [ ] 1. Изоляция тестов: `tests/test_exclude.py:12` `make_repo` коммитит синтетический токен без отключения хуков → при глобальном `core.hooksPath` pre-commit его блокирует (pytest 26/27). Проверка: pytest зелёный при включённых хуках.
- [ ] 2. doctor: ненулевой exit code при проблемах (сейчас всегда 0); пустой `terms.txt` — ошибка, а не «терминов 0». Проверка: тест на оба случая.
- [ ] 3. Термины в бинарях: поиск по байтам PNG/PDF даёт случайные совпадения (термины от 3 символов; пример — сжатый IDAT). Решить: пропуск бинарей, мин. длина или только текстовые чанки. Проверка: тест с PNG, где термин только в сжатых данных.
- [ ] 4. exclude-repos.txt: паритет между узлами (на atlas 0 путей; `install.sh` дописывает AgentDeck без строки в permissions/security). Решение владельца; затем проверка в doctor (счётчик, без значений).
- [ ] 5. Версия gitleaks: `check.py` вызывает `gitleaks dir` (нужен ≥ 8.19); 8.18.4 даёт `gitleaks-error` во всех репо. Проверка версии в doctor/install.
