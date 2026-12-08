# ☿ Навигация по проекту

> **«Голос Меркурия»** · роман Захарова Ярослава  
> Карта документов и правил.

**Состояние:** глава I завершена, утверждённая редакция v4 перенесена в 02_CHAPTER_01/clean/; разработан полный Blueprint главы II v1.0.  
**Интеграция главы I:** PR [#7](https://github.com/hayferdahmer/golos-mercuria/pull/7) слит в main 8 декабря 2026 года.

## Быстрый маршрут

| Задача | Документ |
|---|---|
| Читать чистовик главы I | [Глава I — финальная редакция](../02_CHAPTER_01/clean/chapter-01-final.md) |
| Проверить архитектуру главы II | [Полный Blueprint главы II v1.0](chapter-02-blueprint-v1.0.md) |
| Читать историю подготовки главы II | [Предварительная архитектура главы II — архив](chapter-02-architecture-draft-v0.1.md) |
| Читать историю редакторской работы главы I | [Единый draft главы I](../02_CHAPTER_01/draft/chapter-01-full-draft-v1.md) |
| Начать работу над сценой | [Рабочий процесс](../WORKFLOW.md) |
| Проверить установленные факты | [Канон](canon.md) |
| Проверить стиль романа | [Стилевая хартия](../01_WRITING_RULES/style-charter.md) |
| Проверить непрерывность и типовые ошибки | [Каталог проблем](chapter-01-problem-taxonomy-v1.md) |
| Запустить или понять ботов | [Mercury T — инструкция](../06_TEXT_ANALYZER/README.md) |

## Обязательные источники перед написанием

1. Последние прямые решения автора.
2. [Канон](canon.md) — единственный реестр подтверждённых фактов.
3. [Протокол согласования](authoring-gates.md) — иерархия документов и preflight.
4. [Стилевая хартия](../01_WRITING_RULES/style-charter.md) и [стилистический состав](../01_WRITING_RULES/style-composition.md).
5. [Архитектура сцены](../01_WRITING_RULES/scene-design.md) и [правила взрослого контента](../01_WRITING_RULES/adult-content-and-physicality.md).
6. Blueprint именно той главы, над которой ведётся работа.
7. [Каталог проблем](chapter-01-problem-taxonomy-v1.md).

Если источники противоречат друг другу, работу остановить. Не выбирать удобную формулировку молча.

<details>
<summary><strong>Архитектура, персонажи и редакторская история</strong></summary>

- [Решения автора по итогам интервью](author-interview-decisions-v1.md) — авторское намерение; не заменяет канон.
- [Рабочая разработка Ильи и Романа](character-development.md) — гипотезы и варианты, не канон без подтверждения.
- [Концепция романа](novel-concept.md) — общий замысел и тематический вектор.
- [Blueprint главы I](chapter-01-blueprint-v3.md).
- [Композиционный аудит и редакторский проход главы I v4](chapter-01-composition-audit-v4.md).
- [Итоговое рецензирование и утверждение главы I](chapter-01-final-review-v1.md).
- [Полный Blueprint главы II v1.0](chapter-02-blueprint-v1.0.md) — авторская точка входа A и сценическая архитектура на рассмотрение; не заменяет канон и не разрешает автоматически переходить к чистовику.
- [Предварительная архитектура главы II](chapter-02-architecture-draft-v0.1.md) — историческая аналитическая записка, superseded.
- [Аудит репозитория, веток и PR](repository-audit-and-consolidation-v1.md).

</details>

<details>
<summary><strong>Художественные правила и инструменты</strong></summary>

**Нормативные:**
- [Стилевая хартия](../01_WRITING_RULES/style-charter.md).
- [Стилистический состав](../01_WRITING_RULES/style-composition.md).
- [Архитектура сцены](../01_WRITING_RULES/scene-design.md).
- [Взрослый контент и телесность](../01_WRITING_RULES/adult-content-and-physicality.md) — сексуальность, насилие, телесность, наркотики и изменённые состояния.
- [Литературные референсы](../01_WRITING_RULES/references.md) — авторы, конкретные книги и художественные инструменты.

**Практические и справочные:**
- [Авторский голос](../01_WRITING_RULES/author-voice.md).
- [Практический метод письма](../01_WRITING_RULES/practical-method.md).
- [Редакторская шкала](../01_WRITING_RULES/editorial-scorecard.md).
- [Библиотека писательского мастерства](../01_WRITING_RULES/craft-library.md).
- [Писательские сообщества](../01_WRITING_RULES/writing-communities.md).

</details>

<details>
<summary><strong>Mercury T — диагностика и исследовательская база</strong></summary>

- [Общая архитектура Mercury T](../06_TEXT_ANALYZER/MERCURY_T_MASTER_ARCHITECTURE.md).
- [Технический README и запуск](../06_TEXT_ANALYZER/README.md).
- [Psycho: возможности и ограничения](../06_TEXT_ANALYZER/psycho-README.md).
- [Scene Blueprint: проверка карточек](../06_TEXT_ANALYZER/scene-blueprint-README.md).
- [Story Intelligence](../06_TEXT_ANALYZER/story-intelligence.md).
- [Reader Feedback](../06_TEXT_ANALYZER/reader-feedback.md) и [протокол независимого чтения](../06_TEXT_ANALYZER/reader-test-protocol.md).
- [Psycho Lab](../06_TEXT_ANALYZER/knowledge/psycho_lab/README.md).

**Важно:** боты не измеряют литературное влияние, человечность, уникальность и реальную читательскую реакцию. Их сигналы — гипотезы для человеческой проверки. Рукопись остаётся read-only.

</details>

<details>
<summary><strong>Рукопись, архив, исследования и визуальная система</strong></summary>

- [README папки draft](../02_CHAPTER_01/draft/README.md).
- [Чистовик](../02_CHAPTER_01/clean/README.md).
- [Исходные сцены до общего прохода](../02_CHAPTER_01/source-scenes/pre-editorial-pass/README.md).
- [Исследовательские материалы](../03_RESEARCH/README.md).
- [Психиатрия и клиническая достоверность](../03_RESEARCH/psychiatry-clinical-sources.md).
- [Обложка и визуальная система](../05_COVER_AND_DESIGN/README.md).

</details>

## Защита будущих сцен

Архивные и исторические документы сохраняют историю, но не имеют нормативной силы.

- Глобальные правила действуют на весь роман.
- Частный Blueprint действует только на свою главу.
- Частные ограничения сцены действуют только в пределах утверждённой задачи.
- Для каждой новой главы создаётся собственная архитектура.
- Документ, не включённый в эту карту как действующий источник, не может самостоятельно устанавливать правила.

**Порядок:** сначала человек, потом его мир, и только потом то, что не должно существовать. Мистика не обязательна и не должна вытеснять психологическую правду.
