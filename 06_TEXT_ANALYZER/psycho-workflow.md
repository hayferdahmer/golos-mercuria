# Mercury T | Psycho — workflow

1. GitHub Actions запускает модуль при push/pull_request с изменениями черновиков или анализатора, а также вручную.
2. Устанавливается Python 3.12.
3. Выполняются compileall и полный набор unit-тестов.
4. Python-функция discover_drafts находит Markdown во всех 02_CHAPTER_*/draft/ рекурсивно; README и index.md исключаются.
5. mercury_t.psycho_analyzer строит анализ разделов и межфайловых связей.
6. Создаются JSON и Markdown в 06_TEXT_ANALYZER/reports/.
7. Markdown добавляется в Actions Summary, оба файла загружаются как artifact на 14 дней.

## Статусы

- COMPLETED — входные файлы обработаны.
- NEUTRAL — черновики не найдены.

Статус не означает, что текст «прошёл психологическую проверку». Ошибка теста или выполнения отображается как failed job.

## Безопасность

Workflow имеет только contents: read. Он не меняет рукопись, не создаёт коммиты, не оставляет PR-комментарии и не запускает автоматические исправления.
