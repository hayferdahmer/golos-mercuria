# Workflow двух анализаторов

## Запуск

- .github/workflows/mercury-t.yml — Mercury T.
- .github/workflows/mercury-t-psycho.yml — Mercury T | Psycho.

Каждый запускается при push/pull_request с изменениями в черновиках или каталоге анализатора, а также вручную через workflow_dispatch.

## Последовательность

1. Checkout репозитория.
2. Python 3.12.
3. compileall и полный набор unit-тестов.
4. Автоматический поиск Markdown-файлов во всех 02_CHAPTER_*/draft/, рекурсивно.
5. Запуск соответствующего анализатора с JSON- и Markdown-отчётом.
6. Публикация Markdown в GitHub Actions Summary.
7. Загрузка отчётов как artifact на 14 дней.

Поиск реализован Python-функцией discover_drafts, а не shell-глобами. README и index.md исключаются. Clean не сканируется.

## Статусы

- COMPLETED — входные файлы обработаны.
- NEUTRAL — черновики не найдены.
- Ошибка кода или теста приводит к failed job и видна отдельно от статуса литературного анализа.

## Авторский контроль

Оба workflow имеют только contents: read. Они не создают коммиты, не редактируют рукопись, не оставляют PR-комментарии и не блокируют merge по литературным предупреждениям.
