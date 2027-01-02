# Протокол испытаний BatchConv 1.4.0

## Протокол для f20bcc5 · 02.01.2027

[Точные команды, ограничения и результаты](docs/evidence/recheck-s/README.md) · [JUnit](docs/evidence/recheck-s/actions-27.xml) · [Инспекция APK](docs/evidence/recheck-s/inspection.json) · [Проверка совместимости](docs/evidence/recheck-s/compatibility.json)

- Код проверялся из чистого архива Git, SHA-256 `b543870342dddf64d2b0ecb94cd4f93269dd9852dffa075f84b0d0ef37230630`. На Linux прошли `python -m pytest -q`, Ruff, Bandit, JVM, тесты с ограничением ресурсов и четыре сценария Chromium. С эталоном совпали 22 плана, 21 маршрут и 26 ответов.
- В локальном APK проверены подпись debug v2, 40 видов интерфейса и полнота пакета. Извлечённый байткод на Linux прошёл 13 целевых проверок и 117 записей смешанной истории. Нативные библиотеки p4a локально использованы повторно.
- В [Actions №27](https://github.com/tpebopfx/BatchConv-App/actions/runs/53266050665) сборка и проверка debug APK прошли. SHA-256 по SBOM — `4f74354289b8f525e94a170c1af211bc027b44e535716b618327e4a6184529e4`. Готовый APK в GitHub отсутствует. Аудиты 8 и 17 пакетов остановили выдачу из-за KI-01. Относительно №23 совпали список компонентов и версии библиотек. Различаются хеши 4 из 135 ELF. При сравнении с локальным пакетом различаются хеши 80 из 135 ELF. Побайтовая воспроизводимость APK не подтверждена.
- Команда `python -m pytest -q tests/contracts tests/test_notifications.py tests/test_notification_apk.py tests/test_stabilization.py tests/test_database.py tests/test_tz3.py::test_migration_preserves_v1_and_rolls_back` на временной копии дала 172 успешных результата. Полная регрессия той же копии прошла без пропусков. Общий APK не собирался.

## KI-37…41 · результаты повторной проверки · BLOCKED по KI-01 · 02.01.2027

Ветка `feature/s2-1-structure`, проверенный код [f20bcc5a0410b766cdf926524f59620ffadd92f9](https://github.com/tpebopfx/BatchConv-App/commit/f20bcc5a0410b766cdf926524f59620ffadd92f9). [GitHub Actions №27](https://github.com/tpebopfx/BatchConv-App/actions/runs/53266050665) завершился с ошибкой аудита. В docs/evidence/recheck-s добавлены JUnit, инвентаризация, результаты сверки и команды воспроизведения. В docs/evidence/s214 добавлен тест смешанной истории. Обновлены KNOWN_ISSUES.md и REQUIREMENTS_TRACKER.md. Код приложения и workflow после проверки не менялись.

Прошли 416 тестов из 416 на Linux и те же 416 в GitHub, без пропусков. Сборка ARM64 debug и все пять этапов инспекции APK прошли. Оба аудита выявили только CVE-2026-137940 в Pillow 13.0.0. Шаг загрузки APK пропущен. На временной копии проверены 172 целевых теста и все 448 случаев из двух наборов. Полный протокол и ограничения — [KI-37…41](docs/evidence/recheck-s/README.md). Физический Android и реальный Colab не проверялись.

## KI-39 · совместимость с историей v1 · 02.01.2027

В [Actions №25](https://github.com/tpebopfx/BatchConv-App/actions/runs/53213526556) для d416a1a43fcb5bcdd209fecc1eba3fa3d003dd3e прошли 414 тестов, упал test_migration_preserves_v1_and_rolls_back. При исправлении KI-39 запрос стал требовать output_name даже у сокращённой базы v1. В batchconv/storage/database.py восстановлено чтение имеющихся столбцов. Повреждённый UTF-8 проверяется при разборе метаданных каждой записи. Схема и файлы пользователя не менялись. В tests/test_database.py добавлена проверка кириллицы, эмодзи, постраничной выдачи и восстановления после повторного открытия старой БД.

После правки прошли 58 тестов без пропусков. Команда — `python -m pytest -q tests/test_stabilization.py tests/test_database.py tests/contracts/test_storage.py tests/test_jobs.py tests/test_tz3.py::test_migration_preserves_v1_and_rolls_back`. Пройдены `ruff check .` и `git diff --check`.

## Воспроизведение KI-37…41 · 01.01.2027

Исходный снимок проверен в отдельной распаковке с добавлением только тестов. До исправления выявлены 10 отказов pytest и устаревшее состояние панели энкодера в Chromium. Эти отказы относятся к прежнему коду.

| Сценарий | Наблюдение до изменения | Проверка исправления |
| --- | --- | --- |
| KI-37 · поиск длительности | В каталоге модели Android есть libffprobebin.so, PATH пуст. У WAV на 2 секунды конвертер получал неизвестную длительность | Обычный поиск на Linux и имитация nativeLibraryDir дают 2 секунды. При отсутствующем файле или инструменте остаётся неопределённый прогресс |
| KI-38 · отказ каталога | На месте приватного каталога results появился обычный файл. Во время повторной очистки поток завершался с NotADirectoryError. После восстановления каталога следующее задание оставалось в очереди | Первый отказ отражён в истории, посторонний файл не затронут. После восстановления каталога проходит новое задание без перезапуска |
| KI-39 · повреждённый отчёт | Неверная кодировка, глубокая структура, нечисловое значение или чрезмерно длинное число в JSON одной записи мешали загрузке либо делали ответ истории непригодным для браузера | Проверены пять вариантов, включая неверный UTF-8 в TEXT и BLOB. Сохранены доступ к исправным записям, выдача проверенного результата и запуск следующей задачи |
| KI-40 · метаданные целостности | Ошибочный JSON мог обрабатываться как старая запись без хеша. Изменённый файл той же длины отдавался с HTTP 200 | При повреждении сведений о задании выдача и ZIP отклонены, байты оставлены на месте. Для старых записей без контрольной суммы сохранена проверка размера |
| KI-41 · удаление между опросами | При паузе, отмене и очистке истории до ответа следующего опроса API возвращал 404. Панель оставалась на паузе с доступными кнопками | В Chromium задержано ровно одно чтение. Реальная очередь и API вернули ошибку для удалённого задания. Сброшены этап, процент, ETA и команды. Повтор доступен |

После изменения прошли `python -m pytest -q tests/test_stabilization.py tests/test_database.py tests/contracts/test_storage.py tests/test_jobs.py` (56), `python -m scripts.ui_transitions`, Ruff и проверка синтаксиса JavaScript.

## Повторная проверка · KI-37…41 · 01.01.2027

Снимок feature/s2-1-structure до исправлений — 2f4c10e99f96ddb76a83d96b6d760322fdc0551c. ZIP сверен побайтно с Git, SHA-256 33cf2d1350e29a0abac06f90876d70b0ea327996ef7e36d8bc54b0dfa21ed647. Исправлены поиск FFprobe и обработка ошибок очереди в batchconv/jobs/manager.py, чтение SQLite и проверка результатов в batchconv/storage/database.py и results.py, сброс устаревших кнопок в ui/js/core/jobs.js. Добавлены проверки в tests/test_stabilization.py и scripts/ui_transitions.py.

Все десять новых случаев pytest выявили дефекты до исправлений. В Chromium после удаления задания воспроизведены активные кнопки для записи, которой уже нет. После исправления прошли 56 связанных тестов и проверка переходов Chromium. Каталог Android имитировался на Linux с настоящим FFprobe. Физический телефон не использовался.

## S2.1.7 · итог проверки перед объединением · BLOCKED · 01.01.2027

Последний проверенный в GitHub Actions коммит — 4636cc138d6d0e33315d3c71b1790cc6f8917981 в feature/s2-1-structure. [Запуск №23](https://github.com/tpebopfx/BatchConv-App/actions/runs/53174763944) завершён со статусом failure. Причина — KI-01. После проверенного SHA изменялись только журналы разработки, CHANGELOG.md, ROADMAP.md, KNOWN_ISSUES.md, REQUIREMENTS_TRACKER.md, docs/S2_1.md, docs/BUILD_WARNINGS.md и [материалы проверки](docs/evidence/s217/README.md). Слияний, публикации APK и тегов не было.

В GitHub прошли 405/405 тестов, Chromium, сборка и инспекция ARM64 debug APK. Оба аудита выявили только CVE-2026-137940 в Pillow 13.0.0. Загрузка APK пропущена. На отдельном стенде S3 с d437540 трижды прошли все 6 сценариев, демонстрация и восстановление после потери ответа. Физический Android и реальная сессия Colab остаются без проверки.

### GitHub Actions и состав Android

Ручной запуск через `gh workflow run build-android.yml -R tpebopfx/BatchConv-App --ref feature/s2-1-structure`. Результат сверяли через `gh run view 53174763944 -R tpebopfx/BatchConv-App` и GitHub API. Первая попытка с 17:40:13 до 17:59:33 UTC. Ветка и head_sha подтверждены в [сводке](docs/evidence/s217/actions-23.json).

| Команда или проверка | Результат |
| --- | --- |
| minimal и `bash scripts/quality.sh` | Успех. Состав [405 тестов](docs/evidence/s217/actions-23.xml) совпал с локальным JUnit S2.1.6. В CI нет пропусков, ошибок и отказов. Прошли Ruff, pip check, JVM, ограничение памяти, ENOSPC и четыре сценария Chromium. Bandit выдал 25 замечаний низкой важности, средних и высоких нет |
| `python -m scripts.check_audit --run` | Ошибка. Из восьми зависимостей только Pillow 13.0.0 имеет указанную уязвимость. Исправленная версия в ответе отсутствует |
| `bash scripts/prepare_android.sh` и `buildozer -v android debug` | GitHub собрал диагностический APK на ubuntu-24.04. Сверены [предупреждения компилятора](docs/BUILD_WARNINGS.md) относительно №22 |
| `bash scripts/verify_android.sh debug` | Успех. Проверены подпись, выравнивание ZIP, манифест, ARM64, параметры FFmpeg и состав пакета. minSdk 24, targetSdk 36, versionCode 102410400, разрешение только INTERNET. У 135 ELF выравнивание PT_LOAD не менее 16 КиБ. Найдены 91 модуль приложения, 57 файлов лицензий, локальный индекс, ресурсы интерфейса и блокнот. См. [инспекцию](docs/evidence/s217/inspection.json) |
| `bash scripts/audit_android.sh` | Ошибка. Из 18 дистрибутивов Python в [CycloneDX](docs/evidence/s217/components-23.cdx.json) проверены 17. Встроенный мост android не относится к PyPI. Единственная находка совпала с аудитом приложения |
| Получение результатов | Размеры, SHA-256 и CRC трёх архивов checks, audit и android-dependencies проверены. В копии JUnit удалены имя машины и время, синтетический абсолютный путь обезличен. Для APK доступна только контрольная сумма из отчёта сборки. Шаг загрузки APK пропущен |

Состав и версии 153 компонентов между №22 и №23 совпадают, у четырёх ELF изменились SHA-256. В сравнении №23 с локальной сборкой на готовых нативных библиотеках различаются 80 ELF. Эти сравнения не подтверждают побайтовую воспроизводимость двух чистых сборок одного SHA. Отдельная проверка остаётся в KI-14.

## S2.1.7 · дополнительные проверки · 01.01.2027

[Повторение проверки](docs/evidence/s217/README.md) · [Серверный стенд](docs/evidence/s217/s3.json) · [Локальная сборка](docs/evidence/s217/local.json)

Второй архив d437540a662790300e9d067877f7b54fce33ec64 содержит 335 файлов, все сверены с Git. Общий requirements.lock одинаков. Пакет batchconv_server идентичен 25cf267. Для HTTPS в отдельный каталог отобраны 91 файл batchconv из 4636cc1 и 10 файлов batchconv_server из d437540. Код и настройки S3 не попали в рабочее дерево приложения.

| Проверка | Фактический результат |
| --- | --- |
| Установка через pip с проверкой хешей и pip check | Новое окружение Linux, 11 пакетов с учётом серверных. Все модули в опыте загружены из нужной распаковки |
| python -m batchconv_server, python -m batchconv_server.lost_response, python -m unittest -v batchconv_server.checks | По три повтора. PNG из синтетического BMP получен и проверен. После потери подтверждения, перезапуска и трёх повторных запросов сохранились одна квитанция и одно задание. Все 18 запусков тестов успешны. Отрицательные проверки TLS ожидаемо вызвали два отказа рукопожатия в каждом прогоне |
| ruff check batchconv_server и bandit -r batchconv_server -ll | При первой проверке я не скопировал pyproject.toml в отдельный каталог. Ruff применил другую конфигурацию и выдал 26 замечаний. Проверена идентичность pyproject.toml в обоих снимках. Повтор со штатным файлом прошёл без изменения кода или настроек. В Bandit 18 замечаний низкого уровня. Средних и высоких нет |
| python -m pytest -q tests/contracts tests/test_frontend_security.py tests/test_audit.py tests/test_license_catalog.py | 128 прошли в чистой распаковке приложения. Ошибок и пропусков нет. Выборка входит в полную регрессию |
| buildozer -v android debug и bash scripts/verify_android.sh debug | Использован готовый дистрибутив p4a с нативными библиотеками. Ресурсы и код приложения собраны заново. Системный SDK Manager выдал предупреждения при загрузке сетевого манифеста. Установленные средства SDK 36 доступны. Для предупреждений о повторном применении двух исправлений SDL проверка patch --dry-run -R подтвердила наличие обоих изменений |
| apksigner verify --verbose и проверка assets/private.tar | Локальный debug подписан по v2. Проверены CRC, выравнивание, ABI, 135 ELF, 91 модуль, 57 файлов лицензий, 34 ресурса интерфейса и ipynb. Сервер и его дополнительные зависимости отсутствуют. На Linux из извлечённых ресурсов и байткода совпали все 40 видов Chromium с S2.1.6 |
| python -m scripts.check_audit --run, python -m scripts.audit_android, python -m batchconv_server.audit | Все три локальные проверки завершились с кодом 1. Проверены 8, 17 и 11 пакетов соответственно. Единственная находка в каждом отчёте — Pillow 13.0.0, CVE-2026-137940 |

Стенд слушал только loopback. Не проводились внешняя публикация, проверка мобильного клиента S3, установка APK, физический Android и реальная сессия Google Colab.

## S2.1.7 · отдельный стенд S3 и локальный APK · 01.01.2027

Проверяется 4636cc138d6d0e33315d3c71b1790cc6f8917981 в feature/s2-1-structure. Все 421 файл ZIP сверены с Git, SHA-256 d61b250ccec544bb2e388a89dd8b9b81c582d554d1439f68a5404a75d0fb08ba. Изменены docs/S2_1.md, docs/evidence/s217 и журналы. Действующий код приложения остался на 34be19c. [GitHub Actions №23](https://github.com/tpebopfx/BatchConv-App/actions/runs/53174763944) запущен вручную. Совпадение ветки и head_sha проверено.

В изолированной распаковке с сервером d437540 трижды прошли демонстрация, lost_response и 6/6 опытов S3. Локально прошли 128 целевых тестов, инспекция отладочного APK с готовыми нативными библиотеками и 40 снимков Chromium. GitHub завершил minimal и tests с успехом. В JUnit те же 405 тестов без пропусков. Аудит зависимостей CI и три локальных аудита выявили KI-01.

## Регрессия S2.1.6 · 01.01.2027

[Команды для повторения](docs/evidence/s216/README.md) · [машиночитаемая сводка](docs/evidence/s216/report.json) · [результаты pytest](docs/evidence/s216/tests.xml) · [медиа](docs/evidence/s216/media.json)

Полная регрессия из git archive коммита `36e9de8d0bad7ad24b5b174a204e57bf8795266b`, SHA-256 `d81ab3586689a156715f38ce1c0b0bdb77b83ba90341945132160b32a6cb0660`, проверены все 414 файлов. Длительные задания запущены из отдельной распаковки e156e6a. Из JUnit удалены имя хоста и временная отметка. Тестовый абсолютный путь в одном параметре заменён на absolute_path. Результаты сохранены. Проведена сверка изменений относительно 630c9d2. Программа, мультимедиа, блокнот, сценарии запуска и Android-проект остались прежними. Код S2.1.6 добавляет проверки. Идентификатор архива с прикреплённым отчётом отличается от снимка для регрессии.

| Проверка | Результат |
| --- | --- |
| `python -m pytest -q --junitxml=tests.xml --tb=short` | 405 прошли за 416.40 с. Пропусков и ошибок нет. 20 новых проверок относительно S2.1.5. Время измерено при параллельной нагрузке |
| `python -m pip check`, compileall, Ruff, Node, scripts/generate.py, scripts/check_progress.py, check_matrix.py | Ошибок нет. Повторная генерация не изменила хеши. В отдельной распаковке с одним байткодом прочитаны 91 модуль, 94 ресурса вместе с лицензиями и двумя адресами блокнота |
| `python -m scripts.ui_check`, ui_transitions, ui_addendum, ui_fps, compare_views.py | Четыре сценария Chromium прошли с реальной обработкой и моделью Android-моста. В S2 и текущей выгрузке совпали 40 снимков, включая RU/EN, обе темы, пять экранов, ширины 320 и 768 px |
| `bash scripts/test_transfers.sh`, `python -m scripts.no_media_check`, `python -m scripts.pressure_check` | Передача файлов и ссылки в JVM, конвертация изображений без FFmpeg, ограничение памяти дочернего процесса и ошибка записи ENOSPC с сохранением оригинала прошли |
| public_calls.py, check_media_plans.py, compare_media.py, measure.py | Проверены 80 элементов интерфейсов Python. Доступен дополнительный метод Imports.lease. Совпали 22 плана, 512 конфигураций, 768 вариантов энкодера, 21 маршрут и 26 ответов. Совпали SHA-256 JPEG и видео во всех пяти повторах. На 1306×734 → 1280×720 остались 58 кадров при 2877/100. Время и память не использованы как критерии равенства |
| history_compat.py, open_histories.py, open_processes.py | Обе версии по очереди открывали общую базу. Успешны 6 запусков, 400 открытий в потоках и 240 записей из четырёх процессов. Целостность 60 баз и 40 старых записей сохранена |
| queue_stress.py и отмена при активной паузе FFmpeg | За три прогона 960 отправок дали 240 уникальных заданий и 12 проверенных архивов. 84 гонки с очисткой завершились полным ответом либо 404. Старый ключ после очистки давал 410. Приостановленный процесс не мешал отменить 20 ожидающих заданий и принять следующее |
| test_notebook.py, cross_notebook.py | Автономный запуск из поставки и взаимный обмен с S2. По семь сценариев, включая неверный JSON по схеме, несовпадение имени, хеша и частичный успех. Ячейки выполнялись в отдельном Python с заглушкой выбора файлов Google. Ноль событий сокетов Python. Наследование запрета сокетов проверено в дочернем процессе |
| check_geometry, check_fps и stress_encoder | Из 236 775 расчётов 334 недопустимы. Для 67 файлов получены 61 кодирование, 2 сохранения и 4 ожидаемых отказа. Все 59 строк FPS совпали с контрольными. В контейнерах с шагом 1 мс наибольшее отклонение 0,5 мс. Отдельно проверены 30 минут VFR, Full HD в два прохода, 4K и вертикальный VFR. В этих четырёх прогонах сверены 19 062 кадра, максимальный сдвиг меток 0 мкс |
| target_check и двухминутное движение со звуком | Full HD, цель 12 МБ, отклонение −8,21%. Для 25 МБ на шумовом образце −17,07% и −14,02%. Выход за ±5% показан пользователю предупреждением. При движении со звуком −2,61% и −2,63%. Точность зависит от материала. См. KI-10 |
| `bandit -r batchconv main.py colab -ll`, `python -m scripts.check_audit --run` | 25 замечаний низкого уровня, средних и высоких нет. Из восьми зависимостей единственная находка — CVE-2026-137940 в Pillow 13.0.0. Код завершения аудита 1. Исключений для уязвимости не добавлено |

Для проверки блокировки сети попытка создать отдельное пространство имён Linux была отклонена окружением. Применён фильтр seccomp только к процессу ячеек и его потомкам. Первая служебная сверка импортов не смогла получить через inspect.signature конструктор унаследованного исключения. Для исключений сверяется доступность класса Exception, для остальных элементов — реальные сигнатуры. Набор публичных имён указан в public_calls.py. Случайные реэкспорты внутренних зависимостей API, jobs и requests при разделении файлов изменились. Путь импорта для таких имён следует выбирать по модулю-владельцу.

Новая сборка APK, Android-аудит, физический Android, живая сессия Colab, проверка S3 и Actions на этом шаге не проводились. Положительный результат S2.1.6 относится к описанным испытаниям Linux.

## S2.1.6 · проверено на Linux · 01.01.2027

Ветка feature/s2-1-structure. Проверенный снимок [36e9de8](https://github.com/tpebopfx/BatchConv-App/commit/36e9de8d0bad7ad24b5b174a204e57bf8795266b), поставляемый код 34be19c. С этого снимка изменены только документация и материалы испытаний. Сценарии сравнения сохранены в 16b4097. Итоги в docs/evidence/s216, docs/S2_1.md, CHANGELOG, ROADMAP и REQUIREMENTS_TRACKER.

Чистый ZIP проверен на Linux. Все 405 тестов pytest без ошибок и пропусков, четыре сценария Chromium, JVM, проверки низких ресурсов, история, очередь и автономные ячейки прошли. Совпали 40 видов UI, 67 сценариев геометрии, 59 вариантов FPS и контрольные результаты S2. См. [сводку](docs/evidence/s216/report.json), [JUnit](docs/evidence/s216/tests.xml) и [нагрузку](docs/evidence/s216/media.json). Аудит зависимостей завершился с кодом 1 из-за KI-01.

## S2.1.6 · сравнение с S2 и одновременные запросы · 01.01.2027

Код приложения остался на 34be19c. Проверки выполняются в отдельной распаковке 36e9de8 (414 файлов). В docs/evidence/s216 добавлены public_calls.py, cross_notebook.py, queue_stress.py и [инструкция](docs/evidence/s216/README.md). Для длительных сценариев использована выгрузка e156e6a с теми же файлами программы и сценариями обработки.

Сверены 80 публичных имён и сигнатур в восьми модулях, 21 маршрут, 26 ответов, 22 плана, 512 наборов возможностей и 768 комбинаций энкодера. Совпали 40 снимков с S2. Блокноты и база SQLite проверены в обоих направлениях. Три прогона queue_stress.py дали 960 отправок, 240 заданий, 12 ZIP и успешную очистку. Для 84 запросов при одновременной очистке получено 35 полных результатов и 49 ожидаемых ответов 404. Реальный FFmpeg выдержал паузу и отмену 20 ожидающих задач. Новое задание принято с HTTP 202.

## S2.1.6 · автономный блокнот · 01.01.2027

Ветка feature/s2-1-structure. На базе e156e6a добавлены tests/contracts/test_notebook.py и tests/contracts/offline_cells.py, обновлён CONTRIBUTING.md. Отдельный интерпретатор запускает три ячейки из поставляемого ipynb и проверяет, что модули загружены из него. Приложение и содержимое блокнота не менялись.

python -m pytest -q tests/contracts/test_notebook.py tests/contracts/test_packaging.py — 3 успешно. Семь сценариев охватывают одно задание, подмену имени, несовпадение контрольной суммы, неверную схему, полный отказ пакета, частичный ZIP и два успешных результата в обратном порядке загрузки. Сверены 58 кадров при 2877/100 и исходные файлы. Для Linux при недоступности отдельного сетевого пространства использован фильтр seccomp с проверкой наследования запрета на создание сокетов IPv4 и IPv6. Google-интерфейс выбора файлов имитировался.

## S2.1.6 · контроль зависимостей · 01.01.2027

База feature/s2-1-structure — 630c9d2, проверенный код 34be19c. SHA-256 ZIP 4bd4125d1aa1c17fdc6f2647295c6b173958a6a3d54f4874dad7636c79ee30d3, совпали 411 файлов. Для сравнения заново распакован S2 от 1d51015 и сверены 321 файл. В tests/contracts добавлен test_dependencies.py и усилен test_ui_assets.py. Правила описаны в ARCHITECTURE.md. Код приложения не менялся.

На входном снимке python -m pytest -q tests/contracts tests/test_stabilization.py дал 109 успешных проверок. После изменений python -m pytest -q tests/contracts дал 104 успешные проверки, ruff check tests/contracts прошёл. Временные копии с четырьмя нарушениями были отклонены. Проверены отложенная зависимость ядра от очереди, цикл SQLite, прямой импорт между экранами и внешний реэкспорт JavaScript.

## Проверка S2.1.5 · 01.01.2027

[Сводка и результаты сравнения](docs/evidence/s215/report.json) · [JUnit](docs/evidence/s215/tests.xml) · [Сценарий снимков](docs/evidence/s215/compare_views.py)

Из Git получен снимок `34be19ce77a3868754beed53c3647445346a8824`, SHA-256 ZIP `c945af9a8fd57c37c2a37500ad7e617da6b215944b8857d2bfce113b5f3b1e08`. Сверены все 409 файлов. В ZIP с протоколом добавлена документация, для него вычисляется своя сумма.

| Проверка | Результат |
| --- | --- |
| `python -m pytest -q --junitxml=tests.xml --tb=short` | 385 прошли. Сбоев и пропусков нет. Проверены MIME, достижимость и отсутствие циклов в зависимостях 19 файлов JS и 11 CSS. Прошли ruff, pip check, compileall, Node, check_progress и check_matrix, повторная генерация и проверка хешей |
| `python -m scripts.ui_check`, ui_transitions, ui_addendum, ui_fps | Chromium. Проверены очередь, пауза, смена языка, навигация, повтор запроса после потери ответа, настройки после смены порта, отказ записи, 46 разделов лицензий, дробные FPS, задержанные ответы и ограничение CSP. Мост имитировался |
| `PYTHONPATH=. python docs/evidence/s215/compare_views.py` при CHROMIUM=/usr/bin/chromium | Общий сценарий запускался из корней распакованного 5e3c92d, текущего снимка и набора ресурсов и байткода из debug APK. Все 40 SHA-256 совпали. Пять экранов, RU/EN, обе темы, 320 и 768 px |
| `PYTHONPATH=. python docs/evidence/providers_s0/measure.py`, check_media_plans.py | Совпали 21 маршрут, 26 ответов, 22 плана, SHA-256 JPEG и видео. Пройдены scripts/test_transfers.sh, scripts.no_media_check и scripts.pressure_check |
| `buildozer -v android debug`, `bash scripts/verify_android.sh debug` | Успешно на Linux с копией готового нативного дистрибутива. ARM64, SDK 24…36, 91 модуль и 57 лицензий. SHA-256 APK `e2e49f64488d1dfd3aadf00393f87d09fbe115dea261682db9a1a2e59288bdef`. Из assets/private.tar извлечены известные файлы. Сверены 34 ресурса ui и запущен локальный сервер из .pyc в Chromium на Linux |
| `bandit -r batchconv main.py colab -ll`, `python -m scripts.check_audit --run`, `python -m scripts.audit_android` | Средних и высоких замечаний Bandit нет. Проверены 8 зависимостей проекта и 17 поставляемых Python-дистрибутивов APK с тем же набором версий. Оба аудита блокирует CVE-2026-137940 в Pillow 13.0.0 |

Это проверка кода приложения, локальной сборки и состава архива. На устройстве не проверялись WebView, SAF и разрешения. Сборка из чистой среды на GitHub и реальный Google Colab не запускались.

## S2.1.5 · проверка интерфейса · 01.01.2027

Полностью проверенный на Linux [код 34be19c](https://github.com/tpebopfx/BatchConv-App/commit/34be19ce77a3868754beed53c3647445346a8824) в feature/s2-1-structure. Модули ui/js, ui/styles, интеграция WebView, проверки сборки и Playwright описаны ниже. В этом шаге обновлены план, CHANGELOG, ROADMAP и docs/evidence/s215. Ветка уведомлений feature/android-job-notification создана отдельно от 34be19c.

Пройдены 385 тестов pytest без пропусков, 4 сценария Chromium, JVM, низкие ресурсы и сборка локального отладочного APK с готовыми нативными библиотеками. Повторно проверены 40 видов интерфейса из извлечённых файлов. В обоих аудитах замечание KI-01. Телефон, Google Colab и Actions для этого SHA не проверялись.

## S2.1.5 · модули интерфейса · 01.01.2027

Проверенная база 5e3c92d, 379 файлов, SHA-256 ZIP 8e59ecd7d8b8247b496ebd055eaad808635658817bd8c845eddfce0257fd86b5. Разделены ui/app.js и style.css, добавлены ui/js и ui/styles. Обновлены index.html, messages.json, scripts/ui_*, quality.sh, проверка состава APK, tests/test_frontend_security.py и tests/contracts/test_ui_assets.py.

Из 40 снимков Chromium до и после переноса совпали 40. Команда PYTHONPATH=. python docs/evidence/s215/compare_views.py выполняется из двух распаковок одним и тем же скриптом. Прошли ruff check ., проверка синтаксиса Node, 41 проверка pytest API, ресурсов и упаковки, scripts.ui_addendum с отказом записи на ПК и имитацией моста. Упаковку и WebView нужно проверить отдельно.

## Протокол S2.1.4 · 01.01.2027

[Отчёт](docs/evidence/s214/report.json) · [JUnit](docs/evidence/s214/tests.xml) · [Повторение проверок](docs/S2_1.md) · [Контракт API и БД](tests/contracts/api.json).

Проверен коммит `efd0827e1009deb5d22f94d838fe723d7e1f6996` в feature/s2-1-structure. Команда `git archive --format=zip --prefix=BatchConv-App/ efd0827` дала SHA-256 `a7b6fd7d9e552fd0ee79141be64bd2369772541ba0424e21facaea5553ca7756`. Сверены все 375 файлов с Git, CRC и комментарий архива. Предыдущий снимок 67e9644 содержит 357 файлов, SHA-256 `98d74d0fa018276b338b712b4151f856b7c20cbf712d1736388fdbb4c29ceaf5`. Итоговый ZIP с отчётом получает собственную сумму. Код приложения при подготовке отчёта не менялся.

| Проверка | Результат и границы |
| --- | --- |
| Подготовленная Linux-среда, Python 3.14.10. `python -m pip check`, compileall, `ruff check .`, `node --check ui/app.js`, `python scripts/generate.py` | Успешно. SHA-256 шести файлов UI и Colab совпали до и после повторной генерации. Проверки check_progress.py и check_matrix.py подтвердили согласованность матриц 112 и 120 |
| `python -m pytest -q --junitxml=tests.xml --tb=short` | 384 прошли, 0 ошибок, 0 пропусков. В набор входят 84 теста tests/contracts, в том числе 31 тест API. Для 19 закрытых правил проверен отказ до чтения тела. Сбой удаления после принятия задания и два одновременных открытия истории воспроизводятся отдельными тестами |
| `PYTHONPATH=. python docs/evidence/providers_s0/measure.py`, check_media_plans.py и compare_media.py | С базой 1d51015 совпали 21 маршрут API, 26 ответов, SHA-256 JPEG и видео, 22 плана, 512 конфигураций конвертера и 768 вариантов энкодера. Пять повторов видео 1306×734 → 1280×720 сохранили 2877/100 FPS и временные метки 58 пакетов |
| `history_compat.py`, `open_histories.py`, `open_processes.py` в docs/evidence/s214 | За 6 запусков в обе стороны между 67e9644 и efd0827 проверены выдача и очистка, SHA-256, имена Unicode и пути. На чистом коде успешны 400 открытий 100 новых баз четырьмя потоками. Отдельно четыре процесса проверили 60 баз, по 20 пустых, v1 и v2. Все 240 новых и 40 исходных записей сохранены. Схема и индексы совпали с эталоном, integrity_check вернул ok во всех случаях. Параллельная работа с одной очередью заданий не проверялась |
| `python -m venv`, `python -m pip install --no-cache-dir --require-hashes -r requirements.lock`, `python -m pip check`, `python -I docs/evidence/s214/bytecode.py` | В отдельной среде заново установлены 8 зависимостей. Успешны повтор истории, запуск без FFmpeg и проверка скомпилированных модулей. В каталоге 91 модуль BatchConv в .pyc без исходных .py. Получены и сверены 66 ресурсов, включая 57 текстов лицензий и оба адреса блокнота. Это проверка на ПК |
| `bash scripts/test_transfers.sh`, `python -m scripts.no_media_check`, `python -m scripts.pressure_check` | Прошли проверки передачи и ссылок на JVM, PNG → JPEG без FFmpeg, нехватки памяти, ENOSPC и сохранности исходника |
| `python -m scripts.ui_check`, ui_transitions, ui_addendum, ui_fps | Chromium на Linux. Проверены RU/EN, темы, ширина 320 px, навигация, пауза, отмена, ZIP, история, настройки и точные FPS. Мост Android имитируется |
| Автономный блокнот и S3 | Три ячейки v2 выполнены локально в изоляции с имитацией выбора файлов. Оригинал принят, переименованная копия отклонена, соединений Python нет. В отдельном каталоге с batchconv_server из d437540 прошли `python -m batchconv_server` и 6 тестов `python -m unittest -v batchconv_server.checks`. Использовался локальный HTTPS, сервер остановлен |
| `bandit -r batchconv main.py colab -ll` и `python -m scripts.check_audit --run` | У Bandit 0 высоких, 0 средних, 25 низких замечаний. Аудит завершился с кодом 1. Из 8 зависимостей одна уязвима, Pillow 13.0.0 CVE-2026-137940. В отчёте нет исправленной версии. Исключений не добавляли |

Результаты проверки геометрии, длительного кодирования и сетки FPS на 392936e приведены ниже отдельно. Повтор этих расширенных прогонов на efd0827, GitHub Actions, сборка и аудит APK, физический Android и настоящий Google Colab в этот этап не входили. S2.1.4 подтверждён на Linux в границах [плана](docs/S2_1.md). Статус стабильного релиза не присвоен.

## S2.1.4 · итог проверки на Linux · 01.01.2027

Ветка feature/s2-1-structure. Проверен [код efd0827](https://github.com/tpebopfx/BatchConv-App/commit/efd0827e1009deb5d22f94d838fe723d7e1f6996). После 67e9644 разделены batchconv/api/, storage/{database,schema,imports}.py, обновлены jobs/manager.py, services/jobs.py, совместимые импорты, tests/contracts/, tests/test_database.py и tests/test_tz3.py. Устранены KI-33…35. Версия БД, пути, 24 правила Flask, интерфейс и заданные форматы сохранены. В итоговом коммите добавлены отчёт и сценарии проверки в docs/evidence/s214, обновлены план и заметки.

Из чистого архива запущены 384 теста pytest. Все прошли без пропусков. Успешны также проверки в Chromium, на JVM, без FFmpeg и при нехватке ресурсов. Сравнение с базой S2, совместное чтение с 67e9644, нагрузка SQLite, автономные ячейки и отдельная проверка S3 с d437540 прошли. Аудит requirements.lock заблокирован KI-01. GitHub Actions и APK для этого кода, физический Android и Google Colab не проверены.

## S2.1.4 · приватные копии · 01.01.2027

После 20daa5a реестр импортов и удержание на время запроса перенесены в storage/imports.py. Сохранены прежние имена в imports.py. Обновлены storage/__init__.py, jobs/manager.py, services/jobs.py, архитектурные заметки, план S2.1 и tests/contracts/{test_storage,test_packaging,test_api_contract}.py. Воспроизведён и исправлен KI-35.

Linux. До исправления при отказе удаления получены 500 и 400. После исправления в пяти прогонах по два запроса вернули 202 с одинаковым идентификатором, повторное удаление сработало. Одновременная отправка четырёх запросов тоже проверена пять раз. В новой проверке зависимостей оказалось ошибочным предположение о полном отсутствии sqlite3 после импорта archives. Обработчик SQLITE_FULL использует стандартную библиотеку. Проверяем независимость от хранилища истории и отдельно отсутствие sqlite3 при импорте results и imports. Прошли ruff check ., 39 тестов python -m pytest -q tests/contracts/{test_storage,test_packaging,test_api_contract}.py и 35 тестов python -m pytest -q tests/test_database.py tests/test_stabilization.py tests/test_jobs.py tests/test_api.py tests/test_tz3.py -k 'import or lease or storage or retry or database or native_analysis or shutdown or clear or restart or retain or queue_full'. Повторное сравнение measure.py и 31 тест API прошли.

## S2.1.4 · хранение истории · 01.01.2027

После 7399e63 перенесены storage/database.py и storage/schema.py, сохранён импорт через database.py, обновлены api/__init__.py, api/history.py и jobs/manager.py. В tests/test_database.py и docs/evidence/s214 добавлены проверки совместимости и конкуренции KI-33, KI-34. Перед переносом сверены 370 файлов архива 7399e63 с Git, SHA-256 архива 7f3a721a749b81ff1cf7c58638a499b4eb4367a1e47dead8b187c5de5e1113a2.

Linux. До исправления получены duplicate column name job_type и 19 ошибок блокировки из 400 открытий. Повтор с трассировкой показал 15 отказов при включении WAL. После исправлений прошли три запуска PYTHONPATH=. python docs/evidence/s214/open_histories.py, в сумме 1200 открытий и 300 проверок целостности. python docs/evidence/s214/history_compat.py BASE_DIR прошёл до и после переноса на базе 67e9644, по 6 отдельных запусков. В каждом направлении проверены выдача результатов по SHA-256, имена Unicode, пути, история, версия и очистка. Прошли 26 тестов python -m pytest -q tests/test_database.py tests/test_tz3.py tests/test_stabilization.py -k 'migration or sql or database or history or rollback or clear or recover or restart or late or legacy_result', 30 тестов tests/contracts/test_api_contract.py, ruff check . и сравнение measure.py с 392936e по 21 маршруту, 26 ответам и суммам JPEG и видео.

## S2.1.4 · передача, результаты и история · 01.01.2027

После 17cec9f созданы api/{handoff,history,results}.py, обновлена карта ARCHITECTURE.md. Фабрика регистрирует группы явно. Сохраняются порядок декораторов, оба адреса одного блокнота, имена endpoint, блокировка выдачи результата и прежний набор полей истории.

Linux. После каждой из двух групп прошли 30 тестов test_api_contract.py, ruff check . и сравнение 21 маршрута, 26 ответов и сумм результатов measure.py. Отдельно прошли 23 теста pytest -k 'colab or manifest or handoff or notebook or schema_v2' и 31 тест -k 'result or archive or recovery or clear or cleanup or sql or history or paging or retry_identity or shutdown or migration or restart'. Реальный Google Colab не использовался.

## S2.1.4 · импорт и локальные задания · 01.01.2027

После 70834c1 вынесены api/{inputs,encoder,converter,jobs}.py. Обработчики используют путь, полученный при удержании импорта. Прежний порядок сохранён. Сначала авторизация и чтение управляющих полей, далее проверка повтора и только затем удержание файла. Кеш общий для обоих инструментов в рамках одного приложения. Изменены tests/test_tz3.py и tests/contracts/test_api_contract.py.

Linux. После выделения анализа и после выделения создания заданий отдельно совпали 21 маршрут, 26 ответов и SHA-256 результатов через measure.py. Прошли 13 тестов фильтра 'analy or import or resource_failure or options_errors or handoff' и 19 фильтра 'native_analysis_holds or retry or cancel or control_first_pass or deleted_key or provider_preserves or shutdown or enqueues or auth_upload' в tests/test_api.py, tests/test_tz3.py и tests/test_stabilization.py. Два новых случая удаления входа при анализе прошли. 30/30 test_api_contract.py на новом коде и на 67e9644. Дополнительно пять повторов -k concurrent_retry прошли.

## S2.1.4 · общие проверки и ресурсы · 01.01.2027

После 3a38e6f файл batchconv/api.py преобразован в пакет. Вынесены security.py, requests.py, resources.py и catalog.py. Сохранены импорты create_app и runtime_report, а также прежний модуль batchconv.requests. Обновлены ARCHITECTURE.md, DECISIONS.md и ссылка в FUTURE_FEATURES.md.

Linux. Сверены 21 маршрут, 26 ответов и суммы выходов с помощью measure.py. Прошли 29 тестов test_api_contract.py, ruff check . и ещё 17 проверок python -m pytest -q tests/test_api.py tests/test_frontend_security.py tests/test_license_catalog.py tests/test_tz3.py -k 'test_api or frontend_security or license_catalog or json_request_limits or ambiguous_or_excessive'.

## S2.1.4 · исходный контракт · 01.01.2027

На базе 67e9644 добавлены tests/contracts/api.json и test_api_contract.py. До исправлений сохранён снимок с SHA-256 98d74d0fa018276b338b712b4151f856b7c20cbf712d1736388fdbb4c29ceaf5, все 357 файлов совпадают с Git. Изменён только статус S2.1.4 и добавлены проверки.

На Linux команда python -m pytest -q tests/contracts/test_api_contract.py прошла 29/29. При первом запуске тестов EnvironBuilder не поддерживал with, переключено на contextlib.closing. Проверены 24 адреса, их имена и методы, оба адреса блокнота, ресурсы, CSP, отказ до чтения тела для 19 закрытых маршрутов, лимиты, параметры и схема SQLite v2. Через docs/evidence/providers_s0/measure.py со стандартным роликом совпали 21 маршрут API, 26 ответов и суммы результатов с 392936e.

## Подробный протокол S2.1.2 и S2.1.3 · 01.01.2027

[Сводка двух снимков](docs/evidence/s21/report.json) · [344 теста JUnit](docs/evidence/s21/tests.xml) · [Входы, размеры, FPS и нагрузка](docs/evidence/s21/media.json) · [Метод сравнения](docs/S2_1.md).

Из Git экспортированы cc24412 и 392936e с помощью `git archive --format=zip --prefix=BatchConv-App/` и распакованы независимо от рабочего дерева. В обоих ZIP сверены комментарий с SHA, CRC, точный набор имён, отсутствие закрытых файлов и каждый байт с соответствующим объектом Git. Для 392936e проверены 354 файла, SHA-256 архива кода `40629f81903279bdc26a0602ad65874585485d682be969c2d62a842c62a27e62`. Итоговый архив с обновлённой документацией имеет собственную сумму. Интерпретатор и зависимости взяты из подготовленной Linux-среды. Установка Android с нуля здесь не выполнялась.

| Проверка | Факт |
| --- | --- |
| `python -m pip check`, compileall, `ruff check .`, `node --check ui/app.js`, `python scripts/generate.py` | Успешно. Повторно сверены SHA-256 блокнота, обеих схем и JS/JSON |
| `python scripts/check_progress.py` и `docs/evidence/providers_s0/check_matrix.py` с приложением №4 | 112 и 120 критериев согласованы. До фиксации 392936e найдена и исправлена устаревшая ссылка в FUTURE_FEATURES.md |
| `python -m pytest -q --junitxml=tests.xml` | cc24412 прошли 325, 392936e прошли 344, пропусков и ошибок нет |
| `PYTHONPATH=. python docs/evidence/providers_s0/measure.py` и дифференциальные проверки | Совпали 21 маршрут API и 26 ответов, контрольные суммы JPEG и видео в пяти повторах, все 22 плана, 512 сочетаний возможностей и 768 вариантов энкодера с отказами. Скорость под параллельной нагрузкой не использовалась как эталон |
| `bash scripts/test_transfers.sh`, `python -m scripts.no_media_check`, `python -m scripts.pressure_check` | Проверены JVM, окружение без FFmpeg, отказ записи, ENOSPC, лимит памяти дочернего процесса и сохранность оригинала |
| `python -m scripts.ui_check`, ui_transitions, ui_addendum, ui_fps | Chromium на Linux. RU/EN, обе темы, ширина 320, переходы, пауза и отмена, ZIP, история, настройки, дробные частоты и задержанные ответы. Мост Android имитируется |
| `python -m scripts.check_geometry` и `python -m scripts.check_fps` | На обоих снимках совпали 236 775 расчётных вариантов, 67 испытаний размеров и 59 сценариев FPS. Среди 67 случаев 61 кодирование, 2 сохранения исходной геометрии и 4 ожидаемых отказа. В режиме source наибольшая разница PTS 500.0 мкс. Отдельно проверены 24, 25, 30, 50 и 60 FPS |
| `python -m scripts.stress_encoder` | На обоих коммитах пройдены 4 случая. Все кадры и исходники сохранены, сдвиг PTS равен нулю. Для каждого запуска исходная синтетика создаётся заново, точное равенство размеров разных исходников не требуется |
| QA-085 через `python -m scripts.target_check` и пример ниже для 1280×720 | 392936e, цель 25 МБ. На ролике с движением и звуком отклонения −2,61% и −2,63%. На шуме −17,07% и −14,02%. При цели 12 МБ на Full HD результат −8,21%. Отклонения свыше 5% вызвали предупреждения. Временный сборщик сначала принял строки прогресса за JSON. Для отчёта прочитана итоговая строка, оба запуска завершились успешно |
| Автономный блокнот и S3 | Три ячейки выполнены локально с имитацией выбора файлов без сетевых соединений. Оригинал принят, переименованная копия отклонена. В отдельном каталоге соединены только batchconv текущего снимка и batchconv_server из d437540. Прошли `python -m batchconv_server` и 6 тестов `python -m unittest -v batchconv_server.checks`. Локальный HTTPS остановлен |
| `bandit -r batchconv main.py colab -ll` и `python -m scripts.check_audit --run` | У Bandit нет замечаний средней и высокой серьёзности, на 392936e учтены 25 низкой. В 8 зависимостях requirements.lock одна известная уязвимость Pillow 13.0.0 CVE-2026-137940, исправленная версия в отчёте отсутствует. Аудит не прошёл |

GitHub Actions для этих SHA, проверка реального APK, аудит Android, испытания на телефоне и выполнение в Google Colab не проводились. Это промежуточное состояние ветки. Статус релиза не присваивался.

## S2.1.3 · итог проверки и продолжение · 01.01.2027

Ветка feature/s2-1-structure. Проверен [код 392936e](https://github.com/tpebopfx/BatchConv-App/commit/392936e3a7316260653be4fca4ef984a353e50a8). S2.1.0…S2.1.3 завершены на Linux. Изменены batchconv/tools/{converter,encoder}, media/profile.py, formats.py, handoff.py, jobs/, storage/, compute/preparation.py, реестр инструментов, генератор и автономный блокнот, проверки в tests/ и scripts/ui_transitions.py. Исправлены KI-29…32. После коммита кода обновлены только документы, план и доказательства в docs/evidence/s21.

В чистой распаковке сверены 354 файла, 344 теста без ошибок и пропусков, 4 сценария Chromium, проверки JVM, работы без FFmpeg и нехватки ресурсов. Совпали 22 плана, 21 маршрут, 26 ответов, 512 конфигураций и 768 сценариев планирования. Проверены 67 сценариев размеров, 59 FPS, 4 нагрузочных видео, дополнительная калибровка размера, автономный блокнот и 6 тестов совместимости с S3. Аудит requirements.lock заблокирован KI-01. [Сводка](docs/evidence/s21/report.json).

## S2.1.3 · очередь, управление и выполнение · 01.01.2027

На основе 488e25f файл jobs.py преобразован в пакет jobs с manager, control, runner, pending и recovery. Обновлены scripts/ui_transitions.py, tests/{test_stabilization,test_tz3}.py, tests/providers/test_local_adapter.py и tests/contracts/test_{job_control,packaging}.py. Изменённые места подстановки соответствуют фактическим вызовам, проверки сохранены.

На Linux прошёл ruff check . и python -m pytest -q tests/providers/test_local_adapter.py tests/test_stabilization.py tests/test_tz3.py -k 'unregistered or legacy_module or operation_needs or posix or concurrent or control or cancel or pause or discard or corrupt or archive or recovery or restart or stop_timeout or shutdown or pass_attempts' (33). После уточнения имён импортов прошли 10 тестов управления, совместимости и упаковки. На более раннем чистом ZIP cc24412 прошли 325 тестов, все 4 прогона Chromium, 67 сценариев размеров, 59 сценариев FPS и 6 проверок S3, независимо от KI-01.

## S2.1.3 · восстановление владельца KI-32 · 01.01.2027

После 268482b изменены batchconv/jobs.py, tools/registry.py и tests/providers/test_local_adapter.py. В SQLite v2 задействованы существующие закрытые метаданные, старые строки читаются по операциям из реестра. Решение и результат отражены в DECISIONS.md и KNOWN_ISSUES.md.

При повторном открытии БД на 268482b тест для render получил converter вместо test_png. После исправления прошли 79 тестов командой python -m pytest -q tests/providers tests/contracts tests/test_database.py tests/test_jobs.py и ruff check . Проверены отключённый модуль, неизвестная операция, ошибочный ID и неоднозначность.

## S2.1.3 · файлы и архивы · 01.01.2027

После исправлений 4726228 добавлены batchconv/storage/{files,errors,results,archives}.py, изменены jobs.py, compute/preparation.py, tests/contracts/test_storage.py и архитектурные документы. Операции с файлами вынесены из менеджера. Контракт вызовов JobManager и схема SQLite сохранены.

Linux. Повторён набор KI-29…31 и регрессии хранения из предыдущей записи, 38 прошли. Отдельно 4/4 python -m pytest -q tests/contracts/test_storage.py, ruff check . и python -m scripts.pressure_check прошли, включая ENOSPC, ограничение памяти и сохранность оригинала. На cc24412 завершены 67 запусков геометрии и 236775 расчётных комбинаций.

## S2.1.3 · подготовка хранилища, KI-29…31 · 01.01.2027

На cc24412 с новыми тестами выявлены две общие ошибки HTTP 500 и исключение TypeError. В batchconv/jobs.py проверка пути отклоняет нетекстовое значение, выбор файлов ZIP повторно проверяет обычный файл и возвращает прежние коды ошибок. Добавлены четыре случая в tests/test_stabilization.py, обновлены KNOWN_ISSUES.md и CHANGELOG.md.

На Linux до правок pytest -k 'archive_selection or archive_preflight or malformed_result' дал 3 сбоя из 4. Сценарий нехватки памяти уже обслуживался обработчиком API. После исправлений ruff check . и python -m pytest -q tests/test_stabilization.py tests/test_jobs.py tests/test_database.py tests/test_tz3.py -k 'stabilization or jobs or database or archive or retention or clear or storage' прошли (38, остальные 86 вне выборки). Проверены повтор, очистка и сохранность файла с ошибочным путём. Аудит requirements.lock на cc24412 заблокирован только KI-01.

## S2.1.2 · структура энкодера · 01.01.2027

Предыдущий коммит be123db. В batchconv/tools/encoder выделены analysis, planning и execution. Обновлены batchconv/encoder.py, scripts/generate.py, блокнот Colab, tests/contracts/test_{encoder_structure,packaging}.py, docs/evidence/s21 и архитектурные документы.

Linux. Прошли ruff check ., python scripts/generate.py, python -m pytest -q tests/contracts tests/test_encoder.py tests/test_fps.py tests/test_unusual_dimensions.py tests/test_colab_worker.py tests/test_media_verification.py (138) и 6 новых проверок test_encoder_structure.py отдельно. Автономные ячейки без сети проверены повторно. Отпечатки 512 конфигураций, 768 сценариев энкодера и 22 контрольных планов совпали с 1d51015 по [инструкции](docs/S2_1.md).

## S2.1.2 · семейства конвертера · 01.01.2027

Исходный коммит d194106. В tools/converter появились пакеты audio и video, правила выбора выходов ffmpeg_profiles.py и собственные входы image/formats.py. Общее описание вынесено в media/profile.py с прежними импортами через formats.py. Обновлены scripts/generate.py, блокнот, тесты упаковки и границ профилей.

Linux. После исправления порядка импортов прошли ruff check . и python -m pytest -q tests/contracts tests/providers tests/test_converters.py tests/test_formats.py tests/test_image_profile_matrix.py tests/test_colab_worker.py (80). Затем 7/7 test_profile_boundaries.py с дополнительным тестом импортов и порядка. С базой совпали 22 плана и 512 наборов возможностей.

## S2.1.1 · независимый каталог · 01.01.2027

База 1190306 из feature/execution-foundation. Изменены batchconv/formats.py, handoff.py, tools/converter/{module,profiles,audio,video,image/formats}.py, tools/encoder/manifest.py, scripts/generate.py, блокнот, tests/contracts/test_{packaging,profile_boundaries}.py, архитектура и решения. План S2.1.1 подтверждён на Linux.

На исходной версии 4 из 5 новых сценариев не прошли, в том числе два из-за отсутствия нового каталога. После python scripts/generate.py прошли 75 тестов командой python -m pytest -q tests/contracts tests/providers tests/test_formats.py tests/test_image_profile_matrix.py tests/test_colab_worker.py. Добавочный тест сначала ожидал только MP3. При наличии MOV и AAC база корректно поддерживает и M4A. После исправления ожидания файл test_profile_boundaries.py прошёл 6/6. Совпали все 22 плана и публичные данные 512 синтетических конфигураций кодеков на основе seed 20270101. Ruff, scripts.no_media_check и автономный запуск трёх ячеек без сети успешны, подмена имени отклонена.

## S2.1.0 · план и исходный снимок · 31.12.2026

Снимок 1d51015 в feature/execution-foundation. Исполняемый код a72169e. В ROADMAP.md, docs/S2_1.md, docs/MIGRATION.md, REQUIREMENTS_TRACKER.md и AGENTS.md сохранён план S2.1 и порядок возврата. В этой точке код приложения не менялся.

Команда git archive --format=zip --prefix=BatchConv-App/ 1d51015 воспроизвела SHA-256 c7986f7122745c15d85d06b003b8c691781047e029c6accbe69bf0caddd4217d. Все 321 файла сверены с Git. На чистой распаковке python -m pytest -q tests/contracts tests/providers tests/test_formats.py tests/test_image_profile_matrix.py прошёл 54/54. PYTHONPATH=. python scripts/check_media_plans.py и PYTHONPATH=. python docs/evidence/providers_s0/measure.py подтвердили 22 плана, 21 маршрут, 26 ответов и выходные суммы снимка стабилизации. Обе матрицы проверены.

## Итог GitHub Actions №22 · S2 · 31.12.2026

Проверен код a72169e4d8d209e6cd9f5ad8ee737bdc1187c5f0, проверка записана в документации после 7b2ad04. [Запуск №22](https://github.com/tpebopfx/BatchConv-App/actions/runs/53024078956) завершился failure. [Этапы и аудиты](docs/evidence/foundation/actions-22.json), [JUnit](docs/evidence/foundation/actions-22.xml), [SBOM](docs/evidence/foundation/components-22.cdx.json). Изменены только отчёты и реестр KI-01.

Минимальная среда и тесты прошли, 312/312 без пропусков. Шаги buildozer -v android debug и bash scripts/verify_android.sh debug успешны. SHA-256 диагностического APK из отчёта 7abb46425e6cfbb2ecee9190de847d99ade752012283ef8fcb54f19f1398db34. Разрешение INTERNET, 153 компонента SBOM. Группы предупреждений LAME, Kivy и Gradle совпадают с №21. Аудиты 8 зависимостей ПК и 17 в APK завершились только с CVE-2026-137940 для Pillow 13.0.0 без исправленной версии. Загрузка APK пропущена.

## Проверка стабилизации S2 · a72169e · 31.12.2026

Код a72169e4d8d209e6cd9f5ad8ee737bdc1187c5f0. В [отчёте](docs/STABILIZATION_S2.md) и [данных](docs/evidence/foundation/stabilization.json) приведены проверка KI-20…28 и дополнительный опыт с остановкой занятого исполнителя. Обновлены KNOWN_ISSUES, REQUIREMENTS_TRACKER, docs/ACCEPTANCE, REMOTE_QA, MIGRATION, ARCHITECTURE, DECISIONS, CHANGELOG и ROADMAP. В основной матрице подтверждён 81 из 112 сценариев на ПК. В дополнении 34 из 120.

На Linux из чистого ZIP все 316 файлов совпали с Git. pytest прошёл 312/312 за 243,53 с, без пропусков. Те же 312 имён тестов в [Actions №22](https://github.com/tpebopfx/BatchConv-App/actions/runs/53024078956). Пройдены JVM, 4 сценария Chromium, 67 геометрий, 59 проверок FPS, 4 нагрузочных опыта. Аудит зависимостей ПК блокирует KI-01.

**Как повторить на Linux.** Снимок получен командой `git archive --format=zip --prefix=BatchConv-App/ a72169e`, SHA-256 `60f061f04e401cbf34183a51254a58d53f705080a3122fa237f732fc4a87c666`. Из распаковки выполнены следующие проверки.

- `python -m pip check`, `python -m compileall -q batchconv main.py colab scripts recipes`, `ruff check .`, `node --check ui/app.js`, `python scripts/check_progress.py`, `python docs/evidence/providers_s0/check_matrix.py`, `python scripts/generate.py` с повторным сравнением SHA-256 UI, блокнота и схем. Ошибок нет.
- `bash scripts/test_transfers.sh`, `python -m scripts.no_media_check` в отдельной среде без FFmpeg, `python -m scripts.pressure_check` с ENOSPC и ограничением адресного пространства. Пройдены. `bandit -r batchconv main.py colab -ll` без замечаний этого уровня.
- `python -m pytest -q --junitxml=tests.xml` и модули scripts.ui_check, scripts.ui_transitions, scripts.ui_addendum, scripts.ui_fps в Chromium. Полные списки тестов в JUnit локально и в Actions сверены с учётом параметров.
- `PYTHONPATH=. python scripts/check_media_plans.py` и `PYTHONPATH=. python docs/evidence/providers_s0/measure.py`. С 0726232 совпали 22 плана, 21 маршрут, 26 ответов и контрольные суммы выходных данных. Скорость при одновременной нагрузке не сравнивалась.
- `python -m scripts.check_geometry` проверил 236 775 комбинаций и 67 сценариев с медиа. В 61 выполнено кодирование, в двух сохранён исходный размер и четыре неприемлемых сочетания отклонены. `python -m scripts.check_fps` прошёл 59 случаев. `python -m scripts.stress_encoder` прошёл получасовой VFR с 17 280 кадрами, два прохода Full HD, UHD и портретное видео. Максимальное отклонение меток в этих четырёх опытах равно 0 мкс.
- Отдельно повторены 25 наблюдений исходного комплекта на этом же ZIP. При проверке SQLITE_FULL перехват перенесён с delete_job на пакетный delete_jobs. Подробности и ограничения в [отчёте](docs/STABILIZATION_S2.md).


## Дополнительная стабилизация · остановка с тайм-аутом · 31.12.2026

Проверен 2c23db2. В batchconv/jobs.py ожидание занятого потока отделено от завершения ожидающих заданий. Добавлены два сценария tests/test_stabilization.py. На 2c23db2 один из них обнаружил оставшееся задание и удержание копии после close(timeout=0).

После исправления python -m pytest -q tests/test_stabilization.py прошёл 20/20. Проверены занятый исполнитель, отмена в промежутке между get и запуском, FIFO оставшихся задач, счётчик завершения, запись app_closed и очистка отложенного импорта. ruff check . прошёл.

## KI-26…28 · передача Colab · 31.12.2026

Проверен d77047c. Изменены batchconv/api.py, jobs.py, handoff.py, tools/encoder/manifest.py, colab/encoder_worker.py, блокнот, colab/README.md, ui/app.js, messages.json, scripts/ui_check.py и tests/test_tz3.py. Смена выбора убирает устаревшую пару. Частичный нативный повтор явно помечен и сохраняет прежние байты. Для v1/v2 требуется точное имя до 180 символов и 255 байт UTF-8.

До правки упали пять из шести новых проверок имён. После python scripts/generate.py прошли 28 выбранных тестов pytest по manifest, colab, portable, v2, handoff и notebook. Два прогона python -m scripts.ui_check успешны, второй включает запоздалый ответ при смене языка. Проверены два направления частичного сохранения через модель моста.

## KI-22…25 · жизненный цикл очереди · 31.12.2026

Проверен f470faf. В batchconv/jobs.py, compute/base.py, compute/local.py, services/jobs.py, requests.py и api.py добавлены удержание копии на каждое задание, снятие ожидающего элемента при отмене, 410 job_removed после очистки и 503 app_closed при остановке. В tests/test_stabilization.py добавлены регрессии с барьерами потоков.

На базе шесть новых сценариев воспроизводили ошибки. python -m pytest -q tests/test_stabilization.py tests/test_jobs.py tests/test_api.py прошёл 34/34. Отдельно проверен реальный FFmpeg на паузе. После отмены 20 ожидающих заданий новая попытка сразу принята с 202 и завершена один раз. Набор jobs, tz3 и первых девяти регрессий завершился с 101/101.

## KI-20 и KI-21 · целостность и очистка · 31.12.2026

База e035247. В batchconv/jobs.py, api.py и database.py добавлены SHA-256 кандидата, общая проверка выдачи и временное перемещение приватных результатов до фиксации одной транзакции SQLite. После сбоя наличие строки определяет восстановление. Старые результаты без суммы проверяются по размеру. AGENTS.md отражает разрешение на S3.

До правки 8 из первых 9 проверок падали. После правки python -m pytest tests/test_stabilization.py -q прошёл 11/11, включая SQLITE_FULL на второй строке, перезапуск с обеих сторон COMMIT, отказ переименования, повтор удаления и изменение файла во время ZIP.

## Проверка на пропущенные ошибки

**Проверка перед S3 · 31.12.2026.** Проверенный снимок `51422a34ece383257d66eefda0e2b82b1d2cbb2f` ветки `feature/execution-foundation`, код `5fd8796`. Сверены [результаты сравнения](docs/evidence/foundation/pre-s3.json) с базой `0726232`. Изменены только HANDOFF, DEVELOPMENT_STATUS, TEST_REPORT, KNOWN_ISSUES, REQUIREMENTS_TRACKER, docs/ACCEPTANCE, docs/REMOTE_QA и [отчёт проверки](docs/PRE_S3_REVIEW.md) с наблюдениями. Код и сборка остались прежними. S3 не начат.

Штатная регрессия в чистом архиве прошла, 286 тестов и четыре сценария Chromium. Дополнительные проверки выявили [KI-20…28](KNOWN_ISSUES.md). До повторной проверки зачтены 80 из 112 исходных сценариев и 30 из 120 дополнительных. Для строк S1–S2 подтверждено 28 из 37. Пересмотрены QA-056, LOCAL-007, LOCAL-009, LOCAL-011 и COL-003. Аудит блокирует KI-01. Физические Android и Windows, а также Google Colab в официальной сессии не проверены.

- В Linux с Python 3.14.10 и FFmpeg 7.1.5 сверены оба архива из предыдущей передачи и 313 файлов проекта с Git. Команды регрессии совпадают с таблицей S2 ниже. Повтор `python -m pytest -q` занял 193,07 с. Все 286 идентификаторов совпали с JUnit №21. Также прошли четыре сценария Chromium, JVM, режим без FFmpeg, pressure_check, Bandit, Ruff, генерация и проверка JavaScript.
- `python -m pip index versions --no-cache-dir Pillow` вернул 13.0.0. `python -m scripts.check_audit --run` завершился с кодом 1. В отчёте CVE-2026-137940. Проверки не ослаблены. Повторной сборки APK не было.
- Комплект `BatchConv-pre-S3-review-51422a3.zip`, SHA-256 `3e63ced7729bb83dd521b8102ca3d3ed289f596ee2b92b15d3774777bfb225b6`. Из его каталога команда `bash run.sh /path/to/BatchConv-App` выполнена по отдельности для 51422a3 и 0726232. На проверяемом снимке 25 наблюдений, на базе 22, включая контрольные случаи. Все общие наблюдения совпали. Это диагностика, успешный запуск скрипта означает завершение эксперимента. Обнаруженные ошибки перечислены в [отчёте](docs/PRE_S3_REVIEW.md).
- Приостановка реального процесса FFmpeg, отмена 20 заданий и повтор проверены отдельно от задержки тестового обработчика. SQLITE_FULL вызван ограничением страниц временной WAL-базы. Блокнот и Chromium проверялись локально, файлы в Google не передавались. Рабочие каталоги и реальные данные владельца не использовались.
- Следующий шаг после решения владельца — исправления и повтор новых сценариев до подключения очереди к прототипу. Счётчики в старых записях ниже относятся к прежнему объёму проверок.

## S2 · итог проверки ветки исполнителей · 31.12.2026

Ветка `feature/execution-foundation`. Проверен код `5fd8796fe2dd95f1959e67c464fe43b9acc6a8f0`. После него изменялись только документы и доказательства проверок. База `0726232`, разделение инструментов `9189c6e`, перенос запуска `80f8f87`. Основная ветка и `feature/tz3` не менялись.

[Actions №21](https://github.com/tpebopfx/BatchConv-App/actions/runs/52966114142) завершены с ошибкой двух аудитов из-за KI-01. Локально и на GitHub одинаковые 286 тестов без пропусков, пройдены четыре сценария Chromium и JVM. Сборка и статическая инспекция ARM64 успешны. Выдача APK пропущена. Физический Android, настоящая Windows и сессия Google Colab не проверены. Стабильного выпуска нет.

[Локальный протокол с медианами и методикой](docs/evidence/foundation/README.md) · [результаты API](docs/evidence/foundation/local.json) · [дополнительные проверки](docs/evidence/foundation/additional.json) · [медиа](docs/evidence/foundation/media.json) · [сводка GitHub](docs/evidence/foundation/actions-21.json) · [JUnit](docs/evidence/foundation/actions-21.xml) · [SBOM](docs/evidence/foundation/components-21.cdx.json).

### Команды и результаты

Чистая распаковка git archive на Linux x86_64. Перед выполнением сверены по байтам все 305 отслеживаемых файлов коммита кода. Версии Python 3.14.10, FFmpeg 7.1.5 и Chromium 156.0.8078.79.

| Проверка | Фактический результат |
| --- | --- |
| `python -m pip check`, `python -m compileall -q batchconv main.py colab scripts recipes`, `ruff check .`, `node --check ui/app.js` | Пройдены |
| `python scripts/generate.py` | SHA-256 JS, JSON, обеих схем и блокнота совпали до и после |
| `bash scripts/test_transfers.sh`, `python -m scripts.no_media_check` в отдельной минимальной среде, `python -m scripts.pressure_check` | JVM, изображения без FFmpeg, ограничение адресного пространства, реальный ENOSPC и неизменность исходника подтверждены |
| `bandit -r batchconv main.py colab -ll -f json`, `python -m pytest -q --junitxml=tests.xml` | 0 замечаний на заданном уровне, 286/286 за 212,96 с. На GitHub совпал набор идентификаторов тестов |
| `python -m scripts.ui_check`, `python -m scripts.ui_transitions`, `python -m scripts.ui_addendum`, `python -m scripts.ui_fps` | RU/EN, темы, меню, лицензии, история, два прохода, отмена, ZIP, точные FPS и устаревшие ответы прошли в Chromium. Android-мост имитировался |
| `PYTHONPATH=. python docs/evidence/providers_s0/measure.py`, `options_probe.py` из той же папки, `PYTHONPATH=. python scripts/check_media_plans.py` | 21 маршрут, 26 ответов, 30 вариантов параметров и 22 [плана](docs/evidence/foundation/plans.json) без изменения. Сравнение с базой 0726232 и промежуточным S1 |
| `python -m scripts.check_geometry` и `python -m scripts.check_fps` | 236 775 комбинаций расчёта, 67 реальных сценариев геометрии и 59 FPS. Таблицы результатов совпали с прежними. В том числе 1306×734, 28,77, 28,77123 и VFR |
| `python -m scripts.stress_encoder` | Все 4 сценария пройдены, в том числе 17 280 кадров VFR за 30 минут медиа, 4K и портретное видео. Максимальная разница PTS 0 мкс. В двухпроходном тесте отклонение −8,21%, предупреждение проверено, см. KI-10 |
| `python -m scripts.check_audit --run` | Код выхода 1. Pillow 13.0.0, CVE-2026-137940. В отчётах GitHub проверены 8 зависимостей на ПК и 17 в APK, исправленных версий в ответах нет |
| `python scripts/check_progress.py` и `python docs/evidence/providers_s0/check_matrix.py` с исходным TXT | Согласованы 34 задачи, 112 сценариев, 6 планов P2 и все 120 ID и приоритетов дополнения |

Дополнительный комплект `BatchConv-S2-checks-5fd8796.zip` имеет SHA-256 `637b6bdcdbfb49466662e2f4023f9adec6aafbf2000c9d15a486db9eeb1e092e`. Выполнены `bash run.sh CURRENT_ROOT` и из распакованного комплекта `bash run.sh CURRENT_ROOT BASELINE_ROOT`. Проверены EXIF, все 12 профилей, хеши пакетов и кадров, SQLITE_FULL, 16 конкурентных отправок, 500 МиБ, сохранность внешнего файла, v1 и v2, системные вызовы через strace и повторные измерения старта. В первом запуске вспомогательное имя inspect.py затенило стандартную библиотеку. Скрипт разбора отчётов переименован, проверки выполнены заново. Содержимое APK, исходники приложения и тестовые пороги для этого не менялись.

### Проверка Android

В [журнале сборки](https://github.com/tpebopfx/BatchConv-App/actions/runs/52966114142/job/163991788974) подтверждены 51 модуль BatchConv, 57 файлов лицензий, индекс и единственное разрешение INTERNET. [Группы предупреждений](docs/BUILD_WARNINGS.md) остались прежними. Проверены SHA-256 и CRC загруженных отчётов, соответствие head_sha и состав 153 компонентов. В двух ELF изменились хеши относительно №20. Скачиваемого APK из этого запуска нет. Сборка не подтверждает запуск на физическом устройстве. Устройства, подпись, распространение и испытания в Google остаются отдельными условиями.

## Хронология проверок

## S2 · регрессия на чистом архиве · 31.12.2026

Код `5fd8796fe2dd95f1959e67c464fe43b9acc6a8f0`, ветка `feature/execution-foundation`, [Actions №21](https://github.com/tpebopfx/BatchConv-App/actions/runs/52966114142). Локальная полная проверка прошла. На момент записи GitHub завершил тесты и минимальную среду, аудит ПК вернул ошибку, сборка Android ещё выполняется. В этом коммите обновлены ARCHITECTURE, CHANGELOG, DECISIONS, README, ROADMAP и docs/{TECHNICAL_SPEC,EXECUTION_PROVIDERS,MIGRATION,QA}.

Сверены все 305 записей git archive. В чистой копии прошли 286 проверок `python -m pytest -q`, четыре сценария Chromium, JVM, статические проверки, повторная генерация и минимальная среда. 21 маршрут, 26 ответов и 22 плана совпали с 0726232. В двух изолированных WAL-базах ограничение max_page_count вызвало реальный SQLITE_FULL при приёме и завершении. Приватные копии сохранены, откат, проверка целостности и повтор успешны. Прогон автономного блокнота в изолированной среде прошёл без соединения с Google.

## S2b · локальный исполнитель и ручная передача · WIP · 31.12.2026

Рабочая ветка `feature/execution-foundation`. Полная проверка S1 на 9189c6e с блокировкой KI-01, целевая проверка S2a на 80f8f87. Изменены api.py, services/jobs.py, compute, core/models.py, jobs.py, tools и tests/providers. Через JobService подключены локальный план, подготовка v1/v2, временное владение импортом, управление, статусы и получение проверенного результата. Схема БД, UI, URL, настройки и сетевые разрешения сохранены.

В черновике прошли 145 проверок API, очереди, контракта, интерфейса и ТЗ. При доработке отдельно обнаружены несогласованность старого конструктора без FFmpeg и неверное ожидание ETA в новом тесте. Исправлены определение доступности без инвентаря и ожидание нулевого ETA по завершении. Повтор `python -m pytest -q tests/providers tests/contracts tests/test_frontend_security.py tests/test_api.py` прошёл, 59 из 59. Ruff и `python -m scripts.no_media_check` в минимальной среде прошли. Подмена файла до, после постановки и во время обработки отклонена. Ветвь Windows проверена имитацией.

## S2a · запуск медиазадания · WIP · 31.12.2026

Последний код с полной проверкой — `9189c6e`, Actions №20 завершены с KI-01. Изменён только `batchconv/jobs.py` и журнал. Внутри того же JobManager объект _MediaRun даёт модулю доступ к запуску и проверке. Профиль фиксируется при постановке в очередь. Реестр выбирает модуль до записи задания. Путь результата изображения проверяется до открытия. Время для обоих движков исключает паузы. Владелец блокировок, двухпроходные команды, проверка медиа, очистка и атомарная публикация остались прежними.

`ruff check batchconv/jobs.py` и `PYTHONPATH=. python scripts/check_media_plans.py` прошли. Все 22 набора команд и метаданных совпали с 0726232. Команда `python -m pytest -q tests/test_jobs.py tests/test_tz3.py -k 'jobs or control_first_pass or low_space_after_first_pass or pass_stats or cancel_boundary or substituted_valid_video'` — 17 успешно, 75 вне фильтра.

## S1 · проверен снимок 9189c6e · 31.12.2026

Ветка `feature/execution-foundation`, код `9189c6e9f4aa2b1ceb6c6f00a05179b7127eb68e`. Получен результат [Actions №20](https://github.com/tpebopfx/BatchConv-App/actions/runs/52921424401). В этом коммите добавлены только документы и очищенные [результаты](docs/evidence/foundation/actions-20.json), [JUnit](docs/evidence/foundation/actions-20.xml) и [SBOM](docs/evidence/foundation/components-20.cdx.json).

На чистом ZIP Linux прошли 270 тестов pytest, четыре сценария Chromium, JVM, pressure_check, no_media_check, Bandit, Ruff, генерация и проверка JS. Скрипты `docs/evidence/providers_s0/measure.py` и `scripts/check_media_plans.py` с `PYTHONPATH=.` подтвердили идентичность 21 маршрута, 26 ответов, результата синтетического видео и 22 планов относительно 0726232. GitHub подтвердил все 270 случаев. ARM64 собран и статически проверен, 47 модулей BatchConv и 57 файлов лицензий, только INTERNET. Состав 153 компонентов и группы предупреждений как в №19, отличаются хеши libpython3.14.so и libcrypto.so. В обоих аудитах единственное замечание — Pillow 13.0.0, CVE-2026-137940. Workflow завершён ошибкой, выдача APK пропущена. Устройство и живая сессия Google не проверялись.

## S1 · разделение медиакода · WIP · 31.12.2026

Ветка feature/execution-foundation. До переноса сохранён снимок 4738804, SHA-256 tar 37246bfa5b6c4dc2c2bbf307aa0ad214cc6094979314a91278414535c7b56c70. Изменены batchconv/encoder.py, converters.py, formats.py, новые файлы media, tools/converter, tools/encoder, генератор, блокнот, проверка APK и tests/contracts. Старые импорты сохранены. Изменений маршрутов, интерфейса и БД нет.

Полная базовая регрессия на 0726232 прошла на Linux, 241 из 241, четыре сценария Chromium, JVM, без FFmpeg, нехватка ресурсов, Bandit и повторная генерация. Блокировка KI-01 остаётся. После переноса прошли 44 целевых теста и 29 проверок в tests/contracts с пересечением наборов. В первом варианте тест упаковки искал схему в корне, исправлен путь colab. Проверены все ячейки блокнота локально с тестовым интерфейсом загрузки, семь отказов, v1 MP4 и два пакета v2. `PYTHONPATH=. python scripts/check_media_plans.py` на исходной и новой версии дал одинаковые 22 хеша. На старом дереве использовать путь к скрипту из новой версии.

## S1 · контракты · WIP · 31.12.2026

Ветка feature/execution-foundation от 072623262237fd1b8b48cdf87f801cd75f81f656. Последний ранее проверенный код e601a92. Снимок Git tar до правок имеет SHA-256 bcf4c39290db451db3261c501c4ba8a70278f8736bd8abe6515472e3cfd8abf0. Добавлены batchconv/core, tools, compute/registry.py, изменения compute/base.py, local.py и colab_handoff.py. Старые маршруты пока без изменений. Регламент в AGENTS.md обновлён.

Прошли ruff и `python -m pytest -q tests/contracts`, 27 из 27. На исходном снимке `python -m scripts.check_audit --run` блокирует только Pillow 13.0.0 (KI-01). Полный повтор исходных проверок продолжается.

## Этап C · регрессия 31.12.2026

| Код | Локальная проверка | Проверка GitHub |
| --- | --- | --- |
| `8435ff33771478807436eeac632b37c35a387eab` | [241 из 241](docs/evidence/stabilization/local-8435ff3.json) | [№18](https://github.com/tpebopfx/BatchConv-App/actions/runs/52901114669) · [JUnit](docs/evidence/stabilization/actions-18.xml) · [сводка](docs/evidence/stabilization/actions-18.json) · [компоненты](docs/evidence/stabilization/components-18.cdx.json) |
| `e601a92956c80471816e58b9ee655d7a1f98b75f` | [241 из 241](docs/evidence/stabilization/local-e601a92.json) | [№19](https://github.com/tpebopfx/BatchConv-App/actions/runs/52903696119) · [JUnit](docs/evidence/stabilization/actions-19.xml) · [сводка](docs/evidence/stabilization/actions-19.json) · [компоненты](docs/evidence/stabilization/components-19.cdx.json) |

Проверены CRC архивов исходного кода и байты всех 255 файлов каждого снимка по Git. В первом прогоне локальная регрессия шла на чистой выгрузке индекса до добавления заметок. Дополнительные опыты проводились на ZIP коммита. Для второго прогона использован чистый ZIP e601a92. Проверены `python -m pip check`, `python -m compileall -q batchconv main.py colab scripts recipes`, `ruff check .`, `node --check ui/app.js`, обе матрицы, воспроизводимость генерации, `bash scripts/test_transfers.sh`, `python -m scripts.no_media_check` с отдельным PATH без FFmpeg, `python -m scripts.pressure_check`, `bandit -r batchconv main.py colab -ll`, `python -m pytest -q`. Затем запущены модули scripts.ui_check, scripts.ui_transitions, scripts.ui_addendum и scripts.ui_fps с CHROMIUM=/usr/bin/chromium. Все перечисленные проверки прошли на обоих снимках. В GitHub для обоих SHA прошли установка и тесты, совпали имена 241 теста без пропусков, в том числе шести новых. Bandit не выявил проблем уровня medium и выше.

В №18 и №19 прошли сборка и инспекция APK. Скачаны отчёты checks, audit и android-dependencies. Сверены head_sha, SHA-256 и CRC, из копии JUnit удалены имя машины и метка времени. Проверены 57 лицензий, офлайн-индекс и единственное разрешение INTERNET. Оба аудита остановлены на Pillow 13.0.0 с CVE-2026-137940. Других находок среди 8 зависимостей ПК и 17 зависимостей APK нет. Оба запуска получили итог failure. Шаг загрузки APK пропущен. При проверке `python -m pip index versions Pillow` 31.12.2026 в 05:02 UTC последняя доступная версия 13.0.0. В обоих отчётах №19 массив fix_versions пуст. Уязвимость не исключалась из проверки. Физический Android и реальная сессия Google Colab не проверены.

## Этап C · размер результата и история · 31.12.2026

**KI-14.** Отдельно проверены восемь изолированных сборок libjpeg-turbo. Для двух библиотек воспроизведены все четыре SHA-256 из №17 и №18. [Команды, границы опыта и результаты](docs/BUILD_WARNINGS.md). Для всего APK воспроизводимость ещё не установлена.

**Калибровка QA-085 на 8435ff3.** Из архива коммита запущены `python -m scripts.target_check`, `python -m scripts.stress_encoder --case fullhd` и приведённый ниже пример с `scripts.target_check.measure` для 1280×720. Каждый раз использован исходник. Вычисление допуска в тесте опирается на целую часть от деления цели на 20. В рабочем коде модуль отклонения в байтах умножается на 20 и сравнивается с целью. Ровно ±5% допустимы.

| Материал | Цель, байт | Получено, байт | Отклонение | Предупреждение |
| --- | ---: | ---: | ---: | --- |
| Движение и звук, 120 с, быстрый | 25 000 000 | 24 347 939 | −2,61% | Нет |
| Тот же источник, сбалансированный | 25 000 000 | 24 341 577 | −2,63% | Нет |
| Шум, 8 с, быстрый | 25 000 000 | 20 731 563 | −17,07% | Да |
| Тот же шум, сбалансированный | 25 000 000 | 21 494 725 | −14,02% | Да |
| Full HD → 720p, 45 с | 12 000 000 | 11 014 741 | −8,21% | Да |

В сцене Full HD сохранены все 1 350 кадров. Наибольшая разница временных меток 0 мкс, разница длительности дорожек 13 мс. Размер в этом режиме приблизительный. Никакой повторной компрессии или искусственного дополнения файла нет.

**Проверка совместимости на 8435ff3.** `PYTHONPATH=. python docs/evidence/providers_s0/measure.py` подтвердил совпадение 21 маршрута и 26 ответов с S0, в пяти повторах совпал SHA-256 результата 1306×734 при 28,77 кадра/с. В отдельном временном каталоге запущены ячейки IPYNB с подставленным локальным интерфейсом загрузки и запретом сетевых обращений Python. Семь неверных документов отклонены до выбора медиа. Проверены MP4 с 2877/100 в v1, два порядка JPEG в v2 и сохранность обоих архивов. Официальная сессия Google не использовалась.

**Дополнительная проверка на e601a92.** Взяты 200 разных целей через `random.Random(18).sample(range(1000000, 1073741825), 200)`, первые и последние 20 допустимых размеров. Для каждой цели T проверены выходы T ± (⌊T/20⌋ + k) при k от −1 до 2 включительно. Эталон — `Fraction(abs(output - T), T) > Fraction(1, 20)`. Совпали 1 920 предупреждений или их отсутствий в Python и 3 840 результатов сравнения в Chromium с проверкой направления на RU и EN. Отдельно проверены 18 вариантов около 0 и ±0,01% для входа 120 000 000 байт. Эти измерения касаются расчётов и отображения, реальные кодирования указаны в таблице выше.

## Этап C · KI-19 · режим совместимости истории · 31.12.2026

Снимок 8435ff33771478807436eeac632b37c35a387eab до исправления, SHA-256 tar — 486fb5bc03e19c35536979ffbf6b8f20f0c93492d252ad1566064d3b9598c3e6. При наличии в отчёте только `size_reduction_percent = -49.52` карточка показывала только статус и размер файла. Это синтетическая запись для проверки §23.1. В обычном отчёте 1.3.0 обе величины в байтах уже есть.

После исправления `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check` прошёл. Через временную SQLite и локальный API проверены рост, уменьшение, равенство, строка вместо числа, противоречие старого процента и фактических байтов, нулевые размеры входа и выхода, отсутствие отчёта. RU и EN, светлая и тёмная темы, ширина 320 px. После чтения все восемь исходных отчётов в базе совпали. `ruff check .` и `node --check ui/app.js` прошли.

## Этап C · KI-18 · проверка границ · 31.12.2026

До изменений сохранён снимок d189c998a869a595caeda96a530cedfcd9ce777e. SHA-256 архива tar — d3d030ba4e71b4b827fd18036d84ba10a8ca37e390b192daeb6a1b708d556f66. На исходном коде шесть новых проверок pytest воспроизвели пропуск предупреждения. Chromium показал 1,23 КБ при изменении на 1 234 байта из 120 000 000.

- После исправления `python -m pytest -q tests/test_encoder.py tests/test_tz3.py -k 'target_warning or size_directions or target_size'` — 8 из 8. Пять целей, обе стороны допуска, ближайшие целые значения внутри и вне него, сохранность предупреждений, сравнение без цели.
- `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check` прошёл в Chromium. Проверены оба направления изменения размера, русская и английская локали, обе темы, недостоверные размеры и точные байты при изменении менее 0,01%.
- `ruff check .`, `node --check ui/app.js` и сверка SHA-256 блокнота после повторного `python scripts/generate.py` прошли.

## Этап C · завершение проверки KI-15…17 · 31.12.2026

Результаты относятся к `6856dc6edb682ebf8c7bd14892e4e90cd5ec6f1d` из feature/tz3. [Сводка локальных измерений](docs/evidence/stabilization/local-6856dc6.json) · [доказательства GitHub](docs/evidence/stabilization/actions-17.json) · [опись компонентов](docs/evidence/stabilization/components-17.cdx.json).

**Android CI №17.** Проверен head_sha [запуска](https://github.com/tpebopfx/BatchConv-App/actions/runs/52823158065) и скачаны три архива отчётов. SHA-256 совпали с данными API GitHub, CRC целы. Минимальная установка и этап тестов прошли. Сборка диагностического ARM64 APK и `bash scripts/verify_android.sh debug` прошли. Инспектор проверил 57 лицензионных файлов и офлайн-индекс. Единственное разрешение — INTERNET. Аудиты ПК (8 зависимостей) и APK (17) сообщили только CVE-2026-137940 в Pillow 13.0.0, список исправленных версий пуст. Общий результат failure. Публикация артефакта APK пропущена. Испытания на устройстве не проводились.

**Нагрузочный прогон из ZIP.** `python -m scripts.stress_encoder` прошёл все четыре сценария. Для всех H.264/AAC совпало число кадров, максимальное расхождение временных меток составило 0 мкс. Разница длительности дорожек указана для результата. Она сама по себе не измеряет рассинхронизацию содержания.

| Сценарий | Выход | Кадров | Разница длительности |
| --- | --- | ---: | ---: |
| 30 минут VFR | 320×180 | 17 280 | 83,33 мс |
| Full HD, 45 с, два прохода | 1280×720 | 1 350 | 13 мс |
| UHD, 6 с | 1920×1080 | 144 | 16 мс |
| Вертикальный VFR, 12 с | 480×854 | 288 | 43,33 мс |

Для Full HD получено 11 014 741 байт при цели 12 000 000. Отклонение −8,21% превышает ориентир ±5%. Предупреждение сработало. Это режим примерного размера. В отдельной пробе `build_comparison` на 25 000 000 байт обнаружен пропуск предупреждения на один байт за границей допуска. См. [KI-18](KNOWN_ISSUES.md).

## Этап C · KI-16 и KI-17 · 30.12.2026

Снимок `git archive --format=tar b2d6a5d1664df0ef1a7fdc371d772513965af7b3` до изменений — SHA-256 `0be382f54af06f7d1a480fb1dcea5f456d4419b24a3e24970a22ea64095db335`. Диагностика проводится на синтетических входах. Сеть для передачи медиа не используется.

- На прежнем коде пять тестов KI-16 воспроизвели неверные ответы, шестой для KI-17 подтвердил зависимость результата от порядка JPEG. На b4fcf2d для вариантов provider со списком и объектом воспроизведён HTTP 500, после исправления — JSON с invalid_provider и 415, как для неизвестной строки. Дубли ключей дают 400. Не запускаются задания после отказа.
- Промежуточная проверка поймала изменение кода ошибки для 0.0 с invalid_encoder_options на invalid_request. Оставили проверку конечных чисел конкретным полям, сохранили отказ для нечисловых значений и бесконечностей. При генерации Ruff обнаружил импорт в середине ячейки. Импорт перенесён в начало, блокнот пересобран.
- `python scripts/generate.py` и `ruff check .` прошли. `python -m pytest -q tests/test_api.py tests/test_colab_worker.py tests/test_tz3.py -k 'invalid_provider_never or ambiguous_or_excessive or json_request_limits or batch_json_rejects or provider_and_worker or options_errors or omitted_options or notebook_replay or manifest or v2 or api_ or v1_all_modes or job_documents'` — 27 прошли, 79 вне выборки. Проверены границы 64/256 КиБ, авторизация до чтения тела, обе схемы, пять режимов v1, неверные поля и типы, два порядка JPEG, отсутствие одного файла, содержимое ZIP. Исполнены ячейки блокнота с локальной имитацией загрузки.
### Полная проверка кода 6856dc6

**Проверенный SHA — `6856dc6edb682ebf8c7bd14892e4e90cd5ec6f1d`.** В рабочем снимке перед отправкой проверено побайтовое совпадение всех изменённых исходников и тестов с отправленной версией. После отправки в отдельном ZIP проверены SHA коммита, CRC, состав и значения всех 251 файла. Повторная генерация оставила блокнот и файлы интерфейса без изменений. Команды ниже выполнялись на Linux с Python 3.14.10, FFmpeg 7.1.5, JDK 17 и системным Chromium 156.

| Проверка | Результат |
| --- | --- |
| `python -m pytest -q --junitxml=tests.xml` | На ПК 235 из 235 за 260,93 с. В [GitHub Actions №17](https://github.com/tpebopfx/BatchConv-App/actions/runs/52823158065) те же 235 тестов без ошибок и пропусков. Наборы имён совпали. Сохранён [JUnit](docs/evidence/stabilization/actions-17.xml) без имени хоста и времени старта |
| `python -m pip check`, `python -m compileall -q batchconv main.py colab scripts recipes`, `ruff check .`, `node --check ui/app.js`, `python scripts/generate.py`, `bandit -r batchconv main.py colab -ll` | Все прошли. Повторный SHA-256 IPYNB — `190c8b2d40d58e622118c3be2a0486f699519fc21b01714e9f040959d6797592`. Контрольные суммы JSON-схем, словарей и JavaScript не изменились |
| `bash scripts/test_transfers.sh`, `python -m scripts.no_media_check` без FFmpeg и FFprobe, `python -m scripts.pressure_check` | JVM, конвертация PNG → JPEG без медиадвижка и обработка ограниченной памяти и ошибки записи ENOSPC прошли |
| `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check`, аналогично ui_transitions, ui_addendum и ui_fps | Прошли четыре сценария на ПК. Включены очередь, пауза, отмена, повтор, ручной экспорт, история, языки, темы, смена порта в имитации моста, необычная геометрия и точные FPS |
| `python scripts/check_progress.py` и `python docs/evidence/providers_s0/check_matrix.py` с TXT дополнения №4 | 34 задачи, 6 планов, 81 из 112 QA подтверждены в указанных средах. Проверены порядок, статусы и приоритеты 120 требований отдельной матрицы. Обновление доказательства QA-004 сначала выявило старую ссылку в ACCEPTANCE.md. Обе таблицы синхронизированы, перепроверены |
| `PYTHONPATH=. python docs/evidence/providers_s0/options_probe.py` и `PYTHONPATH=. python docs/evidence/providers_s0/measure.py` в распакованном ZIP | Снова совпали 30 результатов после KI-15. Совпали 21 маршрут и 26 контрольных ответов S0. Для пяти повторов 1306×734 → 1280×720 совпали SHA-256 видео, число кадров 58, обе дорожки и временные метки на 2877/100. Зафиксировано 0 сетевых событий Python. Из-за параллельных проверок время работы с S0 не сравнивалось |
| `python -m scripts.check_geometry` | Проверено 236 775 сочетаний для 33 825 размеров. Из 67 реальных случаев 61 перекодирован, 2 сохранили исходные размеры в строгих режимах, 2 входа со стороной 1 пиксель и 2 невозможных профиля корректно отклонены |
| `python -m scripts.check_fps` | 59 результатов на 18 вариантах входа. Все 54 режима сохранения темпа сохранили число кадров. Максимальная абсолютная ошибка метки — 500 мкс. Для 24, 25, 30, 50 и 60 FPS частота результата совпала с заданной |
| `python -m scripts.check_audit --run` | Отказ. Найдена только KI-01. Отчёт GitHub по восьми зависимостям ПК подтверждает тот же результат. Выпуск заблокирован |

### Совместимость Colab и пределы проверки

Из исходного ZIP 1.3.0 и снимка b4fcf2d в отдельных процессах получены по десять документов v1. Для каждого режима проверены обычные настройки и сочетание 720p, 30 FPS и отключённых метаданных. Для режима размера задан 1 000 000 байт. У трёх версий JSON с одинаковым входом совпал побайтно. Новый провайдер и обработчик приняли все документы. В этой пробе проверялись метаданные, без кодирования.

Дополнительно в отдельном интерпретаторе `python -I` вне исходников выполнены сами ячейки экспортированного IPYNB с локальной заменой только загрузки и скачивания Google. Вложенные файлы worker и json_input сверены с исходниками. Семь неверных документов отклонены до запроса медиа. У реального MP4 v1 сохранена частота 2877/100. В двух запусках v2 файлы JPEG одинакового содержания с разными расширениями поданы в обоих порядках. Проверены оба ZIP, распаковка и декодирование по два PNG 17×19, неизменность предыдущих выгрузок и отсутствие сетевых запросов Python. Официальная сессия Google и физический Android остаются открытыми.

## Этап C · KI-15 · 30.12.2026

Ветка `feature/tz3`. Исходный снимок `git archive --format=tar b4fcf2da2bad5e4106a503a3817500799197f983` имеет SHA-256 `18426c91ca335d2f8d07eae9bbc4877fe05a045b408879d7e329dfea36abbfce`. Базовые `python -m pip check`, `python scripts/check_progress.py` и `python docs/evidence/providers_s0/check_matrix.py` прошли.

- `PYTHONPATH=. python docs/evidence/providers_s0/options_probe.py` воспроизвела [все исходные ответы S0](docs/evidence/providers_s0/options.json). Красный тест зафиксировал вызов enqueue с неверным типом. После изменения [повтор 30 запросов](docs/evidence/stabilization/options.json) дал только пять ожидаемых изменений с 202 на 400. Два корректных локальных задания завершились.
- `python -m pytest -q tests/test_tz3.py -k 'options_errors or omitted_options or retry_identity or offline_image'` — 4 из 4. Дополнительно проверены 0.0 и true, отсутствие записи в истории и файлов результата, освобождение импорта, исправление с тем же ключом, повтор 202 без второй задачи и эквивалентность настроек по умолчанию.
- `python -m pip index versions Pillow` — последняя доступная 13.0.0. `python -m scripts.check_audit --run` завершился с кодом 1. Единственное срабатывание — CVE-2026-137940 для Pillow, список исправлений пуст. Аудит не отключён.
- На распакованном снимке с исправлением прошли `python -m compileall -q batchconv main.py colab scripts recipes`, `ruff check .`, `node --check ui/app.js`, обе матрицы (включая сверку с исходным TXT v4), `python scripts/generate.py` без изменения контрольных сумм, `bash scripts/test_transfers.sh`, `python -m scripts.no_media_check` в минимальном окружении без обоих движков, `python -m scripts.pressure_check`, `bandit -r batchconv main.py colab -ll`. В Bandit нет находок выбранных уровней.
- `python -m pytest -q --junitxml=tests.xml` — 226 из 226 за 217,19 с, без пропусков. `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check`, аналогично ui_transitions, ui_addendum и ui_fps — четыре прогона прошли. Это проверки ПК. Новая сборка и испытания на физическом устройстве в этот результат не входят.
- В отдельных пробах на синтетическом MP4 обнаружены [пограничные ошибки KI-16](KNOWN_ISSUES.md). Они относятся к разбору JSON, анализу импорта и проверке уже подготовленного документа.

## Этап A · повторная проверка исходного состояния · 30.12.2026

**Проверяемая база.** Ветка `feature/tz3`, ревизия `b953f4f095c024fbff5d864dfb4bd1cceffe02c7`. Последнее изменение приложения — `5bda275c816df79f99e138f8ed3b86c484836700`. Проверки выполнены в отдельном каталоге из `git archive --format=tar b953f4f` без рабочего дерева и локальных правок проекта. SHA-256 исходного TAR из 248 файлов — `8d28f4aa2d1f1c75d288d6eaf192ef7af190e6dae50ab737ac1b39ae94fe1abe`. Использовано существующее окружение Linux с Python 3.14.10, FFmpeg 7.1.5, JDK 17 и Chromium 156.

| Команда | Реальный результат на ПК |
| --- | --- |
| `python -m pip check` | Нет конфликтов установленных зависимостей. Эта команда не проверяет уязвимости |
| `python -m pytest -q --junitxml=../review.xml` | 224 из 224, 207,11 с. JUnit содержит ноль ошибок, отказов и пропусков |
| `bash scripts/test_transfers.sh` | Обе группы JVM прошли. Потоковая передача и разрешённые ссылки проверены вне Android |
| `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check` | RU/EN, обе темы, узкий экран, очередь, ZIP, два кодирования, ручная передача, история и имитация моста прошли |
| `CHROMIUM=/usr/bin/chromium python -m scripts.ui_transitions` | Прошли QA-051, 057, 058, 065, 101, 102, 105, включая паузу, отмену и выборочное включение в ZIP |
| `CHROMIUM=/usr/bin/chromium python -m scripts.ui_addendum` | Прошли нестандартные размеры и ориентация, приветствие, 46 карточек лицензий и восстановление предпочтения с имитацией моста при смене порта |
| `CHROMIUM=/usr/bin/chromium python -m scripts.ui_fps` | Прошли точные дроби в очереди, энкодере и истории, сброс, устаревшие и ошибочные результаты анализа |
| `python scripts/check_progress.py` и `python docs/evidence/providers_s0/check_matrix.py` | Подтверждена структура 34 задач, 112 QA, 6 планов P2 и 120 строк дополнения №4. Подтверждён 81 сценарий из 112. Проверка структуры не выполняет сами сценарии |

**Точечная проверка для [отчёта](docs/FUTURE_FEATURES.md).** В интерпретаторе Python на снимке реестр вернул 12 профилей. У MediaCodec указан статус `not_integrated_in_this_build`. Проверены пять значений режима из ui/index.html через `validate_encoder_options` с параметрами по умолчанию и целью 1 000 000 байт для режима размера. Все приняты. Вызовы валидатора и `build_encoder_profile` с `encoder_advanced` дали `invalid_encoder_job_type`. Произвольный `crf` для режима качества дал `invalid_encoder_options`, логическое значение цели — `invalid_target_size`. Это ожидаемые отказы текущего контракта.

**Проверка документов.** Сверены 15 заголовков исходного каталога, 30 уникальных строк F01…F30 и распределение 9 / 13 / 8. В изменениях только восемь файлов Markdown. На копии исходного TAR прошли `git apply --check`, применение патча, побайтовая сверка 249 проектных файлов и повтор обеих проверок матриц. Команда `git diff --cached --check` не обнаружила ошибок.

**Ограничения.** Новые функции только описаны. Их будущие проверки перечислены в отчёте. На этапе A сборка APK, повтор аудита безопасности, запуск Android CI, испытания на физическом устройстве и работа в официальной сессии Colab не проводились. Результат №16 ниже относится к другому SHA. [KI-01 и KI-15](KNOWN_ISSUES.md) остаются открытыми.

## S0 · исходное состояние для дополнения №4 · 30.12.2026

Снимок и head_sha [Actions №16](https://github.com/tpebopfx/BatchConv-App/actions/runs/52776815866) — `db0c84c4b7f265cf1124be87dedb20b2d82fcdea`. Код приложения с `5bda275c816df79f99e138f8ed3b86c484836700` не изменялся. [Архив и план](docs/MIGRATION.md) · [опись](docs/evidence/providers_s0/inventory.json) · [120 проверок](docs/REMOTE_QA.md).

### GitHub Actions №16 · итог failure

Команда `gh workflow run build-android.yml --ref feature/tz3` проверила db0c84c. Через API сверены head_sha, шаги и контрольные суммы всех трёх архивов. [Краткий журнал без данных runner](docs/evidence/providers_s0/actions-16.json) содержит SHA-256 архивов checks, audit, android-dependencies и исходных отчётов до очистки JUnit. Компиляция и статический контроль прошли. Выпуск заблокирован.

- [Минимальная установка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52776815866/job/163355326310) и [контроль качества](https://github.com/tpebopfx/BatchConv-App/actions/runs/52776815866/job/163355326865) успешны. Совпали все 224 имени тестов с параметрами в двух JUnit.
- [Сборка и проверка ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52776815866/job/163357868841) завершили пять проверок, включая ZIP, подпись debug, манифест и выравнивание ELF. SDK 24/36, versionCode 102410400, allowBackup=false, 57 лицензионных файлов и индекс. Хеш APK из [SBOM](docs/evidence/providers_s0/components.cdx.json) — `3692e0727abc438535b9feb548c0621e338d9597ae1bb8fb9ec73d52916650a0`. APK не выдан, его собственные байты локально не проверялись. См. [предупреждения](docs/BUILD_WARNINGS.md) и [сравнение компонентов](docs/LICENSE_REVIEW.md).
- [Аудит ПК](https://github.com/tpebopfx/BatchConv-App/actions/runs/52776815866/job/163355326934) проверил 8 пакетов, аудит в сборке Android — 17. Оба нашли только Pillow 13.0.0, CVE-2026-137940, список исправлений пуст. Отчёты побайтно совпадают с ранее сохранёнными [desktop](docs/evidence/actions-15/desktop-audit.json) и [Android](docs/evidence/actions-15/android-audit.json). Шаг выдачи APK пропущен.

Документы и измерители сохранены промежуточным коммитом `ed37d244ef9881a04e6eb03af741ee1c96011d9d`. В его чистом ZIP повторно выполнены Ruff, обе проверки прогресса, генерация и обе пробы S0. [Повтор](docs/evidence/providers_s0/repeat.json) совпал с исходным по API, SHA-256 входов и выходов, геометрии и временным меткам. Таблица всех 30 случаев options совпала побайтно. Медианы старта и PNG → JPEG изменились до 1309,18 и 73,82 мс. Сверены все 234 пути исходного снимка. Из них менялись только документы. При неизменном коде и диапазоне скорости в исходных измерениях по двум сериям нельзя приписать разброс архитектуре. В будущей проверке LOCAL-015 чередовать серии на одинаково загруженной машине. CI №16 не проверял ed37d24 или последующие документы.

### Чистая распаковка и регрессия

Сверены обе копии архива владельца и основного ТЗ. Сохранены отдельно. До правок выполнены git status -sb, branch --show-current, log -5, diff, diff --cached, remote, ls-remote, ls-files, archive. Клон полный, рабочая копия чистая. Проверены CRC и комментарий ZIP, совпадение 234 путей и байтов с Git. Повторная сверка всех исходных SHA-256 после генерации и тестов успешна. По AST разобраны 41 Python-файл приложения и инструментов, 16 модулей тестов, 117 функций до параметризации. Отдельно проверены два теста JVM и три workflow.

Linux x86-64, Debian 13, лимит 4 CPU, 32 ГиБ. Локально использованы уже установленные окружения Python 3.14.10, Flask 3.1.3, Pillow 13.0.0, jsonschema 4.26.0, pytest 9.2.0, FFmpeg и FFprobe 7.1.5, JDK 17.0.21.1, Node 24.22.3, Chromium 156.0.8078.79 и Playwright 1.66.1. Чистая установка зависимостей проверяется отдельно на GitHub. Команды ниже выполнялись из распакованного дерева с выводом отчётов вне него.

| Команда или группа | Результат |
| --- | --- |
| python -m pip check, python -m compileall -q batchconv main.py colab scripts recipes | Успех. Отдельно python -m scripts.no_media_check в минимальном окружении с PATH только для Python, без FFmpeg и FFprobe. PNG → JPEG 47×53, профили аудио и видео отсутствуют |
| ruff check ., node --check ui/app.js, actionlint -no-color .github/workflows/*.yml, python scripts/check_progress.py | Успех. Ruff 0.17.8. Исходный учёт сохранил 34 задачи, 6 планов и 81 из 112 сценариев на ПК |
| bash scripts/test_transfers.sh, python -m scripts.pressure_check | Успех. EOF, лимиты, очередь, отмена и сбой закрытия, проверка ссылок на JVM. Проверены дочерний процесс с ограничением памяти и отказ записи на /dev/full |
| python scripts/generate.py, сравнение colab, ui и остальных отслеживаемых файлов | Успех. SHA-256 IPYNB — `07ce75f745ed4e04321d9cff6d3b3d380afce7be92df7486c2c0b9dfe3e574d3` |
| python -m pytest -q --junitxml=local.xml | [224/224 локально](docs/evidence/providers_s0/local.xml) за 274,06 с по JUnit, [224/224 на GitHub](docs/evidence/providers_s0/github.xml) за 82,53 с. Ошибок и пропусков нет. Из XML исключено имя машины |
| bandit -r batchconv main.py colab -ll -f json -o bandit.json | 1.9.4, пустой список результатов уровня -ll локально и в checks |
| python -m scripts.ui_check, python -m scripts.ui_transitions | Успех. RU/EN, темы, 320 px, очередь, история, ZIP, отсутствие кодека, два кодирования, ручная передача. Пауза, смена языка без рестарта, отмена, частичный успех, 16 комбинаций интерфейса |
| python -m scripts.ui_addendum, python -m scripts.ui_fps | Успех. Сохранение настройки при имитации смены порта Android, размеры, приветствие, ссылки, 46 разделов лицензий. Дроби в очереди, энкодере и истории, поздние ответы и ошибки анализа |
| python -m scripts.check_audit --run | **Отказ**, pip-audit 2.10.1. Восемь пакетов, Pillow 13.0.0, CVE-2026-137940. Данные локального и GitHub аудита ПК совпадают побайтно. [PyPI](https://pypi.org/project/pillow/), [последний релиз](https://github.com/python-pillow/Pillow/releases/tag/13.0.0) и [рекомендация](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) сверены 30.12.2026, исправленная версия не указана |

### Сравнение до переноса

Из корня используйте следующие команды. Для проверки старого архива можно указать путь к этим скриптам из более нового снимка. Данные эксперимента записывайте вне исходного дерева.

```bash
python docs/evidence/providers_s0/measure.py > ../measure.json
PYTHONPATH=. python docs/evidence/providers_s0/options_probe.py > ../options.json
python docs/evidence/providers_s0/check_matrix.py
```

[Измеритель](docs/evidence/providers_s0/measure.py) использует Python без -O и тестовый клиент Flask без сетевого сервера. Прогрев и пять отдельных процессов. Синтетические PNG 320×180 и MP4 1306×734 с AAC. [Сырые данные](docs/evidence/providers_s0/baseline.json) включают хеши входов, результаты, 21 метод и маршрут и 26 записей ответов. Измеряли отдельно после основной регрессии. Это ориентир на общей виртуальной машине, разброс скорости 10,58…30,27 кадра/с велик. Для сравнения повторить в той же среде, при заметном изменении медианы сначала проверить загрузку.

| Метрика | Медиана S0 |
| --- | ---: |
| Импорт приложения, создание и первый ответ health | 1 108,38 мс |
| PNG → JPEG, от POST до получения файла | 52,33 мс |
| Энкодер после анализа, до получения результата | 3,47 с |
| Скорость обработки 58 кадров | 16,71 кадра/с |
| Максимальный RSS процесса Python | 54 304 КиБ |
| Наибольший RSS отдельного дочернего процесса | 351 764 КиБ |
| Объём приватных файлов после получения результатов до очистки | 2 785 968 байт |

Объём файлов не измеряет пиковое потребление диска. Память процессов не суммировалась. Измерены отклики loopback API внутри процесса без запуска Kivy или отрисовки браузера. Проверены коды 401 и 403 для 19 защищённых точек, заголовки no-store, nosniff и connect-src 'self', обработка импорта, конфликт 409, ZIP с дублями имён, удаление истории и обе пары JSON/IPYNB. В измеряемом Python-процессе не было попыток connect, getaddrinfo и sendto по audit hook. Это не полный сетевой аудит ОС или дочерних процессов.

Исходник с частотой 2877/100 и выход 1280×720 имеют по две дорожки и 58 видеопакетов. Проверены все рациональные PTS, SHA-256 результата совпал в пяти повторах. Производительность кодирования в таблице отличается по смыслу от FPS файла. Предварительный измеритель ошибочно пытался хешировать разобранный JSON блокнота. Исправлено чтение сырых байтов IPYNB, заново выполнены прогоны. Приложение не менялось.

### EP-003 · новая находка KI-15

[Проба](docs/evidence/providers_s0/options_probe.py) выполнила 30 запросов по десяти вариантам параметров в трёх обработчиках с синтетическим MP4 128×72. [Результат](docs/evidence/providers_s0/options.json) подтверждает расхождение в пяти случаях. Пропуск и пустой объект допустимы на всех трёх путях. Непустой список, лишний ключ и булев FPS везде отклонены. Для остальных пяти типов Local запустил работу, оба пути Colab ответили 400. Причина и условия исправления указаны в [реестре](KNOWN_ISSUES.md). Эти дополнительные проверки не входят в 224 pytest.

Проверка матрицы с исходным TXT и без него прошла. Отдельно проверены десять искажений в памяти, включая дубликат, пропуск, изменение приоритета, этапа, статуса, источника, отсутствие поля и ссылки на проблему, расхождение итогов. Все отклонены. Текст ТЗ не изменялся. Не запускались сервер, настоящая сессия Google, физический Android и Windows. Прогоны длительного видео из ADD-05 остались историческим доказательством, в S0 их не повторяли.

## 30.12.2026 · [GitHub Actions №15](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713)

[GitHub Actions №15](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713) проверил `5bda275c816df79f99e138f8ed3b86c484836700` из feature/tz3. **Итог — failure.** Пройдены 224 теста, сборка ARM64 и инспекция APK. Аудиты ПК и APK остановлены из-за Pillow 13.0.0, CVE-2026-137940. Выдача APK пропущена. После этого SHA изменены только документы, снимки и результаты. Стабильной версии и релизного APK нет.

| Проверка | Фактический результат |
| --- | --- |
| [Установка и регрессия](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713/job/163311478514) | Минимальная установка и полный набор прошли. [JUnit](docs/evidence/actions-15.xml) — 224 из 224 за 79,22 с. Нет пропусков, ошибок и падений. Bandit не нашёл проблем уровня -ll. Включены JVM, проверки недостатка ресурсов и все четыре набора Chromium. |
| [Сборка ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713/job/163313300835) | Диагностическая сборка, minSdk 24, targetSdk 36, versionCode 102410400. Проверены подпись, манифест, разрешения, ZIP, 135 ELF с выравниванием сегментов, 57 текстов лицензий и индекс. По [SBOM](docs/evidence/actions-15/components.cdx.json) SHA-256 APK — `f0528f01366b9c46451e43874c1eb45fd5c079aa1b19527bc8c4220ebe01877f`. Доступа к самому APK нет. |
| [Аудит ПК](docs/evidence/actions-15/desktop-audit.json) и [аудит APK](docs/evidence/actions-15/android-audit.json) | Проверены 8 и 17 пакетов соответственно. Единственное обнаружение в каждом — CVE-2026-137940, список исправленных версий пуст. Данные совпадают с №14. Оба шага завершились ошибкой. |

Через `gh api` сверены head_sha, шаги и журналы. Три ZIP отчётов checks, audit и android-dependencies совпали с SHA-256 из API. В JUnit исключено имя машины. В [описи](docs/LICENSE_REVIEW.md) по сравнению с №14 изменены хеши libcrypto.so и libpython3.14.so. Сравнение разных SHA не устанавливает побайтовую воспроизводимость одного коммита. [Предупреждения сборки](docs/BUILD_WARNINGS.md) проверены повторно.

## ADD-05 · испытания частоты кадров · 30.12.2026

`feature/tz3`, код `5bda275c816df79f99e138f8ed3b86c484836700`. Новые тесты FPS локально — 34 из 34. В [Actions №15](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713) прошли 224 из 224 тестов и Chromium. Аудит ПК заблокирован KI-01. В [протоколе](docs/FRAME_RATE.md) и [данных](docs/evidence/frame-rates.json) сохранены по 59 сценариев FFmpeg 6.1.1 и 7.1.5, по 45 MP4 без сдвига PTS, девять MKV/WebM со сдвигом до 0,5 мс, пять явных преобразований частоты. В обоих финальных прогонах stderr пуст. В комплекте для телефона 12 роликов, на ПК проверено 24 результата. Локально блокнот v1/v2 сохранил все временные метки трёх видео. Реальный Android и сеанс Colab остаются открытыми.

Локально прошла полная регрессия, 224 из 224. Обновлены docs/FRAME_RATE.md, docs/evidence/frame-rates.json и fps-local.xml. В [проверке на 10 мин](docs/FRAME_RATE.md) оба профиля сохранили 17 262 кадра при 2877/100 FPS. Сдвиг PTS нулевой, все десять отметок звука совпали при измерении с шагом 0,125 мс. Первое ожидание в тесте коротких роликов истекло через 120 с. Дополнительная проверка длинного образца выполнена отдельно с пределом ожидания 900 с и теми же критериями. Тайм-аут приложения и тесты коротких роликов не изменялись. Сверены отчёты №15, обновлены TEST_REPORT, DELIVERY_REPORT, трекер, реестр проблем, docs/QA, BUILD_WARNINGS, LICENSE_REVIEW и опись APK. См. [протокол](TEST_REPORT.md) и [реестр](KNOWN_ISSUES.md).

`python -m pytest -q --junitxml=pytest.xml` — [224 из 224 локально](docs/evidence/fps-local.xml) за 532,80 с во время параллельных испытаний. В [JUnit GitHub Actions](docs/evidence/actions-15.xml) те же 224 теста, тот же порядок, 0 пропусков. Запуски `python -m scripts.ui_check`, `scripts.ui_transitions`, `scripts.ui_addendum`, `scripts.ui_fps` прошли в Chromium. Проверены также JVM (`bash scripts/test_transfers.sh`), `python -m scripts.pressure_check` с ограничением памяти и ENOSPC, `python -m pip check`, Ruff, Node, actionlint, генерация блокнота, Bandit на уровне -ll и согласованность трекера. Все проверки пройдены. Аудит зависимостей учитывается отдельно.

Команды `python -m pytest -q tests/test_fps.py`, `python -m scripts.check_fps` в Debian и из контейнера Ubuntu 24.04. Отдельно через Chromium воспроизведён вызов импорта оболочки для 5 локальных копий, 4 задания без повторной загрузки, очистка, ширина 320/390/768. `python -I` выполнил ячейки с заменой только файлового обмена Google. Для BatchConv-FPS-QA-5bda275.zip проверены CRC и 24 записи SHA256SUMS. SHA-256 ZIP — `a370246a103a051e15ade72b4e5b1e023050d83f1740bbc98174acd48ee302ab`. Журнал устройства оставлен незаполненным.

## ADD-05 · промежуточное сохранение · 30.12.2026

База e0794eb в feature/tz3, снимок перед изменениями SHA-256 `b0ab9dd30d0223c482bde4d6c89eacabaf8b8c50a8a3fdce9cf39c551895927d`. Код предыдущего прогона CI — d1aafc1. После перерыва восстановлены незакоммиченные изменения. В batchconv/encoder.py, converters.py, verification.py, formats.py и блокноте сохранены точные частоты и исправлена передача меток. В ui/app.js, index.html и messages.json добавлены FPS очереди, анализа, результата и истории. Обновлены ТЗ, трекер, DECISIONS, README, CHANGELOG и CONTRIBUTING. Добавлены tests/test_fps.py, scripts/check_fps.py, scripts/ui_fps.py, проверки в quality.sh и check_progress.py.

До правок тесты source_timestamps прошли 2/2. Для неоднородных меток проба FFmpeg показала сдвиг до 3269 мкс. Первый расширенный прогон остановился на несовместимом с FFV1/FLAC звуке AAC, для строгих режимов подготовлен ALAC. Генератор округлял образец 28,77123 до 397417/13813. Зафиксирована шкала исходного тестового MP4 и сохранена проверка фактической дроби. После коррекции пройдены scripts.ui_check и scripts.ui_fps в Chromium. В 49 сценариях на FFmpeg 6.1.1 и 7.1.5 нашлись два сообщения FFmpeg 7 о совпадении DTS при дополнительном декодировании MKV в null. На том же файле при 60 различных PTS и шаге проверки 1 мкс совпадения исчезли. Добавлена проверка stderr. В полном наборе теперь 59 сценариев, включая MPEG-4 Part 2 и WebM.

## 30.12.2026 · [GitHub Actions №14](https://github.com/tpebopfx/BatchConv-App/actions/runs/52708115655)

Ветка `feature/tz3`, проверенный head_sha `d1aafc1bfc7c1f133d6089a1d35a11036ef88573`. Итог **failure**. Отдельный запуск для сборки диагностического APK выполнен по запросу владельца. Код приложения, тесты и workflow после этого SHA не менялись.

| Проверка | Результат |
| --- | --- |
| [Набор проверок](https://github.com/tpebopfx/BatchConv-App/actions/runs/52708115655/job/163123408292) | [JUnit](docs/evidence/actions-14.xml) — 190 из 190 за 63,695 с, из них 27 новых. Ошибок, пропусков и падений нет. Bandit — 0 ошибок и 0 находок на настроенном уровне. Пройдены JVM, ENOSPC, Chromium, в том числе смена размеров. Прошла отдельная минимальная установка. |
| [Диагностическая сборка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52708115655/job/163124851879) | ARM64 debug, minSdk 24, targetSdk 36, versionCode 102410400. Выполнены сборка, проверка подписи, разрешений, выравнивания ZIP, сегментов 135 ELF, 57 текстов лицензий и индекса. SHA-256 APK по [SBOM](docs/evidence/actions-14/components.cdx.json) — `3a6ec65258e9d3a35e20c0e03d1ebe10fa923c45e705f20555ab5af4fb420404`. Шаг выдачи APK пропущен. |
| [Аудит ПК](docs/evidence/actions-14/desktop-audit.json) и [аудит APK](docs/evidence/actions-14/android-audit.json) | В каждом найдена одна уязвимость Pillow 13.0.0, CVE-2026-137940. Аудиты 8 и 17 пакетов совпали с №13, fix_versions пуст. Оба шага завершились ошибкой. |

Команды `gh api` для runs/52708115655, jobs, logs и artifacts. Сверены SHA-256 всех трёх ZIP по digest в API, проверены содержимое JUnit и результаты обоих аудитов. Из JUnit перед сохранением удалено имя машины. В [журнале предупреждений](docs/BUILD_WARNINGS.md) разобраны повторные сообщения. У четырёх ELF в [описи](docs/LICENSE_REVIEW.md) хеши отличаются от №13. Код проверялся на разных SHA, побайтовая воспроизводимость одного SHA пока не установлена. Запуск на Android и официальная сессия Colab не выполнены.

## Нестандартные размеры · испытания на ПК · 30.12.2026

Код `d1aafc1` в `feature/tz3`. В [протоколе геометрии](docs/ENCODER_GEOMETRY.md) и [измерениях](docs/evidence/geometry.json) зафиксированы результаты для ENC-02 и ADD-01. Обновлены README, CHANGELOG, RELEASE_NOTES, инструкция Galaxy A05s и трекер. 190 из 190 тестов прошли локально и в CI. На FFmpeg 6.1.1 и 7.1.5 совпали результаты 67 сценариев, на 7.1.5 пройдены ещё 18, включая входы около 8K. В комплекте для телефона 16 входов, проверенных пока только на ПК.

- `python -m pytest -q --junitxml=tests.xml` — 190 пройдено за 179,45 с, 0 пропусков. Среди них 27 в tests/test_unusual_dimensions.py. Команда `python -m scripts.check_geometry` запущена дважды на одном SHA в разных окружениях. Сверено содержимое JSONL. 236 775 комбинаций на каждом, 61 кодирование, два строгих режима, четыре ожидаемых отказа. Для дополнительных 18 сценариев использован inspect_clip из того же модуля. Результаты в geometry.json.
- Отдельный прогон через Flask и FFmpeg 7.1.5 на комплекте для телефона дал 15 полностью прочитанных результатов с теми же PTS и один ожидаемый отказ. Для 12 повторных обработок сопоставлено 36 кадров, включая полосы у границ. `python -I` с имитацией обмена файлами Google исполнил ячейки блокнота, v1 и v2 успешно. Загрузок в Google не было.
- В архиве BatchConv-Geometry-QA-d1aafc1.zip проверены CRC и 30 контрольных сумм. SHA-256 архива `ba8837bd2707201fc88281f2785102b0ceaee64053974d0b15db194c0616e512`. В Galaxy-A05s.csv все 16 проверок устройства остаются NOT_RUN. Текущая матрица приёмки — 81 из 112.

## Нестандартные разрешения · первый этап · 30.12.2026

База cf2720f, сохранён снимок Git перед правкой. В batchconv/encoder.py исправлены округление за границы нечётного входа, двойное округление SAR и геометрия тонких кадров. Обновлён colab/BatchConv_Encoder.ipynb. Добавлены scripts/check_geometry.py, tests/test_unusual_dimensions.py, расширены scripts/ui_addendum.py и scripts/quality.sh. Изменение касается ТЗ §20.3 и ADD-01. Строгие режимы не получают фильтр масштабирования.

До исправления 1279×719, 1367×767, 735×1299, 853×479 и 3×3 отклонялись при выборе рамки больше входа, 1920×3 превращалось в 1920×2 с ошибкой 50%. После правки первые пять перекодированы, для 1920×3 получено 1280×2. python -m pytest -q tests/test_unusual_dimensions.py — 27/27 на FFmpeg 7.1.5 и 6.1.1. python -m scripts.ui_addendum — успешно в Chromium. Математическая проверка 236 775 сочетаний выявила четыре нарушения порядка на тонких кадрах в первой версии исправления. После корректировки повтор успешен. В первом расширенном прогоне ошибочно сравнивались скрытый дубликат 720p и исходный размер. Уточнена проверка эквивалентных размеров для 5×3196. Статус устройства, Colab и Pillow не изменён.

## 30.12.2026 · возобновление после [GitHub Actions №13](https://github.com/tpebopfx/BatchConv-App/actions/runs/52585012646)

Проверено исполнение от 29.12.2026 на `feature/tz3`, head_sha `13c08e31932a2241fd325e935e9a1eed0294ae29`. Начиная с 9a86cc6 менялись документы и доказательства. **Итог CI — failure**, сборка и инспекция прошли, два аудита остановили выдачу. Временный APK недоступен для скачивания. По SBOM его SHA-256 `249a8c634e1802caf3250b7339a770be9c16dbf002e80842dba96ab827a1a599`. Независимой проверки хеша бинарного файла GitHub не проводилось.

| Проверка | Фактический результат |
| --- | --- |
| [Установка и тесты](https://github.com/tpebopfx/BatchConv-App/actions/runs/52585012646/job/162711688611) | Отдельная минимальная установка успешна. [JUnit](docs/evidence/actions-13.xml) — 163 из 163 за 45,840 с, 0 пропусков, ошибок и падений. Bandit — 0 ошибок и 0 находок в отчёте с порогом -ll. Пройдены Ruff, проверка JS, две JVM-проверки, pressure_check и три сценария Chromium |
| [Сборка и статическая проверка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52585012646/job/162713112617) | ARM64 debug, minSdk 24, targetSdk 36, versionCode 102410400, проверены подпись, ZIP, сегменты 135 ELF, 57 текстов лицензий и каталог. В [SBOM](docs/evidence/actions-13/components.cdx.json) 34 нативных файла, 50 модулей Python, 51 расширение и 18 Python-дистрибутивов |
| [Аудит ПК](docs/evidence/actions-13/desktop-audit.json) и [аудит APK](docs/evidence/actions-13/android-audit.json) | Проверены 8 и 17 пакетов соответственно. В каждом отчёте только Pillow 13.0.0 с CVE-2026-137940, fix_versions пуст. Мост android 1.0 из p4a не является пакетом PyPI. 30.12 проверен [PyPI](https://pypi.org/project/pillow/) — 13.0.0 остаётся последней версией |
| [Сравнение с №11](docs/evidence/actions-11/components.cdx.json) | Наборы имён и версии одинаковы. Совпадают 133 из 135 хешей ELF. Отличаются libcrypto.so и libpython3.14.so. Между запусками менялся код. Побайтовая воспроизводимость не подтверждена |
| Верификация доказательств | Через GitHub API проверены head_sha, job и статусы этапов. Хеши трёх ZIP совпали с digest GitHub, CRC верны. В JUnit из копии для Git удалено имя машины. Для 17 пакетов из APK имена и версии совпали с [инвентарём исходников](docs/evidence/source-inventory.json). [Разбор предупреждений](docs/BUILD_WARNINGS.md) |

### Репетиция release с временным ключом

Перед остановкой 29.12 завершился повторный `buildozer -v android release` с файлами проекта из 13c08e3, в локальной среде с уже собранными нативными библиотеками до исправления LAME и настроенным хранилищем доверенных CA. Получен неподписанный ARM64 APK с обновлённым индексом. Команды `bash scripts/verify_android.sh unsigned-release`, `bash scripts/sign_release.sh`, `bash scripts/verify_android.sh release`, `sha256sum -c SHA256SUMS` прошли. Схема повторно отклонила отсутствие ключа, неверные пароль и сертификат, недопустимое значение previous-code, попытку отката и повторную запись. Временный ключ удалён.

30.12 повторены `apksigner verify --verbose --print-certs`, `scripts/check_android_apk.py --release` с тестовым сертификатом, сравнение двух SBOM через cmp и проверка SHA-256 локального образца. Подписи v2/v3, 57 текстов и весь набор проверок прошли. Добавление одного файла в отдельную копию после подписи привело к ожидаемому DOES NOT VERIFY. Поиск временных каталогов ключа подтвердил очистку. Локальный опыт проверяет механизм с одноразовым сертификатом. Нативную сборку после исправления LAME проверяет №13. Ключа владельца, его допуска на распространение и успешного release workflow нет.

### Что остаётся проверить

В исходной матрице подтверждены **81 из 112** на ПК. Открыты 30 Android-сценариев и QA-112. 30.12 `adb devices` не обнаружил устройств, KVM отсутствует. Повторная попытка открыть Colab после восстановления Cloud остановилась при запуске управляемого браузера. Передача в Google не выполнялась. [Четыре локальные проверки](docs/evidence/handoff-desktop.json) не закрывают QA-112. Для исходников, приложенного испытательного набора и обновлённого ТЗ выдаются отдельные SHA-256.

## Локальные этапы 29.12.2026

## Galaxy A05s и Colab · испытательный комплект · 29.12.2026

База 9a86cc6. Подготовлены docs/GALAXY_A05S.md, docs/COLAB_ACCEPTANCE.md, docs/evidence/{media-kit,handoff-desktop}.json, обновлены README, CHANGELOG и трекер. Отдельно собран BatchConv-QA-Galaxy-Colab-13c08e3.zip с синтетическими образцами, JSON, блокнотом, двумя скриптами и 41 строкой журнала. SHA-256 ff0294ef69698d0435746a64ad4844fb3b89bb65601d7456e59009d358184463. Внутри сверены 28 хешей. Код 13c08e3. Сценарии набора через API на Linux — отказ для обрезанного и повреждённого MP4, шесть кодирований с совпадающими PTS, включая матрицу 90°, PQ/HLG, HEVC UHD и VFR 30 минут. В инструменте проверки исправлены путь к analysis.video и тестовая матрица поворота. Локально python -I исполнил блокнот с имитацией ввода-вывода Google, четыре прохода v1/v2, настоящий FFmpeg и повторное декодирование. PYTHONPATH=. python pressure_sqlite.py из комплекта — SQLITE_FULL, HTTP 507, откат, integrity_check и повтор успешны. check_500mib.py — реальные 524288000 и 524288001 байт через Flask дали HTTP 200 и 413, исходник цел, SHA повторной генерации совпали. Среда управления браузером Colab не запустилась, устройство Android недоступно. Открыты 30 Android и QA-112. Ничего не отправлено в Google. Проверить завершение Actions №13, затем повторить на устройстве и в официальной сессии при доступе.

## Исходники и правовые ограничения · 29.12.2026

База 13c08e3. Новые docs/LICENSE_REVIEW.md и docs/evidence/source-inventory.json, уточнены KNOWN_ISSUES.md и docs/BUILD_WARNINGS.md. Подготовлен локальный BatchConv-Source-Review-13c08e3.zip, SHA-256 ca2a867e9ab11e15254193a990587a45d483b32ced761ccb65ad96d3d76eb435. В Git хранится только опись. Сверены 7 локальных рецептов, 15 повторных загрузок p4a, 12 PyPI sdist, снимки p4a и Buildozer. CRC и 40 хешей внутри ZIP прошли. В локальном APK сверены 18 Python-дистрибутивов и 135 ELF. Java -Xlint:deprecation — 88 предупреждений в p4a/SDL. На 13c08e3 pytest локально 163/163 за 206,50 с, в Actions №13 163/163 за 45,84 с, JVM и три браузерных сценария прошли. Продолжается сборка ARM64 №13. Прежде чем распространять, проверить комплект против подписанного APK, перелинковку, NDK, права на BatchConv, указание LAME о передаче изменений и условия из LICENSE_REVIEW. Передача третьим лицам не выполнялась.

## Повтор проверок подписи · 29.12.2026

База 2bd429f. В Actions №12 для 2bd429f прошли 153 теста, три сценария проверки подписи, ID и ABI останавливались на отсутствии предыдущего versionCode в тестовом отчёте. Исправлены входные данные tests/test_tz3.py, добавлены проверки отсутствующих v2 или v3, нескольких подписантов, malformed SHA, пропущенного либо повторного кода и debuggable. В scripts/quality.sh увеличен минимум до 163. python -m pytest -q tests/test_tz3.py -k reject_invalid_apk_report — 10/10, ruff check . прошёл. Проверки поставляемого APK сохранены. Ранее раздельно проверены реальная подпись и debug-пакет. Следующий запуск в той же ветке заменяет №12 по правилам concurrency. Сверить регрессию и отчёты ARM64. Ожидать блокировку выдачи из-за KI-01.

## Репетиция подписи и уведомление LAME · 29.12.2026

База 6440285. Изменены release-android.yml, scripts/{check_android_apk.py,verify_android.sh,sign_release.sh}, README_APK, docs/SIGNING.md, DECISIONS, лицензии, ui/licenses.json и датированный комментарий патча LAME. Код 6440285 прошёл 156 тестов. В локальном дистрибутиве с прежними нативными библиотеками и 56 текстами Buildozer дошёл до ошибки TLS Maven. С отдельным хранилищем системных CA gradlew assembleRelease с lintVital прошёл. unsigned-release → sign_release.sh → release на одноразовом PKCS12 проверены с SHA-256, v2/v3 и сверкой компонентов. Отрицательные пробы — отсутствие ключа, неверные пароль и сертификат, старый и отрицательный код версии, повторная запись. Ключ удалён. Подтверждён контроль старого debug. После добавления 57-го уведомления pytest по каталогу лицензий и Gradle 3/3, patch -p1 и сверка C без комментария, actionlint, ruff, check_progress прошли. Локальный тест не включает аудит или подпись владельцем. Выполнить чистую диагностическую сборку и аудит на GitHub, далее исходники и приёмка. Релиз заблокирован.

## Энкодер и нехватка ресурсов · 29.12.2026

База e718f0f. Изменены batchconv/{api,jobs,converters}.py, ru/en, ноутбук, тесты и quality.sh. Добавлены scripts/pressure_check.py, scripts/stress_encoder.py и docs/evidence/encoder-stress.json. Ошибки декодера блокируют выдачу результата, память и место различаются, в API не выдаётся stderr. python -m pytest -q — 156/156 (414,18 с), JVM, ruff, node --check, check_progress и pressure_check прошли. На Ubuntu 24.04 повторены 15 краевых сценариев и pressure_check. Исправлен тестовый источник HDR с неопределённой передачей. PQ и HLG HEVC 10 бит проверены с явными метками. На Linux четыре прогона stress_encoder — 19 062 кадра с совпадающими PTS, включая 30 мин VFR, 2160p, портрет и два прохода 1080p → 720p. Для цели 12 МБ выход 11 019 073 байта, −8,17%, предупреждение подтверждено. Проверены порог места ±1 байт, /dev/full, лимит памяти дочернего процесса, отказ при анализе, обработке и упаковке, повтор, сохранность исходника и повреждение пакета в середине. Повторить на устройстве. Не моделировались уничтожение процесса Android и полный отказ ядра. Далее подпись, Actions, сверка лицензий, Galaxy и Colab.

## Нативные предупреждения · 29.12.2026

База dc0f29e. Обновлены рецепт LAME, buildozer.spec и scripts/android_gradle.py. Подробности в [разборе](docs/BUILD_WARNINGS.md). Два теста Gradle, проверка на сгенерированном шаблоне, сравнение восьми MP3 и компиляция LAME под ARM64 с запрещённым сдвигом отрицательных значений успешны. Подтвердить чистую сборку в Actions. Предупреждения Kivy остаются KI-12. Изменения по медиа ещё в работе.

## Будущие обновления компонентов · 29.12.2026

База 86dc3ca. Добавлены PLAN-06 и UPD-01…07 в docs/TECHNICAL_SPEC.md. Обновлены ROADMAP.md, трекер, scripts/check_progress.py. Сохранён снимок исходников. Проверены структура ТЗ, 33 задачи, 112 сценариев, 6 планов и Ruff. Внешняя загрузка не включалась. Далее испытания медиа, подготовка подписи, анализ нативной сборки и лицензий. Доступ к браузеру Colab пока недоступен.

## 29.12.2026 · [GitHub Actions №11](https://github.com/tpebopfx/BatchConv-App/actions/runs/52531251567)

Проверена ветка `feature/tz3`, head_sha `ea6fcef287ed86f56da234df277964c68c3b7f06`. **Итог процесса — failure.** Успешны минимальная установка, тесты, сборка и статическая проверка APK. Оба обязательных аудита заблокированы KI-01. Шаг передачи APK пропущен. Стабильность версии не подтверждена.

| Проверка | Результат |
| --- | --- |
| [Тесты](https://github.com/tpebopfx/BatchConv-App/actions/runs/52531251567/job/162525020777) | [JUnit](docs/evidence/actions-11.xml) — 143 из 143 за 40,162 с, 0 пропусков и ошибок. Пройдены Ruff, две проверки JVM, три сценария Chromium. В отчёте Bandit 0 находок уровня medium и выше |
| [Подготовка Android и сборка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52531251567/job/162526487407) | В журнале Ant 1.10.14, Buildozer нашёл /usr/share/ant. Нет обращения к старому архиву. Сбой №10 устранён. buildozer и verify_android.sh завершились с успехом |
| [Опись APK](docs/evidence/actions-11/components.cdx.json) | ARM64, minSdk 24, targetSdk 36, versionCode 102410400, подпись v2, разрешение INTERNET, резервное копирование отключено. Проверены 135 ELF, 18 библиотек Python, каталог и 56 файлов лицензий |
| [ПК](docs/evidence/actions-11/desktop-audit.json) и [APK](docs/evidence/actions-11/android-audit.json) | 8 пакетов ПК и 17 поставляемых дистрибутивов PyPI в APK. Модуль android 1.0 принадлежит p4a. Единственная находка в обоих аудитах — Pillow 13.0.0, CVE-2026-137940. fix_versions пуст. Повторная проверка `python -m pip --no-cache-dir index versions pillow` после возобновления показала 13.0.0 |

В отчёте GitHub для APK указан SHA-256 `53942e435ab5676b09d7cfd963ee1f3d6cb463acd72753b57a35bf43a7204dc1`. Бинарный файл GitHub недоступен для независимой проверки. Три доступных архива отчётов получены через gh api. Сверены CRC, размер и SHA-256 с digest GitHub. Из JUnit удалено имя узла.

```text
245fd0e4f9b79f22845e55fffafba8fd270b7d2ee7b51f231731fc6f291aad32  checks.zip
373d4a26eedff69e945cc93edd2a0b7235492ce8918012fc496314686cc60d70  audit.zip
b5eadeb1f59d92c07ffa902edf2e39f4902ee74f7431bc5f609ba45c225c54b7  android-dependencies.zip
```

В №9 и №11 совпали версии всех 18 библиотек, состав 135 ELF и хеши 133 из них. Различаются libcrypto.so и libpython3.14.so. Это разные коммиты. У локальной упаковки 9c316a0 совпали 55 хешей с №11. Побайтовая воспроизводимость остаётся открытой. Предупреждения Cython, Gradle и LAME учтены в KI-12. Реальные Android-диалоги, запуск кодеков и официальная сессия Colab остаются в плане приёмки. Отчётный коммит после ea6fcef изменяет только документацию и её доказательства.

После восстановления среды проверены ветки и head_sha. Проверка `python scripts/check_progress.py` подтвердила 33 задачи, 112 сценариев и 5 пунктов P2. Пройдены 26 тестов командой `python -m pytest -q -k 'progress or catalog or frontend_security or audit or android_apk'`. Отчёты и снимки сверены с исходными файлами.

## 29.12.2026 · [GitHub Actions №10](https://github.com/tpebopfx/BatchConv-App/actions/runs/52529773363)

Ветка feature/tz3, head_sha `65c9faec2bc294ba84b48bbd25adb8114707643d`. Успешны минимальная установка, [Quality / tests](https://github.com/tpebopfx/BatchConv-App/actions/runs/52529773363/job/162519941481), обе проверки JVM и три сценария Chromium. [JUnit](docs/evidence/actions-10.xml) содержит 143 из 143 за 54,216 с без ошибок и пропусков. Bandit не нашёл замечаний уровня medium и выше. [Аудит ПК](docs/evidence/actions-10/desktop-audit.json) проверил 8 зависимостей, обнаружил CVE-2026-137940 в Pillow 13.0.0 без указания исправленной версии. [Сборка ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52529773363/job/162521555194) завершилась с ошибкой сети при обращении к archive.apache.org за Apache Ant 1.9.4. Возник URLError с errno 101. В этом запуске не было проверки APK и аудита Android. Итог **failure**.

Сценарий scripts/prepare_android.sh теперь устанавливает apt-пакет ant и проверяет его запуск и выбор через SpecParser. В buildozer.spec объявлен android.ant_path для переопределения APP_ANDROID_ANT_PATH. Для проверки взят ant 1.10.14-1 из индекса Ubuntu 24.04, сверена SHA-256 `1172d6e9f5bebb5a7d2a79cbef18342ee9085beafb4749de46882e9b93f028cb`. Пройдены ant -version с JDK 17 и проверка Buildozer с запретом buildops.download. Для локальной пробы TargetAndroid нужно указать targetname android, первый вызов без него завершился ошибкой инициализации пробы. Без APP_ANDROID_ANT_PATH по-прежнему применяется локальное значение по умолчанию. Пройдены bash -n, actionlint и 9 тестов по фильтру android or apk or build.

Из ZIP 65c9fae сверены 188 файлов побайтно, CRC и контрольная сумма. Пройдены check_progress, Ruff, node --check, actionlint, JVM, повторная генерация Colab. В служебной команде после успешной генерации неверно завершился блок Python. Исправленная команда прошла. Из распакованного ZIP выполнены `python -m pytest -q` (143 из 143 за 133,18 с), Bandit, `python -m scripts.ui_check`, `python -m scripts.ui_transitions` и `python -m scripts.ui_addendum`. Все три сценария прошли с включённой CSP. Файлы приложения совпадают с локально собранным 9c316a0.

## 29.12.2026 · [Дополнение №1](docs/TECHNICAL_SPEC.md)

Исходный снимок перед изменениями — 50136a0. Хеш повторного вложения ТЗ совпал с указанным в дополнении. 29 задач основного ТЗ и 4 дополнения проверяет `python scripts/check_progress.py`. Сохранена матрица 112 сценариев.

| Область | Что проверено и с каким результатом |
| --- | --- |
| ADD-01 | Для 6a0f684 прошёл 21 тест геометрии, профилей и Colab. Через реальный FFmpeg из видео 720 × 1280 получены 480 × 854 и 360 × 640. Схемы v1, v2 и локальный worker проверены. В Chromium проверены выбор 720p, 480p, запрет смены размера при копировании потоков, возврат из строгого режима, замена и очистка исходника |
| ADD-02 | В 9c316a0 пройдены `javac --release 8` с API 36 и `bash scripts/test_transfers.sh`. Проверены точные адреса, запрет перенаправлений, отсутствие жеста и прямой переход в Colab. Временная модель JVM проверила три запуска внешних ссылок, шесть отказов при отсутствии обработчика и запрете системы, RU/EN, две темы, копирование только по нажатию и закрытую Activity. Модель не входит в сборку |
| ADD-03 | `tests/test_license_catalog.py`, `scripts.ui_addendum`, сверка индекса и 56 файлов с содержимым APK. 46 блоков открыты на ширине 320 px, поиск и повтор после HTTP 503 проверены для индекса и текста. Внешних запросов за содержимым не было |
| ADD-04 | `scripts.ui_addendum` и `scripts.ui_check`. Приветствие, Escape и возврат фокуса в меню, закрытие по фону, повторное открытие, отказ от показа, восстановление через «О приложении», два порта на модели JS-моста. Модель JVM проверила запрет недопустимых значений и чтение настройки другим экземпляром моста |
| Статика | `ruff check .`, `node --check ui/app.js`, actionlint, `python scripts/generate.py` и проверка отсутствия изменений в colab, nbformat.validate, pip check и Bandit уровня medium и выше пройдены |

### Регрессия на ПК и локальная проверка Android

- Для 609f2d8 два JUnit содержат те же 143 успешных сценария, что и [GitHub №9](docs/evidence/actions-9.xml). Оболочка параллельного запуска вернула код 1 без объяснения. Для 9c316a0 прогоны разделены. Из отдельного `git archive` выполнены `python -m pytest -q --junitxml=tests7.xml` с FFmpeg 7.1.5 и `python -m pytest -p no:cacheprovider -q --junitxml=/review/tz3-10-6.xml` в Ubuntu 24.04 без сети с FFmpeg 6.1.1. Коды обоих процессов 0. Успешно по 143 из 143, без пропусков, за 193,21 и 151,67 с соответственно.
- В Chromium выполнены `python -m scripts.ui_check`, `python -m scripts.ui_transitions`, `python -m scripts.ui_addendum`. Проверены 320, 390, 400 и 768 px, язык, темы, анимации и уменьшенное движение. В первом варианте задержка для проверки замены файла затронула добавленный ролик. Исправлен порядок фикстур. При генерации снимков после reload приветствие преградило доступ к кнопке. Сценарий теперь проверяет язык и явно закрывает окно. Все три сценария прошли с генерацией снимков. При сборе вывода исправлен путь к журналам нового прогона.
- `buildozer -v android debug`, `bash scripts/verify_android.sh debug`, `sha256sum -c SHA256SUMS` прошли с повторным использованием готовых нативных библиотек. SHA-256 локального APK 609f2d8 — `fc0d383ceb4f294690a19975d87f04a6355d3b3dc1ab61377ebc29bdce8f33f2`. Для 9c316a0 — `d170fccebd21d03209df57d942d9b0fd24a64e1f9e7432d9bc94f3e43b9f2d3e`. Проверены CRC и побайтно 66 ресурсов из ui, LICENSES и colab в обоих APK. Обнаружены 18 библиотек Python и 135 ELF. `python -m scripts.audit_android` для 9c316a0 вернул 1, одна находка KI-01. `python -m pip --no-cache-dir index versions Pillow` показал 13.0.0.
- Физический Android, настоящий системный выбор, реальный запуск внешних приложений и буфер обмена, официальная сессия Google Colab, подпись владельца и выпуск не проверены. Сведения о сборках разных SHA разделены ниже.

### Повторная проверка из ZIP 0e31d9a

При распаковке сверены 185 файлов, CRC и воспроизводимость генерации блокнота. 143 из 143 pytest, Bandit, ui_check и ui_transitions прошли. В ui_addendum один прогон завершился ошибкой EvalError при ожидании window.ready, потому что script-src запрещает eval. В трёх сценариях ожидание переведено на DOM-атрибут готовности и опрос через протокол автоматизации. Политика CSP приложения не менялась. После исправления все три сценария прошли. Смена порта с имитацией JS-моста дополнительно проверена 10 раз из 10.

## 29.12.2026 · [GitHub Actions №9](https://github.com/tpebopfx/BatchConv-App/actions/runs/52526118812)

Коммит `609f2d8e17e2c29d3af9299316c1b057b644b8db`. Успешны минимальная установка, [143 из 143 тестов](docs/evidence/actions-9.xml) за 52,736 с, JVM, три сценария Chromium, Bandit, [сборка и инспекция ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52526118812/job/162509081359), включая 56 текстов и индекс. Итог **failure**. В [аудите ПК](docs/evidence/actions-9/desktop-audit.json) и [аудите APK](docs/evidence/actions-9/android-audit.json) единственная находка — CVE-2026-137940 в Pillow 13.0.0, список исправленных версий пуст. Выгрузка APK пропущена.

В [описи](docs/evidence/actions-9/components.cdx.json) указан SHA-256 `37e7e7a1d15bea2f51351c61484572e1cb14d88a361986cb63d86231feaf9d5a`. Перечни 18 Python-библиотек и 135 ELF совпали с локальной упаковкой этого SHA. Одинаковые хеши у 55 ELF из 135. SHA-256 трёх архивов с отчётами совпали с digest GitHub.

## 29.12.2026 · [GitHub Actions №8](https://github.com/tpebopfx/BatchConv-App/actions/runs/52477411585)

Ветка feature/tz3, head_sha `dd2c44affdbad0fcfac04a416f442021f249dd06`. Успешны минимальная установка, [Quality / tests](https://github.com/tpebopfx/BatchConv-App/actions/runs/52477411585/job/162343460865) и подготовка SDK. На GitHub пройдено 133 из 133 тестов pytest за 51,446 с без пропусков и ошибок. Успешны также тесты на JVM и оба прогона Chromium. [JUnit без имени узла](docs/evidence/actions-8.xml). Сборка и статическая проверка ARM64 прошли. **Итог всего процесса — failure** из-за двух обязательных аудитов. Проверки не отключались, выдача приложения пропущена.

### Чистая сборка GitHub

[Журнал ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52477411585/job/162344655969) подтверждает обнаружение API 36 и NDK 28c, успешные buildozer и verify_android.sh. В APK 1.4.0, versionCode 102410400, minSdk 24, targetSdk 36, подпись v2, разрешение INTERNET, 135 ELF с проверкой 16 КиБ. Предупреждение о расположении SDK из №6 отсутствует. В [описи APK](docs/evidence/actions-8/components.cdx.json) SHA-256 `34b056e1ca965d76a8544585df6078c58391ff04f4fe097fdd10e5a3de7465fb`. Это значение отчёта CI. Получить бинарный файл с GitHub и независимо пересчитать его хеш нельзя, выгрузка заблокирована.

| Проверка | Итог |
| --- | --- |
| [ПК](docs/evidence/actions-8/desktop-audit.json) | Проверены все 8 пакетов из requirements.lock. Найдена CVE-2026-137940 в Pillow 13.0.0 |
| [APK](docs/evidence/actions-8/android-audit.json) | Проверены все 17 дистрибутивов PyPI из 18 библиотек. Локальный модуль android 1.0 поставляет p4a. Та же CVE в Pillow, других находок в этом аудите нет |
| Доступность исправления | В обоих JSON поле fix_versions пустое. `python -m pip --no-cache-dir index versions pillow` 29.12.2026 снова показывает последней 13.0.0 |
| Выходы GitHub | Архивы скачаны через gh api. SHA-256 всех трёх совпали с digest GitHub. В android-dependencies только два JSON, без APK, подписи и исходных журналов |
| Сравнение с локальной упаковкой dd2c44a | Имена и версии 18 библиотек Python и перечень 135 ELF совпали. Совпали хеши 55 ELF, у 80 они отличаются. Побайтовая идентичность разных окружений не установлена. Сравнение QA-009 относится к двум предыдущим локальным сборкам |

SHA-256 загруженных архивов для проверки происхождения данных

```text
451f57ce8222b496e9c79f1d2733e1ed6e9a5368b5395d8fe90622a888d910f6  checks.zip
0f0a887e62206bc634f57187955461db4b68b63852b6105ff0aaa62cf731efef  audit.zip
8c72c102b629720f9f5d534d9b2505ae1f32cae6a4eadde1169d3a29a11677f1  android-dependencies.zip
```

**Разбор журнала.** Все пять SyntaxError относятся к намеренно некорректным примерам в Lib/test CPython. После пяти неудачных поисков готовых пакетов p4a собрал компоненты, их наличие подтверждает опись. У ПК MarkupSafe 3.0.4, в APK 3.0.3. Сохраняются предупреждения Cython и Kivy. При включённом подробном режиме Gradle указал на запись namespace в генерируемом build.gradle. Такой синтаксис присваивания планируется удалить в Gradle 10. Прогон не является проверкой совместимости с новой версией Gradle.

### Другие проверки коммита dd2c44a

| Дополнительная локальная проверка | Результат |
| --- | --- |
| Распаковка `git archive dd2c44a` отдельно от репозитория | Успешны `pip check`, Ruff, node --check, Bandit -ll, scripts/check_progress.py и scripts/test_transfers.sh |
| `python -m pytest -q` в Python 3.14.10 | FFmpeg 7.1.5 — 133/133 за 160,47 с. Контейнер Ubuntu 24.04 с FFmpeg 6.1.1 без сети — 133/133 за 134,48 с |
| Мост на JVM с тестовыми реализациями Android API | Тестовый провайдер проверил ожидание закрытия, отказ close, отмену, повтор JSON, устаревший идентификатор, отказ публикации, очистки и чтения, короткий вход, удаление временного файла и повтор с неизвестной длиной. Вспомогательная проверка в /workspace/scratch/tz3-ci/bridge-probe, на телефоне не запускалась |
| `buildozer -v android debug`, `bash scripts/verify_android.sh debug`, `sha256sum -c SHA256SUMS` | Локальная повторная упаковка с готовым дистрибутивом p4a, JDK 17. APK 33 167 258 байт, SHA-256 `8823b79db74b5f8276cbe95d313e166ea2b7259e5a8d208d670d7430b03afa27`. Пройдена инспекция, 135 ELF. Восемь упакованных файлов UI и Colab побайтово совпали с dd2c44a |
| `python -m scripts.audit_android` | У локального APK 18 библиотек Python, 17 проверяемых дистрибутивов. Код 1 из-за Pillow 13.0.0, CVE-2026-137940 |

Дополнительные пробы на ПК

- Из архива FFmpeg 8.0.2 с SHA-256 из recipes/ffmpeg собран ограниченный набор кодеков Linux. `python -m pytest -q tests/test_tz3.py::test_verify_damaged_second_track tests/test_media_verification.py` прошёл 7/7. Отдельно приняты целые MKA с двух версий FFmpeg, MKV и MP4, отклонены оба повреждённых MKA. Запуска ARM64-кода на устройстве не было.
- Отдельный JVM-прогон с тестовым провайдером и записью на диск `java -ea -Xmx64m -cp classes SizeProbe` передал 524 288 000 байт при неизвестном размере. При 524 288 001 байте каталог импорта остался пуст. Пределы реального провайдера входят в QA-045.
- Проверены размеры UTF-8 для тестовой пары Colab. JSON с 20 длинными именами занял 20 915 байт, notebook — 128 519 байт. Оба меньше 256 КиБ. 21-й элемент отклонён.
- В процессе Python 3.14 на ПК через sys.modules отключены десять отсутствующих в журнале модулей CPython (`_bz2`, `_dbm`, `_gdbm`, `_lzma`, `_multiprocessing`, `_posixshmem`, `_uuid`, `_zstd`, `grp`, `readline`). С Settings.for_android прошли health, запрет dev-config, профили, PNG → JPEG и WebP, история, ZIP с проверкой CRC и декодированием обоих изображений. Реальный WebView не участвовал.
- `adb devices` не нашёл подключённых устройств. Физический Android, системный провайдер, официальная сессия Colab и обновление приложения с подписью владельца не проверены.

## 29.12.2026 · KI-13

База `2c87fc7`. Пройдены `bash scripts/test_transfers.sh` на JDK 17, `javac --release 8` с android.jar API 36 и локальными классами p4a, `node --check ui/app.js`, `ruff check .`, actionlint. Из tests/test_frontend_security.py и tests/test_tz3.py для фильтра `-k "schema_v2 or apk or bridge or native or frontend"` прошли 12 тестов, включая размер UTF-8 пары Colab. JVM проверяет передачу по блокам, короткое чтение с указанной длиной, неизвестный размер, отказ чтения, нехватку места, 524 288 000 и 524 288 001 байт, отмену, запоздалый callback, повтор, очередь двух разных документов и отказ close. Длинный поток синтетический, без записи 500 МиБ на устройство.

В первом запуске scripts.ui_check Playwright сразу вызвал функцию заглушки при установке сценария отмены. После исправления тестовой функции пройдены scripts.ui_check и scripts.ui_transitions с системным Chromium. Подтверждены RU/EN, обе комбинации частичного сохранения, повтор с теми же данными одного файла, отмена, ошибка моста, запрет автоматического открытия. Не проверены SAF, реальный MediaStore, поведение Activity и освобождение занятого провайдером места.

## 29.12.2026 · повторный запуск №7

[GitHub Actions №7](https://github.com/tpebopfx/BatchConv-App/actions/runs/52475941332), head_sha `59d5e7ddd19226015c31142e10285d597e4c3011`, feature/tz3. Минимальная установка и [тесты](https://github.com/tpebopfx/BatchConv-App/actions/runs/52475941332/job/162338588168) успешны. В [JUnit без имени хоста](docs/evidence/actions-7.xml) 133 теста за 46,581 с, без пропусков и сбоев, включая QA-008 и оба повреждения QA-093. Новых относительно №6 — 21. Сверены SHA-256 скачанных архивов checks и audit с GitHub. В аудите ПК одна уязвимость на 8 пакетов, KI-01. Выдача APK заблокирована. [Диагностическая сборка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52475941332/job/162339634285) остановилась на обнаружении Android SDK в p4a. APK и отчёта зависимостей APK нет.

### Исправление обнаружения Android SDK

В №7 отдельная ссылка только на sdkmanager удовлетворила Buildozer, но в pythonforandroid/build.py на bb42398b проверяется наличие avdmanager. В изолированном SDK вызов `pythonforandroid.build.get_available_apis(sdk_dir)` повторил BuildInterruptingException. В scripts/prepare_android.sh перенесён весь комплект команд в cmdline-tools/latest, оставлена ссылка на sdkmanager для Buildozer, добавлена предварительная проверка списка API. Локально с имеющимися платформами без переустановки и старыми CLI 4.0.0 `bash -n`, `sdkmanager --version`, `avdmanager list target` и функция p4a прошли. Возвращены [34, 36]. Старый локальный комплект содержит метаданные tools и предупреждает о расположении. Результат на CLI GitHub проверить в следующей чистой сборке.

На локальном дереве при подготовке этого коммита `python -m pytest -q --junitxml=…` прошёл на FFmpeg 7.1.5 за 160,02 с, в контейнере с 6.1.1 за 124,52 с. Оба раза 133 из 133. После уточнения текста отказа повторены 15 тестов аудита. На 59d5e7d прошли scripts.ui_check, scripts.ui_transitions (Chromium), Bandit -ll, node --check, nbformat.validate и повторная генерация без diff. В копии проекта Gradle прошлой сборки `./gradlew help --no-daemon --offline --warning-mode all` выявил устаревающую запись namespace в шаблоне p4a. Для полной диагностики проверяется вывод assembleDebug.

## 29.12.2026 · подготовка повторного запуска

Медиа в `4e93917`. Поверх этого SHA изменены проверки CI. Команда `python -m pytest -q tests/test_audit.py` дала 15 из 15. В контейнере Ubuntu 24.04 с отключённой сетью прошло 22 из 22 по фильтру `-k "audit or report or exact_pin"`. Реальный pip-audit с пустым кешем получил 503 от тестового прокси при подключении к pypi.org, проверка завершилась с Incomplete audit. Проверены пустой, неполный, устаревший и испорченный отчёты, повтор пакета, подмена версии, тайм-аут и запись идентификатора при ненулевом коде.

В отдельном каталоге `python -m scripts.check_audit --run` для requirements.lock и `python -m scripts.audit_android` для ранее сохранённого docs/evidence/android.cdx.json проверили 8 и 17 пакетов. Оба завершились с кодом 1 из-за CVE-2026-137940, исправленные версии отсутствуют. Повторить на новой сборке. Пройдены `ruff check .`, `bash -n` для scripts/*.sh, `actionlint -no-color .github/workflows/*.yml` и проверка запуска sdkmanager через новую ссылку (локально 4.0.0). Проверка полного окружения SDK предстоит на GitHub.

## Исходная проверка архива

28 декабря 2026 · ветка feature/tz3 · код приложения `d276a52bf93502c8f61dd73308cabf99a5c8978c`. Это проверка диагностического варианта. Стабильная версия не подтверждена.

| Среда | Результат | Доказательство |
| --- | --- | --- |
| Регрессия Linux, Python 3.14.10 | 112 пройдено, 0 ошибок, 0 пропусков, 104,01 с при повторном прогоне из ZIP. Сохранены 59 исходных тестов, добавлено 53 | [JUnit XML](docs/evidence/pytest.xml) |
| Chromium 156.0.8078.79, Playwright, локальный Flask | Пройдено. RU/EN, две темы, ширина 320 px, четыре вкладки, смешанная очередь, повтор, ручная передача, пропажа кодека и проверка JS-моста | [Итог запуска](docs/evidence/chromium.txt) · [сценарий](scripts/ui_check.py) |
| Настольные кодеки | FFmpeg и FFprobe 7.1.5, Pillow 13.0.0 с JPEG, zlib и WebP. Синтетические входы | [Runtime ПК](docs/evidence/desktop-runtime.json) |
| Android, локальная компиляция | Сборка ARM64 debug успешна. Включённые в APK файлы UI и notebook совпадают с исходниками | [Статическая инспекция](docs/evidence/apk-inspection.txt) |
| Установка, Android WebView, реальные SAF и MediaStore | Не проверено. ADB не показал подключённых устройств, /dev/kvm отсутствует | [Матрица устройств](#устройства-и-среды) |
| Colab | Пройдены локальные проверки схем, worker и повторное выполнение ячеек с адаптером загрузки. Официальная сессия Google не запускалась | test_notebook_replay, test_schema_v2_partial_and_duplicates, test_colab_mixed_batch_and_no_local_engine |
| GitHub Actions | [Запуск №6](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832) на cc5e36b завершился с ошибкой. APK собран и проверен, выдача пропущена | [Инструкция](README_APK.md) |

**Счётчики разных проверок независимы.** [Матрица ТЗ](docs/ACCEPTANCE.md) содержит 81 из 112 подтверждённых сценариев. Остались 30 на Android и один в официальной сессии Colab. Один тест может покрывать несколько пунктов и наоборот. Статус конкретного требования приведён в [трекере](REQUIREMENTS_TRACKER.md).

## Включение патча QA-093 · 29.12.2026

Перед изменениями сохранён `126faa6`. Успешны проверка SHA-256 патча, `git apply --check` и побайтовая сверка четырёх изменённых файлов с проверенной копией. `python scripts/generate.py`, `ruff check .` и `git diff --check` прошли. Команда `python -m pytest -q tests/test_media_verification.py tests/test_tz3.py::test_verify_damaged_second_track tests/test_tz3.py::test_cancel_boundary tests/test_colab_worker.py::test_colab_worker_remux_preserves_stream_codec` дала 10 из 10 на Debian с FFmpeg 7.1.5 и 10 из 10 в Ubuntu 24.04 с FFmpeg 6.1.1 (в контейнере отключён только кеш pytest). ADB не обнаружил подключённых устройств. Старый APK ниже относится к исходной сборке до патча.

## Разбор журналов GitHub Actions от 28.12.2026

[BatchConv Android CI №6](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832) · `feature/tz3` · `cc5e36b0e9afac2db104295aedbab01601c7becd` · **failure**. Проверка 29.12.2026. Файлы журнала и ответы GitHub по шагам совпали. Проверены 43 записи ZIP и контрольные суммы архива. Доступны артефакты `checks` и `audit`. Исходные журналы и персональные данные в репозиторий не включены.

| Задание | Подтверждённый результат |
| --- | --- |
| [quality / minimal](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832/job/162034428341) | Успешная установка и импорт в минимальном окружении |
| [quality / tests](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832/job/162034427883) | Проверки Ruff и документов прошли. В JUnit 111 успешных тестов, 1 отказ, 0 пропусков. В `tests/test_tz3.py:642` тест `test_verify_damaged_second_track` не получил ожидаемый RuntimeError. FFmpeg и FFprobe 6.1.1-3ubuntu5. Шаги Bandit и Chromium после pytest не выполнялись |
| [quality / audit](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832/job/162034428566) | Код 1. Содержимое audit.json совпадает с [локальным отчётом](docs/evidence/desktop-audit.json). Единственная запись — Pillow 13.0.0, CVE-2026-137940. Список исправленных версий в этом отчёте пуст |
| [ARM64 diagnostic build](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832/job/162035356346) | Gradle и verify_android.sh успешно завершились. Аудит зависимостей APK обнаружил одну уязвимость и вернул код 1. Шаг загрузки APK пропущен |

В журнале сборки строки 36939 и 37176 подтверждают получение и проверку debug APK 1.4.0, versionCode 102410400, API 24–36, подпись v2 и 135 ELF с выравниванием 16 КиБ. Строки 37314–37316 относятся к последующему отказу аудита. Все 18 дистрибутивов Python совпали по имени и версии с [локальным SBOM](docs/evidence/android.cdx.json). Это согласуется с [локальной находкой](docs/evidence/android-audit.json) по Pillow, но отдельный Android-отчёт этого запуска не был выгружен. По одному журналу нельзя установить идентификатор Android-уязвимости или хеш собранного APK.

В `.github/workflows/build-android.yml` компиляция запускается и при ошибке Quality. Для выгрузки требуются успешные Quality и все предыдущие шаги сборки, значение `ANDROID_DISTRIBUTION_APPROVED=true` и событие вне pull request. Уже двух отказов достаточно для пропуска выгрузки. Значение переменной в этом запуске неизвестно. Проверки не отключались. Новый запуск после обновления Pillow всё равно потребует повторной проверки QA-093.

**Предупреждения.** Пять неудачных попыток найти готовые пакеты MarkupSafe, Pillow, PyJNIus, android и Kivy компенсированы сборкой из исходников. Эти модули обнаружены при инспекции. Версия NDK в журнале — 28c, совпадает с заявленной. SDK сообщил о нестандартном расположении cmdline-tools. В зависимостях отмечены устаревающие конструкции Cython. Gradle 8.14.3 предупреждает о несовместимости с Gradle 9.0. До обновления требуется запуск с `--warning-mode all` и проверка источника предупреждений (KI-12). Исполнение на Android не проверялось.

Сверка выполнялась через `gh api` для заданий и артефактов запуска, `gh run download 52384868832`, чтение JUnit XML и audit.json, `python scripts/check_progress.py` и `git diff --check`. В регламенте теперь явно требуется полностью успешный GitHub Actions для точного коммита кандидата.

### QA-093 · воспроизведение 29.12.2026

Проверены две установки FFmpeg с FFprobe на Linux x86_64. В изолированном контейнере Ubuntu 24.04 установлен тот же пакет 6.1.1-3ubuntu5, что и в журнале GitHub. На Debian установлен 7.1.5-0+deb13u1. Код в cc5e36b и 087e410 одинаковый. Команда `python -m pytest -q tests/test_tz3.py::test_verify_damaged_second_track` воспроизвела ошибку на 6.1.1 и прошла на 7.1.5.

Каждая версия создала по одному двухсекундному MKA с двумя потоками FLAC. В копии каждого файла 128 байт внутри предпоследнего пакета второй дорожки заменены нулями. Первая дорожка декодируется. Обе установки проверили **те же четыре файла**, чтобы отделить эффект декодера от версии, создавшей образец.

| Вход | Исходная проверка 6.1.1 | Исходная проверка 7.1.5 | Экспериментальная проверка 6.1.1 и 7.1.5 |
| --- | --- | --- | --- |
| Два целых файла | Приняты оба | Приняты оба | Приняты оба |
| Две копии с повреждением | **Ошибочно приняты обе** | Обе отклонены | Обе отклонены |

В обоих случаях FFmpeg 6.1.1 выводит `invalid residual` и `decode_frame() failed` в stderr, но с `-xerror` возвращает код 0. Версия 7.1.5 для тех же файлов возвращает 183. Функция `verify_media_output` в batchconv/converters.py при проверке декодирования отбрасывает stderr и полагается на код завершения. Это позволяет пропустить повреждение на данном этапе. Запуск на Android с его версией FFmpeg этим опытом не проверялся.

**Вариант исправления проверялся на отдельной копии.** При `-v error` сообщения читаются порциями без хранения исходного текста. Учитываются как ошибки декодирования, так и ненулевой код завершения. Дополнительная проверка CRC выявляет повреждения, при которых меняются два бита, а файл ещё удаётся декодировать. Одного `-err_detect crccheck+explode` на версии 6.1.1 оказалось недостаточно.

Первый вариант отклонил целый MKV в test_colab_worker_remux_preserves_stream_codec. На каждой установке результат был 117 из 118. При записи декодированных кадров в null округление разных временных меток до одного значения вызывало диагностическое сообщение о DTS. Во втором варианте только для проверки заданы `-fps_mode:v passthrough` и `-enc_time_base:v 1:1000000`. Сам видеофайл не изменяется.

**Результаты эксперимента с патчем BatchConv-QA-093.patch** (SHA-256 `320b5958d2adfc1195bbb9a3e0bae97e22ed55433bf4b089310e5d80e65b1ef4`). База — `087e410`. Изменены только в эксперименте batchconv/converters.py, colab/BatchConv_Encoder.ipynb, tests/test_tz3.py и tests/test_media_verification.py. На момент эксперимента патч был передан отдельно. На базе `126faa6` он включён в ветку.

| Проверка экспериментальной копии | Результат |
| --- | --- |
| Ubuntu 24.04, FFmpeg 6.1.1, `python -m pytest -p no:cacheprovider -q` | 118 успешных, 0 ошибок, 0 пропусков, 112,08 с |
| Debian, FFmpeg 7.1.5, `python -m pytest -q` | 118 успешных, 0 ошибок, 0 пропусков, 138,96 с |
| Chromium, `python -m scripts.ui_check` и `python -m scripts.ui_transitions` | Оба пройдены |
| `ruff check .`, `bandit -r batchconv main.py colab -ll` | Пройдено. Bandit не сообщил замечаний уровня Medium и выше |
| `git apply --check`, применение в чистой распаковке, `python scripts/generate.py`, `nbformat.validate` | Пройдено, четыре файла совпали с проверенной копией. Для nbformat использовано отдельное окружение с пакетом 5.11.1 |

Дополнительные проверки включают две битовые ошибки в одном пакете FLAC, нулевой код выхода при сообщении декодера, 2 МиБ диагностического вывода, ненулевой код без сообщения, отмену и тайм-аут. Удаление временных данных при отмене проверено существующими тестами. В этом эксперименте не проводилась сборка для Android и проверка в GitHub Actions.

## Локальная регрессия до запуска №6


Команды выполняются из корня проекта. Для регрессии использована чистая распаковка `git archive` из d276a52 и повторно из 4f3d9c1. Пути отчётов ниже относительные, в комплекте сохранены обезличенные результаты.

| Команда | Результат |
| --- | --- |
| `python -m pip install --require-hashes -r requirements.lock`, `python -m pip check` | Чистая минимальная установка, импорт API, Flask и PIL успешен |
| `python -m pip install --require-hashes -r requirements-dev.lock`, `python -m pip check` | Чистая тестовая установка с jsonschema и Playwright успешна |
| `ruff check .`, `node --check ui/app.js`, `bash -n` по каждому scripts/*.sh | Пройдено. Ранее было 19 замечаний Ruff |
| `python scripts/generate.py` и сравнение SHA-256 UI и notebook, `nbformat.validate` | Повторная генерация не изменила данные. Структура блокнота корректна |
| `python -m pytest -q --junitxml=reports/tests.xml` | 112 из 112. В XML удалено имя узла |
| `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check` | Пройдено на ПК. Снимки README сделаны со сгенерированными тестовыми файлами |
| `bandit -r batchconv main.py colab -ll -f json -o reports/bandit.json` | [0 замечаний Medium и выше](docs/evidence/bandit.json), в том числе устранён B608. Проверка не утверждает отсутствие низкоприоритетных находок |
| `actionlint -no-color .github/workflows/*.yml` | Пройдено локально. Проверку окружения GitHub runner это не заменяет |
| `buildozer -v android debug`, `bash scripts/verify_android.sh debug` | Успешно. Хост сборки Linux x86_64 с Python 3.12 и Java 17. В GitHub workflow Python 3.14. Встроенный в Android Python по рецепту 3.14.2 |
| `pip-audit --require-hashes -r requirements.lock -f json -o audit.json` | **Не пройдено**. В [8 зависимостях ПК](docs/evidence/desktop-audit.json) найдено CVE-2026-137940 для Pillow 13.0.0 |
| `python -m scripts.audit_android` после проверки APK | **Не пройдено**. Та же запись в [17 установленных пакетах PyPI](docs/evidence/android-audit.json). Модуль android 1.0 поставляет p4a. Аудит PyPI не охватывает нативный C/C++ и Gradle |

В отчётах аудита список исправленных версий для CVE пуст. Исключений нет. Проверки остаются обязательными. Для повторения сборки на чистой машине и создания переменной RUNNER_TEMP см. [README_APK.md](README_APK.md).

## Диагностический APK

| Поле | Значение |
| --- | --- |
| Имя | batchconv-1.4.0-arm64-v8a-debug.apk |
| SHA-256 файла | `daf39e9afb731f28f29ccfae59962c2bd81a18ba068754e04f425de243ab7fb4` |
| applicationId, versionCode | org.batchconv.batchconv, 102410400 |
| Подпись | apksigner verify, v2, Android Debug. Совместимость с ключом владельца не устанавливалась |
| ABI и API | arm64-v8a, minSdk 24, targetSdk 36 |
| Манифест | INTERNET, allowBackup=false, extractNativeLibs=true, networkSecurityConfig указан |
| ZIP и ELF | zipalign -c -P 16 -v 4 пройден. 135 ELF, включая вложенные модули, PT_LOAD 0x4000. Среди прямых NEEDED не обнаружено отсутствующих зависимостей относительно комплекта библиотек и NDK API 24 |
| Состав | [CycloneDX](docs/evidence/android.cdx.json) содержит 18 дистрибутивов Python и хеши ELF. Flask 3.1.3, Pillow 13.0.0, Kivy 2.3.2, PyJNIus 1.7.0. Найдены _imaging, _webp, _sqlite3, FFmpeg и FFprobe |
| Ограничение | Выравнивание и наличие библиотек не доказывают запуск. Бинарник не является подписанным владельцем кандидатом |

При первой компиляции обнаружена зависимость libwebp от libsharpyuv. В рецепт добавлена недостающая библиотека. После обновления рецепта QA-009 повторён на чистом дереве нативной сборки и с повторным использованием нового комплекта. Для передачи выбран APK чистой сборки.

## Воспроизведённые ошибки и исправления

- Базовый архив на Python 3.12.14 дал 58 успешных тестов и отказ импорта jsonschema. После добавления тестового lock все исходные проверки сохранены.
- Сбой при повороте −90° воспроизводился в нормализации углов. test_real_rotation и test_real_silent_hd проверяют повёрнутые файлы.
- Преждевременный статус при превышении размера результата обнаружен в регрессии. Очистка выполняется до показа терминального состояния. Повторный набор прошёл.
- test_low_space_after_first_pass проверяет недостаток свободного места перед вторым проходом, отсутствие частичного файла и успешный повтор. test_verify_damaged_second_track локально на FFmpeg 7.1.5 подтверждает отказ при повреждении второй дорожки, когда первая декодируется.
- Первый APK сохранял allowBackup=true. Проверяемый экземпляр собран повторно с false. Проверка манифеста теперь контролирует этот флаг.
- В браузере воспроизведены потеря ответа принятого POST, обрывы опроса, запоздалый ответ A после выбора B, двойной запуск, выбор 21 файла, загрузка ZIP и две попытки энкодера с одним исходником.
- Проверки отказа подписи, неправильного package и ABI используют специально подготовленные отчёты. Проверка собственного APK выполнялась отдельными реальными инструментами Android SDK.

## Устройства и среды

| Конфигурация §33 | Статус | Что фиксировать |
| --- | --- | --- |
| Samsung Galaxy A05s SM-A057F, Android 15 | Не проверено | Версия WebView, RAM, место, старт в авиарежиме, 4K и нагрев |
| API 24 | Не проверено | Минимальная версия, синтаксис JS, запуск и выбор файла |
| API 28 и 29 | Не проверено | Отмена создания документа, очередь сохранений, переход на MediaStore |
| API 33 и 34 | Не проверено | Работа без широкого доступа к файлам, возврат из фона |
| API 35 и 36 | Не проверено | Системные панели, клавиатура, жесты, обновление и восстановление |
| ARM64 со страницами 4096 и 16384 | Не проверено | Фактический PAGE_SIZE, открытие, декодирование, экспорт и повтор |
| Устройство с ограниченными кодеками | Не проверено | Доступность режимов, явный выбор альтернативы, причины отказов |
| Официальная сессия Colab | Не проверено | Ручная загрузка JSON и исходников, скачивание и открытие результата |

Для каждого нового испытания запишите QA-ID, дату, commit, вариант, ABI, хеш APK, модель, API, версию WebView, размер страницы, свободную память и место. Укажите синтетический образец и его SHA-256, разрешение, частоту, дорожки, язык, тему, настройки и исполнитель. Сохраните ожидаемое и фактическое поведение, время, размеры, остаточные файлы, обезличенное доказательство и следующее действие. Владельцу не следует удалять установленное приложение ради теста.

## Проверка документов после возобновления

`python scripts/check_progress.py verified/*.apk` подтвердил идентификаторы, статусы и связь отчётов с приложением. На отдельной временной копии проверены отказы при неизвестном номере, недопустимом статусе, повторном ID, расхождении с матрицей и подмене APK. При первой настройке отрицательного теста заменили слово в легенде. После исправления тестового примера заменялась ячейка статуса и все пять некорректных вариантов были отклонены. Ruff, bash -n и actionlint прошли. В workflow путь к APK не передаётся, так как там проверяется новый экземпляр.

Для доработки сверки профилей выполнены `python -m pytest tests/test_frontend_security.py tests/test_formats.py -q` (10 из 10) и `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check` (пройдено). Пропажа AAC и отказ сохранения пары воспроизводятся через контролируемые ответы. Отдельно проверены MIME JPEG, MP3, Ogg и MKV при выборе Colab. Этот тест проверяет JS-контракт и не запускает Java.

## Контрольные прогоны после расширения трекера

В tests/test_tz3.py добавлены семь проверок миграции и отката, очереди, гонок, работы без FFmpeg, размеров потока и отказа невалидных схем. Второй запуск из четырёх тестов проверил подмену результата декодируемым файлом неверного размера, реальный 4K со звуком в двух ориентациях и круг при SAR 16:15. Обе группы пройдены. Изменённая страница из 8ed600d пересобрана и проверена по байтам в assets/private.tar.

Команда `python -m scripts.target_check` выполнила два двухпроходных задания с одинаковым [синтетическим источником](docs/evidence/target-size.json) в локальном worker. AVI с шумом, 800×500, 25 кадров/с, 8 секунд, без звука, 120 015 270 байт. Цель 25 000 000 байт. Быстрый режим дал 20 731 563 байта (−17,07%), сбалансированный — 21 494 725 байт (−14,02%). В обоих случаях проверка H.264 прошла, предупреждение о выходе за ±5% присутствовало. На этом искусственном материале попасть в диапазон не удалось. Дополнительные измерения на двухминутных роликах приведены ниже.

Проверка статистики перед вторым проходом охватывает libx264 и MPEG-4, отсутствие и обрыв .log и повторную попытку. Пройдено 11 связанных проверок. Ещё 5 тестов проверили выбор видеопотока при обложке, временные метки 30000/1001 и VFR, импульсы аудио и политики PQ/HLG. В первом эксперименте FFprobe не обнаружил transfer у двух подготовленных примеров. Признаки записаны в параметры x264, обе метки независимо подтверждены при повторе. Общий результат группы после исправления входов — 5 из 5. Эти синтетические пробы не измеряют субъективное качество HDR.

## Дополнительная приёмка после fda2f81

Исходный код приложения остался на d276a52. В последующем этапе менялись только тестовые сценарии и документация.

### QA-005 и QA-008

- В изолированный локальный Docker-образ включены CPython 3.14.10, библиотеки загрузчика, минимальные зависимости requirements.lock и исходники. FFmpeg и FFprobe в образе отсутствуют. Запуск без сети, с файловой системой только для чтения и временным диском 320 МиБ. При первой попытке непривилегированному пользователю был недоступен каталог /tmp. После задания режима 1777 для tmpfs команда `python -B -m scripts.no_media_check` прошла. PNG 47×53 преобразован в JPEG и декодирован. Локальные профили звука и видео отсутствуют, API сообщает ffmpeg_unavailable.
- Для имитации недоступного PyPI заданы пустой кеш и неработающий локальный прокси в отдельном процессе. Команда аудита из Quality завершилась с кодом 1 при подготовке pip. Повторная проверка `pip-audit --require-hashes --no-deps --disable-pip --timeout 2 -r requirements.lock -f json -o audit.json` завершилась с кодом 1 при запросе сведений о первом пакете. Отчёт не появился ни в одном из случаев. Дополнительная команда применялась только к тесту сбоя. В CI остаётся полный аудит, signed-release зависит от Quality. Проверка самого GitHub runner для QA-008 ещё нужна.

### QA-085 · двухминутные образцы

Один и тот же код `scripts.target_check.measure` использован для локального запуска worker с двумя новыми источниками. Каждый запуск заново кодирует исходник в два прохода. [Измеренные размеры и SHA-256](docs/evidence/target-motion.json) относятся к синтетическим роликам с движением и звуком.

| Кадр, 25 кадров/с | Вход, байт | Быстрый режим, байт | Сбалансированный, байт |
| --- | --- | --- | --- |
| 960×540 | 113 408 709 | 24 334 192 (−2,66%) | 24 327 384 (−2,69%) |
| 1280×720 | 119 760 199 | 24 343 847 (−2,62%) | 24 342 595 (−2,63%) |

Для воспроизведения из корня с FFmpeg 7.1.5 используйте фрагмент ниже. Идентификаторы контейнера MKV могут менять хеш при повторной генерации.

```python
import hashlib
import subprocess
import tempfile
from pathlib import Path
from scripts.target_check import measure

for resolution in ("960x540", "1280x720"):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        source = folder / "motion.mkv"
        args = (
            f"ffmpeg -nostdin -y -v error -f lavfi -i testsrc2=size={resolution}:rate=25:duration=120 "
            "-f lavfi -i sine=frequency=440:sample_rate=48000:duration=120 "
            "-c:v mpeg2video -b:v 7850k -c:a aac -b:a 128k -ac 2"
        )
        subprocess.run([*args.split(), str(source)], check=True)
        with source.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        for preset in ("fastest", "balanced"):
            data = measure(source, folder, source.stat().st_size, digest, preset)
            data.update(resolution=resolution, duration_s=120, audio=True)
            print(data)
```

Все четыре результата в диапазоне 23,75…26,25 МБ. На восьмисекундном шумовом файле предупреждение корректно показано в обоих режимах. Проверка подтверждает сценарий приблизительного размера из §22.5 на ПК. Строгое ограничение сверху в нём не предусмотрено. Нужны пробы с пользовательским видео на Android.

### Интерфейс, управление и очередь

Команда `CHROMIUM=/usr/bin/chromium python -m scripts.ui_transitions` прошла все семь дополнительных сценариев. [Вывод проверок](docs/evidence/extra-checks.txt). Испытание использует временную рабочую папку и реальные задания FFmpeg. Для воспроизводимости в тесте ограничена скорость чтения входа ключом -re. Состояния задач и статистика получены от приложения.

- QA-051, 057 и 058 проверили один рабочий каталог после двойного нажатия, тот же процесс при продолжении, паузу более двух секунд без её добавления в ETA, остановку дочернего процесса и кнопку повтора.
- QA-065 выполнил три задания с правильными PNG, одно с повреждённым изображением и отмену конвертации видео. Сверены счётчики и три файла ZIP.
- QA-101 и 102 охватили перевод вкладок, настроек, описания режима и карточки анализа, а также смену языка во время паузы и после успеха с проверкой процентов и номера задания.
- QA-105 прошёл 16 сочетаний вкладки, языка и темы при 320 px. Первая версия теста сочла выход глифов H1 на 4 px за высоту строки обрезанием. Измерение показало overflow visible у этих заголовков. После уточнения тест сверяет границы текста с обрезающими элементами и соседним блоком, проверяет горизонтальные границы, прокрутку и попадание в активные кнопки. Стиль приложения не менялся. Проверка доступности TalkBack и системных элементов Android остаётся отдельной.

## QA-009 · повторная проверка из ZIP

Проверен архив коммита 4f3d9c1. После этой проверки менялись только отчёты и подтверждения. Отдельная распаковка для тестов прошла pip check, compileall, 112 проверок pytest за 104,01 с без ошибок и пропусков, scripts.ui_check и scripts.ui_transitions в Chromium. Ранее на d276a52 те же 112 тестов заняли 110,34 с. В JUnit сохранён более поздний результат.

В другой новой папке использованы установленные JDK, SDK, NDK, Buildozer, p4a закреплённой версии и исходные архивы зависимостей. Каталоги нативной компиляции build и dists заранее отсутствовали, ccache отключён. В кеше исходников присутствовали libwebp 1.1.0 и 1.6.0. Хеш архива 1.6.0 совпал с рецептом. Версия в установленном libwebp.pc — 1.6.0. Автоматически скомпилированы libwebp.so, libwebpdecoder.so, libwebpdemux.so, libwebpmux.so и libsharpyuv.so.

Дважды выполнены `buildozer -v android debug`, `bash scripts/verify_android.sh debug` и `sha256sum -c SHA256SUMS` из verified с отдельной отметкой начала каждой сборки. Первая сборка вместе с проверкой заняла около 23 минут 22 секунд, вторая — 29 секунд. Оба APK прошли проверку. [Сравнение сборок](docs/evidence/android-builds.json) показывает одинаковые имена и версии 18 дистрибутивов Python, одинаковые SHA-256 всех 135 ELF, включая вложенные модули, и разные хеши APK целиком. Упаковка не доказана как побайтово воспроизводимая. Содержимое UI и notebook обоих APK сопоставлено с исходниками. Аудит 17 пакетов PyPI из чистой сборки снова завершился кодом 1 по KI-01. Сборку и результаты исполнения на устройстве учитывать отдельно.
