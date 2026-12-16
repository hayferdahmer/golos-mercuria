# Workflow четырёх модулей Mercury T

## Запуск

- `../../.github/workflows/mercury-t.yml` — Mercury T: анализ черновиков.
- `../../.github/workflows/mercury-t-psycho.yml` — Mercury T | Psycho: анализ сцен и межсценовых сигналов.
- `../../.github/workflows/mercury-scene-blueprint.yml` — проверка карточек Scene Blueprint и полный набор тестов.
- `../../.github/workflows/mercury-human-voice.yml` — Human Voice: анализ draft и clean; отдельный целевой тест `test_human_voice.py`.

Каждый workflow запускается по собственным `paths`-фильтрам при push/pull_request и вручную через `workflow_dispatch`. Mercury T, Psycho и Scene Blueprint выполняют полный набор unit-тестов; Human Voice — compileall и целевой набор теста Human Voice.

## Последовательность

1. Checkout репозитория.
2. Python 3.12.
3. compileall и полный набор unit-тестов.
4. Mercury T и Psycho автоматически находят Markdown-файлы во всех `manuscript/chapters/*/draft/`, рекурсивно; для главы IV выбирается только последняя полная сборка. Human Voice дополнительно анализирует clean-файлы глав I–IV.
5. Scene Blueprint валидирует `config/scene_cards.json` и наличие файлов, указанных в карточках.
6. Human Voice анализирует Markdown в `draft/` и `clean/`, отдельно учитывая диалоговые и повествовательные тире.
7. Каждый workflow создаёт собственные JSON- и Markdown-отчёты, публикует Markdown в GitHub Actions Summary и загружает артефакты на 14 дней.

Поиск реализован Python-функцией discover_drafts, а не shell-глобами. README и index.md исключаются. Clean не сканируется.

## Статусы

- COMPLETED — входные файлы обработаны.
- NEUTRAL — черновики не найдены.
- Ошибка кода или теста приводит к failed job и видна отдельно от статуса литературного анализа.

## Авторский контроль

Все четыре workflow имеют только `contents: read`. Они не создают коммиты, не редактируют рукопись, не оставляют PR-комментарии и не блокируют merge по литературным предупреждениям.
