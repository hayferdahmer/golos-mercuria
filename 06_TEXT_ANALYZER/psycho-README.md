# Mercury T | Psycho

**Mercury T | Psycho** — автоматический диагностический модуль для проверки потенциальной читательской вовлечённости романа «Голос Меркурия».

Он анализирует любопытство, движение сцен, ставки, эмоциональную динамику, мотивы/перечитываемость и финальный импульс. Использует Python standard library, не вызывает LLM/API и не расходует платные токены.

## Запуск

Из корня репозитория:

```bash
PYTHONPATH=06_TEXT_ANALYZER python -m mercury_t.psycho_analyzer \
  --rules 06_TEXT_ANALYZER/config/psycho_rules.json \
  02_CHAPTER_01/draft/part-01.md
```

Тесты:

```bash
cd 06_TEXT_ANALYZER
python -m unittest discover -s tests -v
```

## Результаты

- `06_TEXT_ANALYZER/psycho-report.md`
- `06_TEXT_ANALYZER/psycho-report.json`
- GitHub Actions Summary
- Artifact `mercury-t-psycho-report`

## Чего модуль не делает

Не измеряет подсознательное воздействие или «зависимость» от книги, не предсказывает дочитывание, не оценивает художественную силу числом и не исправляет текст. Его сигналы — поводы проверить сцену, а не приказы автору.

Подробности: [архитектура](psycho-architecture.md), [workflow](psycho-workflow.md), [диагностическая карта](psycho-scorecard.md).
