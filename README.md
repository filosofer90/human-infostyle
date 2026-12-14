# human-infostyle

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Скил для Claude, который редактирует текст так, чтобы он был ясным, конкретным и звучал как
написанный человеком. Объединяет два открытых скила:

- **[infostyle-skill](https://github.com/artgas1/infostyle-skill)** (artgas1): редактура по
  инфостилю Максима Ильяхова: убирает стоп-слова, штампы, канцелярит, пустые оценки и
  манипуляции, подстраивается под тип текста.
- **[humanizer](https://github.com/blader/humanizer)** (Siqi Chen): убирает признаки текста
  от нейросети по материалам Википедии «Signs of AI writing», не теряя фактов и голоса автора.

**[English summary below](#english)**

## Зачем объединять

Инфостиль чистит текст от воды, humanizer чистит от следов нейросети. Это разные слои. Текст без
единого стоп-слова может состоять из одних «это не просто X, а Y» и выводов-лозунгов. Текст
без следов ИИ может быть полон канцелярита. Скил проверяет оба.

## Что делает

- Убирает воду: вводные, усилители, пустые оценки, канцелярит, штампы, лишний пассив,
  отглагольные существительные, давление и лесть.
- Убирает 26 признаков нейросети: «не X, а Y», выводы одной строкой, разгоны вроде «давайте
  разберёмся», тройки по привычке, длинные тире, раздутую значимость, чужой авторитет,
  жирные метки, остатки чат-бота, пересказ того, что собеседник и так знает.
- Подстраивает строгость под тип текста: кнопка, форма, ошибка, пуш, SMS, модальное окно,
  лендинг, email, статья, пост, ответ в переписке, поддержка, документация.
- Сохраняет голос автора, а если дан образец текста, то подстраивается под него.
- Работает с русским и английским текстом: для английского используются оригинальные правила humanizer.
- Два формата ответа: обычный (контекст, текст, что изменилось, что уточнить) и полный разбор
  с оценками по пяти шкалам: ясность, конкретика, убедительность, голос, человечность.
- Режим файла (правит только прозу, код и ссылки не трогает) и встроенный режим для коммитов,
  пулл-реквестов и писем.

## Чем отличается от источников

- **Не выдумывает факты.** В infostyle было правило «в каждом тексте должна быть цифра», и оно
  подталкивало модель придумывать цифры. Здесь конкретика берётся только из текста или от
  пользователя. Если её нет, то скил ставит заметную заглушку `[срок ответа]` или задаёт вопрос.
- **Без длинного тире.** В отредактированном тексте нет ни одного длинного тире (—), даже
  грамматически нужного и даже если автор пишет с тире. Для каждого случая есть замена:
  запятая, двоеточие, союз, скобки или другой порядок слов. Короткое тире остаётся в
  диапазонах («10–15 минут»). Кавычки «ёлочки». Английские правила про дефисы и прямые
  кавычки заменены русскими: цепочки родительного падежа и смешанная типографика.
- **«Если…, то…».** Если условие с «если» стоит в начале предложения, то главная часть
  начинается с «то» с запятой перед ним: «Если найдёте дешевле, то вернём разницу».
- **Русские примеры.** Все признаки нейросети описаны на русских примерах; нумерация §1–§26
  совпадает с английской версией.
- **Новые типы текста:** посты и ответы в переписке.

## Состав

```
skills/human-infostyle/
├── SKILL.md                         порядок работы, правила, формат ответа
└── references/
    ├── ai-patterns-ru.md            26 признаков текста от нейросети (русская адаптация humanizer)
    ├── ai-patterns-en.md            оригинальные признаки humanizer для английского текста
    ├── stop-words.md                15 категорий стоп-слов инфостиля
    ├── manipulation-patterns.md     12 манипулятивных приёмов
    ├── text-types.md                правила по типам текста
    ├── scoring.md                   шкалы оценки и чеклист Ильяхова
    └── examples.md                  примеры «до» и «после»
```

## Установка

### Claude Code

```bash
/plugin marketplace add filosofer90/human-infostyle
/plugin install human-infostyle@human-infostyle
/reload-plugins
```

#### Автообновление

Для сторонних маркетплейсов автообновление по умолчанию выключено. Включите его один раз,
и новые версии будут приходить сами:

1. Выполните `/plugin` и откройте вкладку **Marketplaces**.
2. Выберите `human-infostyle` и включите **auto-update**.

После этого Claude Code в начале сессии сам проверяет маркетплейс и обновляет плагин. Чтобы
новая версия заработала в уже открытой сессии, выполните `/reload-plugins`.

Обновить вручную можно из терминала:

```bash
claude plugin marketplace update human-infostyle
claude plugin update human-infostyle@human-infostyle
```

Если скил раньше был загружен на claude.ai архивом, то удалите ту копию: она не обновляется
сама и будет дублировать плагин.

Или вручную: скопируйте папку `skills/human-infostyle` в `~/.claude/skills/` (для всех
проектов) или в `.claude/skills/` проекта.

### Claude.ai

Заархивируйте папку `skills/human-infostyle` в ZIP и загрузите её в разделе скилов в
настройках Claude, либо попросите Claude добавить скил из этого репозитория. Загруженный
так скил сам не обновляется: чтобы получить новую версию, загрузите новый архив вместо
старого. Если нужны автоматические обновления, то ставьте плагин через Claude Code, как
описано выше.

## Как пользоваться

Пишите обычными словами: «отредактируй этот текст», «убери воду», «сделай по-человечески»,
«текст звучит как нейросеть, поправь». Скил можно вызвать и по имени `human-infostyle`. Можно указать режим (лёгкая правка, стандартная,
глубокая переработка), попросить полный разбор с оценками или дать путь к файлу.

## Источники и лицензия

Лицензия MIT. Скил создан как производная работа от двух проектов под MIT, их уведомления об авторских
правах сохранены в [LICENSE](LICENSE), подробности в [NOTICE](NOTICE):

- [infostyle-skill](https://github.com/artgas1/infostyle-skill), © 2026 artgas1, версия 1.1.0.
  Основан на книге М. Ильяхова и Л. Сарычевой «Пиши, сокращай» и сервисе [Главред](https://glvrd.ru).
- [humanizer](https://github.com/blader/humanizer), © 2025 Siqi Chen, версия 4.0.0.
  Основан на странице Википедии [«Signs of AI writing»](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
  (WikiProject AI Cleanup).

Список изменений в [CHANGELOG.md](CHANGELOG.md).

---

<a id="english"></a>

## English

**human-infostyle** is a Claude skill that edits text to be clear, concrete and human-sounding.
It merges [infostyle-skill](https://github.com/artgas1/infostyle-skill) by artgas1 (Russian
editing by Maxim Ilyakhov's "information style": removes filler, clichés, bureaucratese, empty
praise and manipulation) with [humanizer](https://github.com/blader/humanizer) by Siqi Chen
(removes AI writing patterns based on Wikipedia's "Signs of AI writing", without losing facts or
the writer's voice).

Changes from the sources: the skill never invents numbers or facts (missing specifics become
visible placeholders or questions); humanizer's patterns are adapted to Russian with Russian
examples and Russian typography (dashes that Russian grammar requires stay; «guillemets» are the
standard quotes); English text is edited with the original humanizer patterns, kept unchanged in
`references/ai-patterns-en.md`.

Install in Claude Code with `/plugin marketplace add filosofer90/human-infostyle`, then
`/plugin install human-infostyle@human-infostyle`. MIT License; the original copyright notices are
kept in [LICENSE](LICENSE).
