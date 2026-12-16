# Mercury-R — руководство пользователя

Mercury-R — отдельный модуль Mercury T для доказательной диагностики взрослого художественного диапазона. Рукопись остаётся read-only.

## Как устроена система

- Автоматический сканер находит словарные кандидаты и показывает точные места.
- Редактор оценивает пять измерений по авторской рубрике от 0 до 5.
- Калькулятор точно считает взвешенный процент.
- Отчёт привязан к SHA-256 исходного текста.
- База знаний содержит методологические источники и протокол калибровки.

Сканер не выставляет баллы по частоте слов. Это защита от ложной точности.

## Первый проход

Из корня репозитория:

    PYTHONPATH=tools/mercury-t python -m mercury_t.mercury_r manuscript/chapters/01/clean/chapter-01-final.md --layer external

Создаётся JSON и Markdown-пакет с SHA-256 и кандидатами для проверки.

## Второй проход

Создайте adjudication JSON на основе шаблона `config/mercury_r_adjudication_template.json`, скопировав SHA-256 из первого отчёта. Укажите пять оценок и текстовые обоснования. Для свидетельств, которые словарь не нашёл, добавьте `manual_evidence`: точную цитату из одной строки исходника, номер строки и измерение. Пример структуры:

    {
      "schema_version": "mercury-r-adjudication/1.0",
      "source_sha256": "SHA-256 из первого отчёта",
      "layer": "external",
      "dimension_scores": {
        "sexuality_intimacy": {"rating": 0, "rationale": "Обоснование по сценам и последствиям.", "evidence_ids": []},
        "psychoactive_states": {"rating": 0, "rationale": "Обоснование по сценам и последствиям.", "evidence_ids": []},
        "violence_coercion": {"rating": 0, "rationale": "Обоснование по сценам и последствиям.", "evidence_ids": []},
        "embodiment_physiology": {"rating": 0, "rationale": "Обоснование по сценам и последствиям.", "evidence_ids": []},
        "adult_emotional_intensity": {"rating": 0, "rationale": "Обоснование по сценам и последствиям.", "evidence_ids": []}
      }
    }

Запуск с расчётом:

    PYTHONPATH=tools/mercury-t python -m mercury_t.mercury_r manuscript/chapters/01/clean/chapter-01-final.md --layer external --adjudication /path/to/adjudication.json

Для короткой интерлюдии Цезии укажите fragment; для самостоятельной главы Цезии — caesia.

## Интерпретация

Процент — взвешенная редакторская оценка, а не процент слов/страниц. Ниже порога означает «нужна архитектурная проверка», но не команду добавить случайную сцену.

## Ограничения текущей версии

Нет автоматического семантического судьи. Сканер может пропускать синонимы и не понимает надёжно контекст, согласие, иронию, цитату, отрицание, метафору, POV и последствия. Итоговый балл без человеческой разметки не выдаётся.


## GitHub Actions

Ручной workflow: `.github/workflows/mercury-r.yml`. В Actions → Mercury-R — evidence-first chapter audit укажите Markdown-файл, слой и при необходимости adjudication JSON. Отчёт появится в Summary и в артефактах запуска. Для смешанной главы сначала подготовьте отдельные рабочие текстовые файлы внешнего слоя и Цезии: `--layer` задаёт порог, но не вырезает слой автоматически. Чистовики workflow не меняет.

## Исследовательская база

Структурный реестр источников: `knowledge/mercury_r/sources.json`. Сейчас это стартовый каталог методологических и нормативных ссылок, а не полнотекстовая библиотека форумов и книг. Полнотекстовое наполнение возможно только после проверки лицензии, условий доступа, приватности и прав на обработку. Источники не выставляют баллы.


## Методы художественной реализации

В adjudication JSON можно добавить `artistic_methods`: массив объектов с `method`, `note` и `evidence_ids`. Допустимые коды: `direct_depiction`, `subjective_perception`, `sensory_specificity`, `dialogue_behavior`, `relationship_dynamics`, `consequences`, `documentary_form`, `contrast`, `ellipsis_fragmentation`, `altered_state`. Каждый метод должен быть связан хотя бы с одним найденным или ручным evidence ID. Это описательная разметка, а не дополнительный источник баллов.


Поиск по структурному каталогу: `PYTHONPATH=tools/mercury-t python -m mercury_t.mercury_r_knowledge "position bias"`. Можно ограничить измерением через `--dimension adult_emotional_intensity`. Текущая версия ищет по метаданным и редакторским аннотациям, не по полнотекстовому содержимому книг и форумов.
