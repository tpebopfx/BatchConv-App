# Передача работы

## KI-37…41 · результаты повторной проверки · BLOCKED по KI-01 · 02.01.2027

Ветка `feature/android-job-notification`, проверенный код [1f89b4667f301bd37b9b429311e0823659d72ebc](https://github.com/tpebopfx/BatchConv-App/commit/1f89b4667f301bd37b9b429311e0823659d72ebc). [GitHub Actions №28](https://github.com/tpebopfx/BatchConv-App/actions/runs/53266050985) завершился с ошибкой аудита. В docs/evidence/recheck-n добавлены JUnit, инвентаризация, результаты сверки и команды воспроизведения. В docs/evidence/s214 добавлен тест смешанной истории. Обновлены KNOWN_ISSUES.md и REQUIREMENTS_TRACKER.md. Код приложения и workflow после проверки не менялись. В docs/evidence/s216/queue_stress.py сохранён использованный сценарий из ветки структуры.

Прошли 428 тестов из 428 на Linux и те же 428 в GitHub, без пропусков. Сборка ARM64 debug и все пять этапов инспекции APK прошли. Оба аудита выявили только CVE-2026-137940 в Pillow 13.0.0. Шаг загрузки APK пропущен. На временной копии проверены 172 целевых теста и все 448 случаев из двух наборов. Полный протокол и ограничения — [KI-37…41](docs/evidence/recheck-n/README.md). Физический Android и реальный Colab не проверялись. Подробности в [протоколе](TEST_REPORT.md).

При выходе исправленной Pillow сначала вернуться к кандидату 1.4.0 в feature/tz3. Сверить рецепт и блокировки зависимостей, повторить чистую сборку, проверки изображений и оба аудита. Для нынешних веток до объединения заново сверить manager.py и ui_transitions.py, совместить документацию вручную и проверить общий SHA. Сохранить проверки физического Android, подписания и лицензий. На телефоне проверить прогресс конвертера и управление из шторки по NTF-01…04. См. [открытые проблемы](KNOWN_ISSUES.md).

## KI-39 · совместимость с историей v1 · 02.01.2027

В [Actions №26](https://github.com/tpebopfx/BatchConv-App/actions/runs/53213547356) для d44f2c9a9c5b8bf62b7b335637aec4aa2989e22c прошли 426 тестов, упал test_migration_preserves_v1_and_rolls_back. При исправлении KI-39 запрос стал требовать output_name даже у сокращённой базы v1. В batchconv/storage/database.py восстановлено чтение имеющихся столбцов. Повреждённый UTF-8 проверяется при разборе метаданных каждой записи. Схема и файлы пользователя не менялись. В tests/test_database.py добавлена проверка кириллицы, эмодзи, постраничной выдачи и восстановления после повторного открытия старой БД.

После правки прошли 58 тестов без пропусков. Команда — `python -m pytest -q tests/test_stabilization.py tests/test_database.py tests/contracts/test_storage.py tests/test_jobs.py tests/test_tz3.py::test_migration_preserves_v1_and_rolls_back`. Пройдены `ruff check .` и `git diff --check`. Подробности в [протоколе](TEST_REPORT.md).

Следом провести полную регрессию и запустить Android CI на исправленном SHA. Дождаться обоих аудитов. KI-01 остаётся открытым, ветки не объединять. См. [открытые проблемы](KNOWN_ISSUES.md).

## Повторная проверка · KI-37…41 · 01.01.2027

Снимок feature/android-job-notification до исправлений — 94970a6dc6e72eb6e67b958369692304984aaaa0. ZIP сверен побайтно с Git, SHA-256 8f5b422ad1a2d44974d90e5eeedd41258ef58fa3310a79fa57dac6fc6f1f0702. Исправлены поиск FFprobe и обработка ошибок очереди в batchconv/jobs/manager.py, чтение SQLite и проверка результатов в batchconv/storage/database.py и results.py, сброс устаревших кнопок в ui/js/core/jobs.js. Добавлены проверки в tests/test_stabilization.py и scripts/ui_transitions.py.

Все десять новых случаев pytest выявили дефекты до исправлений. В Chromium после удаления задания воспроизведены активные кнопки для записи, которой уже нет. После исправления прошли 56 связанных тестов и проверка переходов Chromium. Каталог Android имитировался на Linux с настоящим FFprobe. Физический телефон не использовался. Подробности в [протоколе](TEST_REPORT.md).

Проверить полную регрессию из чистого снимка и результат Android CI для нового SHA, включая оба аудита. Ветки не объединять. После исправления Pillow приоритет сохраняется за 1.4.0 в feature/tz3. См. [открытые проблемы](KNOWN_ISSUES.md).

## Итог NTF-01 · KI-36 исправлена, выпуск заблокирован KI-01 · 01.01.2027

Проверенный SHA ветки feature/android-job-notification — ebe4b85d51f22761978276f2ab886c89e01bb2ae. [GitHub Actions №24](https://github.com/tpebopfx/BatchConv-App/actions/runs/53207293592) завершён с результатом failure. Сверены ветка, head_sha и контрольные суммы отчётов. После этого SHA изменялись только документы, проверки Gradle на стенде Robolectric и отчёты в docs/evidence/ntf. Приложение, сборка APK и workflow остались прежними.

Все 417 тестов прошли как локально, так и в GitHub. GitHub собрал и проверил ARM64 debug APK. Оба аудита заблокированы единственной находкой — CVE-2026-137940 в Pillow 13.0.0. Шаг загрузки APK пропущен. [Сводка и методика](docs/evidence/ntf/ki36/README.md). NTF-01…03 сохраняют статус IMPLEMENTED. Физический Android и Google Colab не проверены. Подробности в [протоколе](TEST_REPORT.md).

Не повторять сборку №24 без изменений. После выхода совместимой исправленной Pillow приоритет у 1.4.0 в feature/tz3. Для веток структуры и уведомлений повторить оба аудита и всю регрессию после обновления. Перед интеграцией заново сверить документы, см. ниже. Для NTF-04 нужен [сценарий на устройстве](docs/NOTIFICATION_QA.md), в том числе NTF-02e. Ветки не объединялись, релиза нет. См. [открытые проблемы](KNOWN_ISSUES.md).

## KI-36 · проверка на Linux и стенде Android · 01.01.2027

Проверен коммит ebe4b85d51f22761978276f2ab886c89e01bb2ae в feature/android-job-notification. Изменены материалы в [docs/evidence/ntf/ki36](docs/evidence/ntf/ki36/README.md), тестовый проект docs/evidence/ntf/robo и журналы. После исправления изменялся только стенд Robolectric и отчёты. ZIP проверяемого кода содержит 424 файла, SHA-256 71c2306c5b5912c82ae9f4292eb69c5c517240598f1de5dcfc8c5e4d95f980eb.

В локальной распаковке прошли все 417 тестов и четыре сценария Chromium. 129 выборочных тестов с дополнительными проверками структуры также прошли. Сверены независимые результаты GitHub для 417 случаев. В локальном APK проверены состав, 40 снимков и 20 тестов на извлечённом байткоде. На стенде API 24/28/33/35 прошли все 13 сценариев. KI-01 остаётся открытой. Подробности в [протоколе](TEST_REPORT.md).

Дождаться окончания [GitHub Actions №24](https://github.com/tpebopfx/BatchConv-App/actions/runs/53207293592) через gh run view 53207293592. Сверить головной SHA, отчёты о составе APK и аудит. Повторно запускать сборку не нужно. Перед объединением повторить анализ общих файлов, описанный ниже. Приложение на устройстве ещё не проверено. См. [открытые проблемы](KNOWN_ISSUES.md).

### Перенос после снятия ограничений

Временные копии файлов сравнивались командой `git merge-file -p` относительно 34be19c для снимков 2f4c10e и ebe4b85. Исходники и тесты не имеют общих изменённых файлов. Восемь из девяти общих документов требуют ручной сверки. См. поле overlap в [локальной сводке](docs/evidence/ntf/ki36/local.json). Конкретные коммиты могут измениться к моменту интеграции.

1. Когда объединение будет разрешено, повторить сравнение с актуальными SHA. В ARCHITECTURE.md и docs/S2_1.md сохранить правила слоёв, разделение кода уведомлений и результаты S2.1.6–7. В ROADMAP.md сохранить приоритет первого релиза.
2. Объединить записи CHANGELOG.md, KNOWN_ISSUES.md и TEST_REPORT.md с привязкой к исходным SHA. Оба отчёта Android оставить раздельными. В REQUIREMENTS_TRACKER.md текстовый конфликт не возник, но вручную проверить статусы NTF и номера доказательств.
3. Обновить HANDOFF.md и DEVELOPMENT_STATUS.md по новому кандидату. Сохранить историю проверок. Повторить все тесты и два аудита, собрать точный коммит в GitHub, выполнить NTF на устройстве. Сервер в приложение не включать.

## NTF-01 · устранение преждевременных 100% · KI-36 · 01.01.2027

Снимок feature/android-job-notification до правки — 53a594a520555fb64bb0adb6a43aaa0812b36ba5. Все 424 файла ZIP сверены с Git, SHA-256 17046af64fd72a9873ec2b5d8626be331649baf7edcc2cdc8a19d72fc4296c03. В batchconv/services/notifications.py исправлено округление дробного прогресса для шторки. Обработка и значения API сохранены. Добавлены проверки в tests/test_notifications.py и tests/test_tz3.py, уточнены сценарий устройства и журналы.

Восемь новых случаев до исправления показали 100% при неполном прогрессе. После исправления в рабочей копии прошли 32 целевых теста pytest и Ruff. Отдельно воспроизведены шесть случаев с настоящим FFmpeg на синтетическом ролике 128×72, 60 кадров/с, 16 с. В обоих инструментах при проверке файла 99,5% передаются в уведомление как 99%. Испытаны успех, отмена и искусственная ошибка проверки. Android-мост заменён тестовым приёмником. Подробности в [протоколе](TEST_REPORT.md).

Далее проверить точный коммит исправления в чистой распаковке, GitHub Actions и на модели службы. Сверить с тестами структуры из 2f4c10e в отдельной копии. Сохранять независимость веток. NTF-04 требует телефона, KI-01 остаётся открытой. См. [открытые проблемы](KNOWN_ISSUES.md).

## Уведомления Android · итоги проверки · 01.01.2027

Последний проверенный код в feature/android-job-notification — [1c3c659](https://github.com/tpebopfx/BatchConv-App/commit/1c3c659255f2aaabff84881c01e90232248c0c86). Включает S2.1.5 от 34be19c, наблюдатель заданий Python, Android-службу, действия очереди и проверки APK. После испытаний добавлены материалы в docs/evidence/ntf, [сценарий для устройства](docs/NOTIFICATION_QA.md), обновлены README, план, трекер и отчёты. Код приложения с момента проверки не менялся.

В чистом снимке кода прошли 409 тестов pytest без пропусков, четыре сценария Chromium и проверки JVM. Совпали 40 из 40 снимков интерфейса. Локальный ARM64 debug APK проверен с повторным использованием нативных библиотек. Отдельно прошли 13 тестов Robolectric на API 24, 28, 33 и 35. См. [сводку](docs/evidence/ntf/report.json) и [JUnit](docs/evidence/ntf/tests.xml). Оба аудита блокирует KI-01. Подробности в [протоколе](TEST_REPORT.md).

NTF-01…03 остаются IMPLEMENTED. Для NTF-04 нужен телефон с ARM64, в первую очередь Galaxy A05s. Проверить разрешение, кнопки, переход между заданиями, экран блокировки и завершение службы. Отдельно в feature/s2-1-structure следующий этап S2.1.6 от 630c9d2. До S2.1.7 и проверки точного SHA в GitHub Actions ветки не объединять. Стабильный выпуск не подтверждён. См. [открытые проблемы](KNOWN_ISSUES.md).

## NTF-01…03 · локальное уведомление · 01.01.2027

После 6e32bdd добавлены JobNotice, JobNotifier и ProcessingService в android_src, значок android_res, подключение main.py, BatchConvBridge.java и buildozer.spec. Обновлены ui/js/core/jobs.js и оба инструмента, проверка APK, scripts/test_transfers.sh, ui_transitions.py и проверки Python и JVM.

В локальной пробной сборке старый проверяющий отклонил 5 новых разрешений. В scripts/check_android_apk.py проверяется точный набор, класс службы, отсутствие отдельного процесса, exported=false, stopWithTask и маска 0x2001. При проверке тестовых отчётов старый пример ABI отвергался раньше из-за отсутствия разрешений. Исправлена фикстура, исходное требование проверки ABI сохранено. Повторно прошли 34 теста уведомлений и APK, bash scripts/test_transfers.sh и python -m scripts.ui_transitions с реальным процессом и имитацией моста. В тесте отменены активная и отправляемая задачи, третья не отправлена, новая серия прошла. Диагностический APK прошёл проверку состава по новому перечню. Оба аудита указывают KI-01. Подробности в [протоколе](TEST_REPORT.md).

Далее прогнать полную регрессию и сборку на точном коммите. Для Android и NTF-04 нужна проверка на устройстве. Ветки не объединять. См. [открытые проблемы](KNOWN_ISSUES.md).

## NTF-01…02 · источник состояния · 01.01.2027

После 7ae3040 добавлен наблюдатель services/notifications.py, снимки текущей работы в jobs/manager.py и тесты в tests/test_notifications.py, tests/test_tz3.py. Событие после принятия будит наблюдатель без опроса пустой очереди. Способ управления тот же JobService.control, что и в HTTP API. Передаются только ID, модуль, статус, прогресс и допустимые команды.

ruff check . и 14 проверок python -m pytest -q tests/test_notifications.py tests/test_tz3.py -k 'notification or batch_cancel or disabled_controls or monitor_idle or control_first_pass' прошли. В двух сценариях использован реальный процесс FFmpeg при подмене приёмника уведомлений. Из 34be19c собран локальный диагностический APK с готовыми нативными зависимостями, scripts/verify_android.sh debug прошёл для 91 модуля и 57 лицензий. Сборка пока без уведомления. Подробности в [протоколе](TEST_REPORT.md).

Далее подключить приёмник Android и разделить команды по заданию и текущему состоянию. Проверить разрешения, сценарии JVM и конвертер с частично отправленной серией. Сборку с уведомлениями и устройство ещё не проверяли. См. [открытые проблемы](KNOWN_ISSUES.md).

## NTF · границы дополнения №5 · 01.01.2027

Для отдельной функции создана feature/android-job-notification от 34be19c. Обновлены docs/TECHNICAL_SPEC.md и REQUIREMENTS_TRACKER.md. Структурирование S2.1.5 остаётся в родительской ветке.

Исходные проверки Linux. Прошли 41 тест API и ресурсов, ruff, 40 сравнений снимков и четыре сценария Chromium. Идёт полная регрессия 34be19c и проверка сборки из локальной среды. Подробности в [протоколе](TEST_REPORT.md).

Далее связать уведомление с локальными снимками очереди, добавить закрытую службу Android, кнопки и проверку APK. Реального устройства нет. Ветки не объединять. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.5 · модули интерфейса · 01.01.2027

Проверенная база 5e3c92d, 379 файлов, SHA-256 ZIP 8e59ecd7d8b8247b496ebd055eaad808635658817bd8c845eddfce0257fd86b5. Разделены ui/app.js и style.css, добавлены ui/js и ui/styles. Обновлены index.html, messages.json, scripts/ui_*, quality.sh, проверка состава APK, tests/test_frontend_security.py и tests/contracts/test_ui_assets.py.

Из 40 снимков Chromium до и после переноса совпали 40. Команда PYTHONPATH=. python docs/evidence/s215/compare_views.py выполняется из двух распаковок одним и тем же скриптом. Прошли ruff check ., проверка синтаксиса Node, 41 проверка pytest API, ресурсов и упаковки, scripts.ui_addendum с отказом записи на ПК и имитацией моста. Упаковку и WebView нужно проверить отдельно. Подробности в [протоколе](TEST_REPORT.md).

Далее полная проверка ZIP и Android. По поручению владельца от этого шага выделить feature/android-job-notification для уведомления активной задачи. Зафиксировать проверенный SHA обеих веток. Не сливать ветки. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.4 · итог проверки на Linux · 01.01.2027

Ветка feature/s2-1-structure. Проверен [код efd0827](https://github.com/tpebopfx/BatchConv-App/commit/efd0827e1009deb5d22f94d838fe723d7e1f6996). После 67e9644 разделены batchconv/api/, storage/{database,schema,imports}.py, обновлены jobs/manager.py, services/jobs.py, совместимые импорты, tests/contracts/, tests/test_database.py и tests/test_tz3.py. Устранены KI-33…35. Версия БД, пути, 24 правила Flask, интерфейс и заданные форматы сохранены. В итоговом коммите добавлены отчёт и сценарии проверки в docs/evidence/s214, обновлены план и заметки.

Из чистого архива запущены 384 теста pytest. Все прошли без пропусков. Успешны также проверки в Chromium, на JVM, без FFmpeg и при нехватке ресурсов. Сравнение с базой S2, совместное чтение с 67e9644, нагрузка SQLite, автономные ячейки и отдельная проверка S3 с d437540 прошли. Аудит requirements.lock заблокирован KI-01. GitHub Actions и APK для этого кода, физический Android и Google Colab не проверены. Подробности в [протоколе](TEST_REPORT.md).

Далее S2.1.5 в той же ветке. Сначала проверить Pillow и сохранить снимок, затем зафиксировать порядок загрузки UI и поведение моста, навигации, настроек, CSP, RU/EN, тем и устаревших ответов. Выделять экраны по одному с проверкой после каждого переноса. Этап разбора UI не начинался. Слияний и релиза нет. При совместимом исправлении Pillow приоритет у 1.4.0 в feature/tz3. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.4 · приватные копии · 01.01.2027

После 20daa5a реестр импортов и удержание на время запроса перенесены в storage/imports.py. Сохранены прежние имена в imports.py. Обновлены storage/__init__.py, jobs/manager.py, services/jobs.py, архитектурные заметки, план S2.1 и tests/contracts/{test_storage,test_packaging,test_api_contract}.py. Воспроизведён и исправлен KI-35.

Linux. До исправления при отказе удаления получены 500 и 400. После исправления в пяти прогонах по два запроса вернули 202 с одинаковым идентификатором, повторное удаление сработало. Одновременная отправка четырёх запросов тоже проверена пять раз. В новой проверке зависимостей оказалось ошибочным предположение о полном отсутствии sqlite3 после импорта archives. Обработчик SQLITE_FULL использует стандартную библиотеку. Проверяем независимость от хранилища истории и отдельно отсутствие sqlite3 при импорте results и imports. Прошли ruff check ., 39 тестов python -m pytest -q tests/contracts/{test_storage,test_packaging,test_api_contract}.py и 35 тестов python -m pytest -q tests/test_database.py tests/test_stabilization.py tests/test_jobs.py tests/test_api.py tests/test_tz3.py -k 'import or lease or storage or retry or database or native_analysis or shutdown or clear or restart or retain or queue_full'. Повторное сравнение measure.py и 31 тест API прошли. Подробности в [протоколе](TEST_REPORT.md).

Статус IMPLEMENTED. Далее проверить Git-архив текущего коммита, весь pytest, Chromium, JVM, доступ к истории в обе стороны, автономный блокнот, сравнение с S2, аудит и совместимость с прототипом S3. До подтверждения результатов S2.1.5 не начинать. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.4 · хранение истории · 01.01.2027

После 7399e63 перенесены storage/database.py и storage/schema.py, сохранён импорт через database.py, обновлены api/__init__.py, api/history.py и jobs/manager.py. В tests/test_database.py и docs/evidence/s214 добавлены проверки совместимости и конкуренции KI-33, KI-34. Перед переносом сверены 370 файлов архива 7399e63 с Git, SHA-256 архива 7f3a721a749b81ff1cf7c58638a499b4eb4367a1e47dead8b187c5de5e1113a2.

Linux. До исправления получены duplicate column name job_type и 19 ошибок блокировки из 400 открытий. Повтор с трассировкой показал 15 отказов при включении WAL. После исправлений прошли три запуска PYTHONPATH=. python docs/evidence/s214/open_histories.py, в сумме 1200 открытий и 300 проверок целостности. python docs/evidence/s214/history_compat.py BASE_DIR прошёл до и после переноса на базе 67e9644, по 6 отдельных запусков. В каждом направлении проверены выдача результатов по SHA-256, имена Unicode, пути, история, версия и очистка. Прошли 26 тестов python -m pytest -q tests/test_database.py tests/test_tz3.py tests/test_stabilization.py -k 'migration or sql or database or history or rollback or clear or recover or restart or late or legacy_result', 30 тестов tests/contracts/test_api_contract.py, ruff check . и сравнение measure.py с 392936e по 21 маршруту, 26 ответам и суммам JPEG и видео. Подробности в [протоколе](TEST_REPORT.md).

Далее перенести управление временем жизни импортов в storage. Проверить освобождение при ошибке, отложенное удаление и независимость импортов. Затем выполнить полную регрессию S2.1.4 из ZIP. Android и реальный Colab пока не проверялись. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.4 · передача, результаты и история · 01.01.2027

После 17cec9f созданы api/{handoff,history,results}.py, обновлена карта ARCHITECTURE.md. Фабрика регистрирует группы явно. Сохраняются порядок декораторов, оба адреса одного блокнота, имена endpoint, блокировка выдачи результата и прежний набор полей истории.

Linux. После каждой из двух групп прошли 30 тестов test_api_contract.py, ruff check . и сравнение 21 маршрута, 26 ответов и сумм результатов measure.py. Отдельно прошли 23 теста pytest -k 'colab or manifest or handoff or notebook or schema_v2' и 31 тест -k 'result or archive or recovery or clear or cleanup or sql or history or paging or retry_identity or shutdown or migration or restart'. Реальный Google Colab не использовался. Подробности в [протоколе](TEST_REPORT.md).

Далее отдельно перенести SQLite и удержание импортов в storage с совместимыми импортами. Проверить одну БД в старом и новом коде в обе стороны. Перед завершением пройти регрессию из ZIP, отдельно учесть KI-01 и статус Android. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.4 · импорт и локальные задания · 01.01.2027

После 70834c1 вынесены api/{inputs,encoder,converter,jobs}.py. Обработчики используют путь, полученный при удержании импорта. Прежний порядок сохранён. Сначала авторизация и чтение управляющих полей, далее проверка повтора и только затем удержание файла. Кеш общий для обоих инструментов в рамках одного приложения. Изменены tests/test_tz3.py и tests/contracts/test_api_contract.py.

Linux. После выделения анализа и после выделения создания заданий отдельно совпали 21 маршрут, 26 ответов и SHA-256 результатов через measure.py. Прошли 13 тестов фильтра 'analy or import or resource_failure or options_errors or handoff' и 19 фильтра 'native_analysis_holds or retry or cancel or control_first_pass or deleted_key or provider_preserves or shutdown or enqueues or auth_upload' в tests/test_api.py, tests/test_tz3.py и tests/test_stabilization.py. Два новых случая удаления входа при анализе прошли. 30/30 test_api_contract.py на новом коде и на 67e9644. Дополнительно пять повторов -k concurrent_retry прошли. Подробности в [протоколе](TEST_REPORT.md).

Далее выделить подготовку Colab, результаты и историю. Затем отдельно проверить SQLite и переиспользование входов, полный ZIP, открытые KI-01 и Android. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.4 · общие проверки и ресурсы · 01.01.2027

После 3a38e6f файл batchconv/api.py преобразован в пакет. Вынесены security.py, requests.py, resources.py и catalog.py. Сохранены импорты create_app и runtime_report, а также прежний модуль batchconv.requests. Обновлены ARCHITECTURE.md, DECISIONS.md и ссылка в FUTURE_FEATURES.md.

Linux. Сверены 21 маршрут, 26 ответов и суммы выходов с помощью measure.py. Прошли 29 тестов test_api_contract.py, ruff check . и ещё 17 проверок python -m pytest -q tests/test_api.py tests/test_frontend_security.py tests/test_license_catalog.py tests/test_tz3.py -k 'test_api or frontend_security or license_catalog or json_request_limits or ambiguous_or_excessive'. Подробности в [протоколе](TEST_REPORT.md).

Далее выделить импорт, анализ, создание и управление заданиями, Colab, выдачу и историю из api/__init__.py. После каждой группы сравнивать контракт. Остаются отдельная проверка хранилища, полная регрессия, KI-01 и Android. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.4 · исходный контракт · 01.01.2027

На базе 67e9644 добавлены tests/contracts/api.json и test_api_contract.py. До исправлений сохранён снимок с SHA-256 98d74d0fa018276b338b712b4151f856b7c20cbf712d1736388fdbb4c29ceaf5, все 357 файлов совпадают с Git. Изменён только статус S2.1.4 и добавлены проверки.

На Linux команда python -m pytest -q tests/contracts/test_api_contract.py прошла 29/29. При первом запуске тестов EnvironBuilder не поддерживал with, переключено на contextlib.closing. Проверены 24 адреса, их имена и методы, оба адреса блокнота, ресурсы, CSP, отказ до чтения тела для 19 закрытых маршрутов, лимиты, параметры и схема SQLite v2. Через docs/evidence/providers_s0/measure.py со стандартным роликом совпали 21 маршрут API, 26 ответов и суммы результатов с 392936e. Подробности в [протоколе](TEST_REPORT.md).

Далее общие проверки запросов, ресурсы и группы обработчиков. Сохранять имена endpoint, последовательность контроля, повторов и удержания импортов. К отделению хранилища перейти после проверки API. В PyPI последняя Pillow 13.0.0, KI-01 остаётся открыт. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.3 · итог проверки и продолжение · 01.01.2027

Ветка feature/s2-1-structure. Проверен [код 392936e](https://github.com/tpebopfx/BatchConv-App/commit/392936e3a7316260653be4fca4ef984a353e50a8). S2.1.0…S2.1.3 завершены на Linux. Изменены batchconv/tools/{converter,encoder}, media/profile.py, formats.py, handoff.py, jobs/, storage/, compute/preparation.py, реестр инструментов, генератор и автономный блокнот, проверки в tests/ и scripts/ui_transitions.py. Исправлены KI-29…32. После коммита кода обновлены только документы, план и доказательства в docs/evidence/s21.

В чистой распаковке сверены 354 файла, 344 теста без ошибок и пропусков, 4 сценария Chromium, проверки JVM, работы без FFmpeg и нехватки ресурсов. Совпали 22 плана, 21 маршрут, 26 ответов, 512 конфигураций и 768 сценариев планирования. Проверены 67 сценариев размеров, 59 FPS, 4 нагрузочных видео, дополнительная калибровка размера, автономный блокнот и 6 тестов совместимости с S3. Аудит requirements.lock заблокирован KI-01. [Сводка](docs/evidence/s21/report.json). Подробности в [протоколе](TEST_REPORT.md).

Далее [S2.1.4](docs/S2_1.md). Сверить SHA и дерево, начать с фиксации имён всех endpoint и проверок авторизации до чтения тела. API пока в batchconv/api.py. Если доступна исправленная совместимая Pillow, вернуть приоритет 1.4.0 в feature/tz3. Для этого снимка нет CI, APK, физического Android и реальной сессии Colab. Не переносить сервер и не объединять ветки. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.3 · очередь, управление и выполнение · 01.01.2027

На основе 488e25f файл jobs.py преобразован в пакет jobs с manager, control, runner, pending и recovery. Обновлены scripts/ui_transitions.py, tests/{test_stabilization,test_tz3}.py, tests/providers/test_local_adapter.py и tests/contracts/test_{job_control,packaging}.py. Изменённые места подстановки соответствуют фактическим вызовам, проверки сохранены.

На Linux прошёл ruff check . и python -m pytest -q tests/providers/test_local_adapter.py tests/test_stabilization.py tests/test_tz3.py -k 'unregistered or legacy_module or operation_needs or posix or concurrent or control or cancel or pause or discard or corrupt or archive or recovery or restart or stop_timeout or shutdown or pass_attempts' (33). После уточнения имён импортов прошли 10 тестов управления, совместимости и упаковки. На более раннем чистом ZIP cc24412 прошли 325 тестов, все 4 прогона Chromium, 67 сценариев размеров, 59 сценариев FPS и 6 проверок S3, независимо от KI-01. Подробности в [протоколе](TEST_REPORT.md).

Проверить точный коммит новой очереди из ZIP, сравнить с эталоном и обновить статус S2.1.3. До подтверждения регрессии не начинать S2.1.4. Android и реальная сессия Google не проверены, KI-01 открыт. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.3 · восстановление владельца KI-32 · 01.01.2027

После 268482b изменены batchconv/jobs.py, tools/registry.py и tests/providers/test_local_adapter.py. В SQLite v2 задействованы существующие закрытые метаданные, старые строки читаются по операциям из реестра. Решение и результат отражены в DECISIONS.md и KNOWN_ISSUES.md.

При повторном открытии БД на 268482b тест для render получил converter вместо test_png. После исправления прошли 79 тестов командой python -m pytest -q tests/providers tests/contracts tests/test_database.py tests/test_jobs.py и ruff check . Проверены отключённый модуль, неизвестная операция, ошибочный ID и неоднозначность. Подробности в [протоколе](TEST_REPORT.md).

Следом разделить менеджер, очередь, управление и исполнение. Сохранить блокировки и публичный импорт batchconv.jobs. Затем повторить регрессию из чистого ZIP. KI-01 остаётся открыт, Android и реальный Colab не проверялись. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.3 · файлы и архивы · 01.01.2027

После исправлений 4726228 добавлены batchconv/storage/{files,errors,results,archives}.py, изменены jobs.py, compute/preparation.py, tests/contracts/test_storage.py и архитектурные документы. Операции с файлами вынесены из менеджера. Контракт вызовов JobManager и схема SQLite сохранены.

Linux. Повторён набор KI-29…31 и регрессии хранения из предыдущей записи, 38 прошли. Отдельно 4/4 python -m pytest -q tests/contracts/test_storage.py, ruff check . и python -m scripts.pressure_check прошли, включая ENOSPC, ограничение памяти и сохранность оригинала. На cc24412 завершены 67 запусков геометрии и 236775 расчётных комбинаций. Подробности в [протоколе](TEST_REPORT.md).

Продолжить S2.1.3 с восстановления module_id после перезапуска, затем очередь и управление. В v2 есть job_type и job_metadata_json без отдельной колонки module_id. Требуется сохранить существующую БД. Повторить регрессию из архива. Проверки Android, внешнего Colab и KI-01 открыты. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.3 · подготовка хранилища, KI-29…31 · 01.01.2027

На cc24412 с новыми тестами выявлены две общие ошибки HTTP 500 и исключение TypeError. В batchconv/jobs.py проверка пути отклоняет нетекстовое значение, выбор файлов ZIP повторно проверяет обычный файл и возвращает прежние коды ошибок. Добавлены четыре случая в tests/test_stabilization.py, обновлены KNOWN_ISSUES.md и CHANGELOG.md.

На Linux до правок pytest -k 'archive_selection or archive_preflight or malformed_result' дал 3 сбоя из 4. Сценарий нехватки памяти уже обслуживался обработчиком API. После исправлений ruff check . и python -m pytest -q tests/test_stabilization.py tests/test_jobs.py tests/test_database.py tests/test_tz3.py -k 'stabilization or jobs or database or archive or retention or clear or storage' прошли (38, остальные 86 вне выборки). Проверены повтор, очистка и сохранность файла с ошибочным путём. Аудит requirements.lock на cc24412 заблокирован только KI-01. Подробности в [протоколе](TEST_REPORT.md).

Далее выделить файловое хранилище и повторить те же сценарии и полную регрессию на чистом ZIP. Слияние и выпуск исключены до нужных проверок CI, Android и исправления KI-01. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.2 · структура энкодера · 01.01.2027

Предыдущий коммит be123db. В batchconv/tools/encoder выделены analysis, planning и execution. Обновлены batchconv/encoder.py, scripts/generate.py, блокнот Colab, tests/contracts/test_{encoder_structure,packaging}.py, docs/evidence/s21 и архитектурные документы.

Linux. Прошли ruff check ., python scripts/generate.py, python -m pytest -q tests/contracts tests/test_encoder.py tests/test_fps.py tests/test_unusual_dimensions.py tests/test_colab_worker.py tests/test_media_verification.py (138) и 6 новых проверок test_encoder_structure.py отдельно. Автономные ячейки без сети проверены повторно. Отпечатки 512 конфигураций, 768 сценариев энкодера и 22 контрольных планов совпали с 1d51015 по [инструкции](docs/S2_1.md). Подробности в [протоколе](TEST_REPORT.md).

Далее проверить чистый архив, нагрузку и совместимость с S3. В S2.1.3 начать с целостности результатов и отката удаления. Не объединять ветки. Для Android остаются KI-01, CI точного коммита и проверка устройства. Google Colab в сети не проверялся. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.2 · семейства конвертера · 01.01.2027

Исходный коммит d194106. В tools/converter появились пакеты audio и video, правила выбора выходов ffmpeg_profiles.py и собственные входы image/formats.py. Общее описание вынесено в media/profile.py с прежними импортами через formats.py. Обновлены scripts/generate.py, блокнот, тесты упаковки и границ профилей.

Linux. После исправления порядка импортов прошли ruff check . и python -m pytest -q tests/contracts tests/providers tests/test_converters.py tests/test_formats.py tests/test_image_profile_matrix.py tests/test_colab_worker.py (80). Затем 7/7 test_profile_boundaries.py с дополнительным тестом импортов и порядка. С базой совпали 22 плана и 512 наборов возможностей. Подробности в [протоколе](TEST_REPORT.md).

Далее выделить analysis, planning и execution энкодера, проверить совместимость и запустить регрессию чистого ZIP. APK, устройство и внешний Colab на этом шаге не проверялись. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.1 · независимый каталог · 01.01.2027

База 1190306 из feature/execution-foundation. Изменены batchconv/formats.py, handoff.py, tools/converter/{module,profiles,audio,video,image/formats}.py, tools/encoder/manifest.py, scripts/generate.py, блокнот, tests/contracts/test_{packaging,profile_boundaries}.py, архитектура и решения. План S2.1.1 подтверждён на Linux.

На исходной версии 4 из 5 новых сценариев не прошли, в том числе два из-за отсутствия нового каталога. После python scripts/generate.py прошли 75 тестов командой python -m pytest -q tests/contracts tests/providers tests/test_formats.py tests/test_image_profile_matrix.py tests/test_colab_worker.py. Добавочный тест сначала ожидал только MP3. При наличии MOV и AAC база корректно поддерживает и M4A. После исправления ожидания файл test_profile_boundaries.py прошёл 6/6. Совпали все 22 плана и публичные данные 512 синтетических конфигураций кодеков на основе seed 20270101. Ruff, scripts.no_media_check и автономный запуск трёх ячеек без сети успешны, подмена имени отклонена. Подробности в [протоколе](TEST_REPORT.md).

Следующий шаг S2.1.2 — разделить файлы семейств и планирование энкодера. Проверять прежние импорты, выходные данные и блокнот на каждом этапе. KI-01 остаётся открытой. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2.1.0 · план и исходный снимок · 31.12.2026

Снимок 1d51015 в feature/execution-foundation. Исполняемый код a72169e. В ROADMAP.md, docs/S2_1.md, docs/MIGRATION.md, REQUIREMENTS_TRACKER.md и AGENTS.md сохранён план S2.1 и порядок возврата. В этой точке код приложения не менялся.

Команда git archive --format=zip --prefix=BatchConv-App/ 1d51015 воспроизвела SHA-256 c7986f7122745c15d85d06b003b8c691781047e029c6accbe69bf0caddd4217d. Все 321 файла сверены с Git. На чистой распаковке python -m pytest -q tests/contracts tests/providers tests/test_formats.py tests/test_image_profile_matrix.py прошёл 54/54. PYTHONPATH=. python scripts/check_media_plans.py и PYTHONPATH=. python docs/evidence/providers_s0/measure.py подтвердили 22 плана, 21 маршрут, 26 ответов и выходные суммы снимка стабилизации. Обе матрицы проверены. Подробности в [протоколе](TEST_REPORT.md).

Код S2.1 продолжать в feature/s2-1-structure с независимости конвертера от Colab. Актуальная на PyPI Pillow 13.0.0 остаётся под KI-01. Слияний и выпуска нет. См. [открытые проблемы](KNOWN_ISSUES.md).

## Итог GitHub Actions №22 · S2 · 31.12.2026

Проверен код a72169e4d8d209e6cd9f5ad8ee737bdc1187c5f0, проверка записана в документации после 7b2ad04. [Запуск №22](https://github.com/tpebopfx/BatchConv-App/actions/runs/53024078956) завершился failure. [Этапы и аудиты](docs/evidence/foundation/actions-22.json), [JUnit](docs/evidence/foundation/actions-22.xml), [SBOM](docs/evidence/foundation/components-22.cdx.json). Изменены только отчёты и реестр KI-01.

Минимальная среда и тесты прошли, 312/312 без пропусков. Шаги buildozer -v android debug и bash scripts/verify_android.sh debug успешны. SHA-256 диагностического APK из отчёта 7abb46425e6cfbb2ecee9190de847d99ade752012283ef8fcb54f19f1398db34. Разрешение INTERNET, 153 компонента SBOM. Группы предупреждений LAME, Kivy и Gradle совпадают с №21. Аудиты 8 зависимостей ПК и 17 в APK завершились только с CVE-2026-137940 для Pillow 13.0.0 без исправленной версии. Загрузка APK пропущена. Подробности в [протоколе](TEST_REPORT.md).

При выходе исправленной совместимой Pillow в первую очередь обновить закреплённые версии и хеши на ветке подготовки 1.4.0. Повторить чистую регрессию, оба аудита и Actions для точного кандидата, затем пройти устройство, подпись и лицензии. Пока разрешён только изолированный S3 в feature/selfhost-server. Не сливать ветки. См. [открытые проблемы](KNOWN_ISSUES.md).

## Проверка стабилизации S2 · a72169e · 31.12.2026

Код a72169e4d8d209e6cd9f5ad8ee737bdc1187c5f0. В [отчёте](docs/STABILIZATION_S2.md) и [данных](docs/evidence/foundation/stabilization.json) приведены проверка KI-20…28 и дополнительный опыт с остановкой занятого исполнителя. Обновлены KNOWN_ISSUES, REQUIREMENTS_TRACKER, docs/ACCEPTANCE, REMOTE_QA, MIGRATION, ARCHITECTURE, DECISIONS, CHANGELOG и ROADMAP. В основной матрице подтверждён 81 из 112 сценариев на ПК. В дополнении 34 из 120.

На Linux из чистого ZIP все 316 файлов совпали с Git. pytest прошёл 312/312 за 243,53 с, без пропусков. Те же 312 имён тестов в [Actions №22](https://github.com/tpebopfx/BatchConv-App/actions/runs/53024078956). Пройдены JVM, 4 сценария Chromium, 67 геометрий, 59 проверок FPS, 4 нагрузочных опыта. Аудит зависимостей ПК блокирует KI-01. Подробности в [протоколе](TEST_REPORT.md).

Для точного вывода по Android дождаться отчёта сборки №22. К выпуску вернуться при выходе исправленной Pillow. Не объявлять этот коммит стабильным. См. [открытые проблемы](KNOWN_ISSUES.md).

## Дополнительная стабилизация · остановка с тайм-аутом · 31.12.2026

Проверен 2c23db2. В batchconv/jobs.py ожидание занятого потока отделено от завершения ожидающих заданий. Добавлены два сценария tests/test_stabilization.py. На 2c23db2 один из них обнаружил оставшееся задание и удержание копии после close(timeout=0).

После исправления python -m pytest -q tests/test_stabilization.py прошёл 20/20. Проверены занятый исполнитель, отмена в промежутке между get и запуском, FIFO оставшихся задач, счётчик завершения, запись app_closed и очистка отложенного импорта. ruff check . прошёл. Подробности в [протоколе](TEST_REPORT.md).

Для этого кода выполнить полную регрессию на чистом ZIP, контрольные эксперименты и сборку GitHub Actions. S3 только после стабилизации. Состояние KI-01 проверить повторно. См. [открытые проблемы](KNOWN_ISSUES.md).

## KI-26…28 · передача Colab · 31.12.2026

Проверен d77047c. Изменены batchconv/api.py, jobs.py, handoff.py, tools/encoder/manifest.py, colab/encoder_worker.py, блокнот, colab/README.md, ui/app.js, messages.json, scripts/ui_check.py и tests/test_tz3.py. Смена выбора убирает устаревшую пару. Частичный нативный повтор явно помечен и сохраняет прежние байты. Для v1/v2 требуется точное имя до 180 символов и 255 байт UTF-8.

До правки упали пять из шести новых проверок имён. После python scripts/generate.py прошли 28 выбранных тестов pytest по manifest, colab, portable, v2, handoff и notebook. Два прогона python -m scripts.ui_check успешны, второй включает запоздалый ответ при смене языка. Проверены два направления частичного сохранения через модель моста. Подробности в [протоколе](TEST_REPORT.md).

Следующий этап — дополнительная стабилизация, включая остановку без ожидания, порядок очереди и повторную проверку чистого архива. Реальный Google Colab и SAF остаются отдельно. См. [открытые проблемы](KNOWN_ISSUES.md).

## KI-22…25 · жизненный цикл очереди · 31.12.2026

Проверен f470faf. В batchconv/jobs.py, compute/base.py, compute/local.py, services/jobs.py, requests.py и api.py добавлены удержание копии на каждое задание, снятие ожидающего элемента при отмене, 410 job_removed после очистки и 503 app_closed при остановке. В tests/test_stabilization.py добавлены регрессии с барьерами потоков.

На базе шесть новых сценариев воспроизводили ошибки. python -m pytest -q tests/test_stabilization.py tests/test_jobs.py tests/test_api.py прошёл 34/34. Отдельно проверен реальный FFmpeg на паузе. После отмены 20 ожидающих заданий новая попытка сразу принята с 202 и завершена один раз. Набор jobs, tz3 и первых девяти регрессий завершился с 101/101. Подробности в [протоколе](TEST_REPORT.md).

Далее KI-26…28, повторные проверки и GitHub Actions. Устройство и реальная сессия Google пока не проверены. См. [открытые проблемы](KNOWN_ISSUES.md).

## KI-20 и KI-21 · целостность и очистка · 31.12.2026

База e035247. В batchconv/jobs.py, api.py и database.py добавлены SHA-256 кандидата, общая проверка выдачи и временное перемещение приватных результатов до фиксации одной транзакции SQLite. После сбоя наличие строки определяет восстановление. Старые результаты без суммы проверяются по размеру. AGENTS.md отражает разрешение на S3.

До правки 8 из первых 9 проверок падали. После правки python -m pytest tests/test_stabilization.py -q прошёл 11/11, включая SQLITE_FULL на второй строке, перезапуск с обеих сторон COMMIT, отказ переименования, повтор удаления и изменение файла во время ZIP. Подробности в [протоколе](TEST_REPORT.md).

Далее проверить общую очередь, импорты и повторы KI-22…25. Полная регрессия и CI впереди. См. [открытые проблемы](KNOWN_ISSUES.md).

## Последняя проверка

**Проверка перед S3 · 31.12.2026.** Проверенный снимок `51422a34ece383257d66eefda0e2b82b1d2cbb2f` ветки `feature/execution-foundation`, код `5fd8796`. Сверены [результаты сравнения](docs/evidence/foundation/pre-s3.json) с базой `0726232`. Изменены только HANDOFF, DEVELOPMENT_STATUS, TEST_REPORT, KNOWN_ISSUES, REQUIREMENTS_TRACKER, docs/ACCEPTANCE, docs/REMOTE_QA и [отчёт проверки](docs/PRE_S3_REVIEW.md) с наблюдениями. Код и сборка остались прежними. S3 не начат.

Штатная регрессия в чистом архиве прошла, 286 тестов и четыре сценария Chromium. Дополнительные проверки выявили [KI-20…28](KNOWN_ISSUES.md). До повторной проверки зачтены 80 из 112 исходных сценариев и 30 из 120 дополнительных. Для строк S1–S2 подтверждено 28 из 37. Пересмотрены QA-056, LOCAL-007, LOCAL-009, LOCAL-011 и COL-003. Аудит блокирует KI-01. Физические Android и Windows, а также Google Colab в официальной сессии не проверены.

**Продолжение.** Сначала сверить статус и последние документы. [Протокол и команды](TEST_REPORT.md) относятся к проверке без исправлений. По решению владельца начать исправления с KI-20…22, затем KI-23…25. Перепроверить оба варианта использования локального адаптера. Для KI-26…28 сохранить совместимость схем и частичной повторной выдачи. До подключения очереди к S3 добиться прохождения новых граничных сценариев, основной регрессии и сверки архивов. Разработка S3 требует отдельного решения. Не смешивать её с обновлением Pillow, не изменять main и не выпускать APK. Исторические записи ниже не отменяют вновь открытые проблемы.

## Остановка после S2 · 31.12.2026

Ветка `feature/execution-foundation`. Проверен код `5fd8796fe2dd95f1959e67c464fe43b9acc6a8f0`. После него изменялись только документы и доказательства проверок. База `0726232`, разделение инструментов `9189c6e`, перенос запуска `80f8f87`. Основная ветка и `feature/tz3` не менялись.

[Actions №21](https://github.com/tpebopfx/BatchConv-App/actions/runs/52966114142) завершены с ошибкой двух аудитов из-за KI-01. Локально и на GitHub одинаковые 286 тестов без пропусков, пройдены четыре сценария Chromium и JVM. Сборка и статическая инспекция ARM64 успешны. Выдача APK пропущена. Физический Android, настоящая Windows и сессия Google Colab не проверены. Стабильного выпуска нет.

### Действия при возобновлении

1. Сначала прочитать документы по [регламенту](AGENTS.md). Проверить ветку, HEAD, рабочее дерево и `git diff --name-status 5fd8796 HEAD`. Для данных этой передачи ожидаются только документы. Если в GitHub появились новые коммиты, сверить их до работы.
2. Область изменений — batchconv/{core,media,tools,compute,services}, api.py, jobs.py, совместимые импорты, генератор блокнота, проверка APK и тесты contracts/providers. [Карта](ARCHITECTURE.md), [протокол](TEST_REPORT.md), [матрица](docs/REMOTE_QA.md) и [измерения](docs/evidence/foundation/README.md) актуальны. Полную регрессию 5fd8796 повторно запускать без изменений не требуется.
3. Проверить наличие совместимого исправления Pillow для CVE-2026-137940. Пока исправления нет, оставить оба аудита обязательными. После исправления обновить отдельно согласованную ветку исправлений, проверить рецепт Android, lock-файлы, лицензии и обе среды. Не переносить S2 в другую ветку без разрешения.
4. После доступности подходящего APK выполнить [испытания A05s](docs/GALAXY_A05S.md). Остались также реальная Windows, [ручной Colab](docs/COLAB_ACCEPTANCE.md), подпись и комплект соответствующих исходников. См. [открытые проблемы](KNOWN_ISSUES.md).
5. S1 и S2 — граница разрешённого этапа. S3, сервер, будущие функции, слияние, теги и публикация требуют отдельного решения. Ранние записи ниже отражают историю и не отменяют эту остановку.

## Журнал предыдущих этапов

## S2 · регрессия на чистом архиве · 31.12.2026

Код `5fd8796fe2dd95f1959e67c464fe43b9acc6a8f0`, ветка `feature/execution-foundation`, [Actions №21](https://github.com/tpebopfx/BatchConv-App/actions/runs/52966114142). Локальная полная проверка прошла. На момент записи GitHub завершил тесты и минимальную среду, аудит ПК вернул ошибку, сборка Android ещё выполняется. В этом коммите обновлены ARCHITECTURE, CHANGELOG, DECISIONS, README, ROADMAP и docs/{TECHNICAL_SPEC,EXECUTION_PROVIDERS,MIGRATION,QA}.

Сверены все 305 записей git archive. В чистой копии прошли 286 проверок `python -m pytest -q`, четыре сценария Chromium, JVM, статические проверки, повторная генерация и минимальная среда. 21 маршрут, 26 ответов и 22 плана совпали с 0726232. В двух изолированных WAL-базах ограничение max_page_count вызвало реальный SQLITE_FULL при приёме и завершении. Приватные копии сохранены, откат, проверка целостности и повтор успешны. Прогон автономного блокнота в изолированной среде прошёл без соединения с Google. Подробности в [протоколе](TEST_REPORT.md).

Не запускать №21 повторно. Сверить результаты Actions с SHA кода, дополнить сводку, TEST_REPORT и матрицу. Завершить сравнение времени старта, подтверждение содержимого WebM и Ogg, проверку геометрии, FPS и нагрузки. Блокировка KI-01 сохраняется. S3 не начинать. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2b · локальный исполнитель и ручная передача · WIP · 31.12.2026

Рабочая ветка `feature/execution-foundation`. Полная проверка S1 на 9189c6e с блокировкой KI-01, целевая проверка S2a на 80f8f87. Изменены api.py, services/jobs.py, compute, core/models.py, jobs.py, tools и tests/providers. Через JobService подключены локальный план, подготовка v1/v2, временное владение импортом, управление, статусы и получение проверенного результата. Схема БД, UI, URL, настройки и сетевые разрешения сохранены.

В черновике прошли 145 проверок API, очереди, контракта, интерфейса и ТЗ. При доработке отдельно обнаружены несогласованность старого конструктора без FFmpeg и неверное ожидание ETA в новом тесте. Исправлены определение доступности без инвентаря и ожидание нулевого ETA по завершении. Повтор `python -m pytest -q tests/providers tests/contracts tests/test_frontend_security.py tests/test_api.py` прошёл, 59 из 59. Ruff и `python -m scripts.no_media_check` в минимальной среде прошли. Подмена файла до, после постановки и во время обработки отклонена. Ветвь Windows проверена имитацией. Подробности в [протоколе](TEST_REPORT.md).

Далее полная регрессия и сравнение с 0726232 на чистом ZIP, Android CI и обновление матрицы. Уточнить состояние запуска по SHA до повторной отправки. Не переходить к S3, не публиковать релиз. См. [открытые проблемы](KNOWN_ISSUES.md).

## S2a · запуск медиазадания · WIP · 31.12.2026

Последний код с полной проверкой — `9189c6e`, Actions №20 завершены с KI-01. Изменён только `batchconv/jobs.py` и журнал. Внутри того же JobManager объект _MediaRun даёт модулю доступ к запуску и проверке. Профиль фиксируется при постановке в очередь. Реестр выбирает модуль до записи задания. Путь результата изображения проверяется до открытия. Время для обоих движков исключает паузы. Владелец блокировок, двухпроходные команды, проверка медиа, очистка и атомарная публикация остались прежними.

`ruff check batchconv/jobs.py` и `PYTHONPATH=. python scripts/check_media_plans.py` прошли. Все 22 набора команд и метаданных совпали с 0726232. Команда `python -m pytest -q tests/test_jobs.py tests/test_tz3.py -k 'jobs or control_first_pass or low_space_after_first_pass or pass_stats or cancel_boundary or substituted_valid_video'` — 17 успешно, 75 вне фильтра. Подробности в [протоколе](TEST_REPORT.md).

Следующий коммит S2b подключает прикладной слой и проверку источника. После него провести полную регрессию из архива и Actions для одного SHA. Не переходить к S3. См. [открытые проблемы](KNOWN_ISSUES.md).

## S1 · проверен снимок 9189c6e · 31.12.2026

Ветка `feature/execution-foundation`, код `9189c6e9f4aa2b1ceb6c6f00a05179b7127eb68e`. Получен результат [Actions №20](https://github.com/tpebopfx/BatchConv-App/actions/runs/52921424401). В этом коммите добавлены только документы и очищенные [результаты](docs/evidence/foundation/actions-20.json), [JUnit](docs/evidence/foundation/actions-20.xml) и [SBOM](docs/evidence/foundation/components-20.cdx.json).

На чистом ZIP Linux прошли 270 тестов pytest, четыре сценария Chromium, JVM, pressure_check, no_media_check, Bandit, Ruff, генерация и проверка JS. Скрипты `docs/evidence/providers_s0/measure.py` и `scripts/check_media_plans.py` с `PYTHONPATH=.` подтвердили идентичность 21 маршрута, 26 ответов, результата синтетического видео и 22 планов относительно 0726232. GitHub подтвердил все 270 случаев. ARM64 собран и статически проверен, 47 модулей BatchConv и 57 файлов лицензий, только INTERNET. Состав 153 компонентов и группы предупреждений как в №19, отличаются хеши libpython3.14.so и libcrypto.so. В обоих аудитах единственное замечание — Pillow 13.0.0, CVE-2026-137940. Workflow завершён ошибкой, выдача APK пропущена. Устройство и живая сессия Google не проверялись. Подробности в [протоколе](TEST_REPORT.md).

Для S2 сначала вынести запуск и проверку результата в отдельном коммите. Затем подключить сервис и провайдеры, повторить сравнение и CI. Контрольная копия S1 сохранена отдельно. Блокировка KI-01 сохраняется. См. [открытые проблемы](KNOWN_ISSUES.md).

## S1 · разделение медиакода · WIP · 31.12.2026

Ветка feature/execution-foundation. До переноса сохранён снимок 4738804, SHA-256 tar 37246bfa5b6c4dc2c2bbf307aa0ad214cc6094979314a91278414535c7b56c70. Изменены batchconv/encoder.py, converters.py, formats.py, новые файлы media, tools/converter, tools/encoder, генератор, блокнот, проверка APK и tests/contracts. Старые импорты сохранены. Изменений маршрутов, интерфейса и БД нет.

Полная базовая регрессия на 0726232 прошла на Linux, 241 из 241, четыре сценария Chromium, JVM, без FFmpeg, нехватка ресурсов, Bandit и повторная генерация. Блокировка KI-01 остаётся. После переноса прошли 44 целевых теста и 29 проверок в tests/contracts с пересечением наборов. В первом варианте тест упаковки искал схему в корне, исправлен путь colab. Проверены все ячейки блокнота локально с тестовым интерфейсом загрузки, семь отказов, v1 MP4 и два пакета v2. `PYTHONPATH=. python scripts/check_media_plans.py` на исходной и новой версии дал одинаковые 22 хеша. На старом дереве использовать путь к скрипту из новой версии. Подробности в [протоколе](TEST_REPORT.md).

Следом полная регрессия из ZIP и Android CI на коммите переноса. До перехода к S2 сверить ответы с исходным снимком, не запускать следующий CI до окончания предыдущего. См. [открытые проблемы](KNOWN_ISSUES.md).

## S1 · контракты · WIP · 31.12.2026

Ветка feature/execution-foundation от 072623262237fd1b8b48cdf87f801cd75f81f656. Последний ранее проверенный код e601a92. Снимок Git tar до правок имеет SHA-256 bcf4c39290db451db3261c501c4ba8a70278f8736bd8abe6515472e3cfd8abf0. Добавлены batchconv/core, tools, compute/registry.py, изменения compute/base.py, local.py и colab_handoff.py. Старые маршруты пока без изменений. Регламент в AGENTS.md обновлён.

Прошли ruff и `python -m pytest -q tests/contracts`, 27 из 27. На исходном снимке `python -m scripts.check_audit --run` блокирует только Pillow 13.0.0 (KI-01). Полный повтор исходных проверок продолжается. Подробности в [протоколе](TEST_REPORT.md).

Далее выделить профили конвертера, общий FFmpeg и части энкодера отдельным коммитом. Проверить автономный блокнот, S0, регрессию. Затем S2 с сохранением всех исправлений KI-15…19. Без S3 и публикации версии. См. [открытые проблемы](KNOWN_ISSUES.md).

## Этап C · KI-18 и KI-19 · 31.12.2026

Ветка feature/tz3. Последний коммит кода с локальной регрессией и результатом GitHub Actions — `e601a92956c80471816e58b9ee655d7a1f98b75f`. Коммит `8435ff33771478807436eeac632b37c35a387eab` исправил точность предупреждения о размере. Обновлены batchconv/encoder.py, colab/BatchConv_Encoder.ipynb, tests/test_encoder.py, scripts/target_check.py, scripts/stress_encoder.py, scripts/ui_check.py и ui/app.js. В e601a92 исправлено чтение старого процента в ui/app.js и ui/messages.json, добавлена проверка истории в scripts/ui_check.py. Схема БД, файлы пользователей и параметры кодирования не менялись.

На обоих коммитах локально и в GitHub по 241 из 241 теста без пропусков. Пройдены четыре сценария Chromium, Java, проверки без FFmpeg, нехватки памяти и места, калибровка QA-085. Подробности и границы проверки в [протоколе](TEST_REPORT.md) и [реестре](KNOWN_ISSUES.md). Обновлены CHANGELOG, трекер, docs/ACCEPTANCE, docs/MIGRATION, docs/BUILD_WARNINGS и docs/evidence/stabilization.

[Actions №18](https://github.com/tpebopfx/BatchConv-App/actions/runs/52901114669) собрал и проинспектировал ARM64 APK, оба аудита остановлены KI-01. [№19](https://github.com/tpebopfx/BatchConv-App/actions/runs/52903696119) завершён на e601a92 с таким же результатом. Проверены SHA запусков, архивы отчётов и описи. Изменения после e601a92 касаются только документации и доказательств. KI-15…19 проверены на ПК. Для KI-14 локально воспроизведены четыре SHA-256 библиотек JPEG из №17 и №18. Две независимые сборки всего APK одного SHA ещё не сверялись.

**Продолжение.** Проверить наличие исправленной версии Pillow и совместимость с Android. При её выходе обновить зависимость, фиксацию пакетов и рецепт, повторить проверки изображений, полную регрессию и оба аудита в чистом CI. До выпуска остаются подтверждение прав и комплектности исходников, подпись владельца, испытания на Galaxy A05s и проверка передачи в реальном Colab. Учитывать ограничения [KNOWN_ISSUES](KNOWN_ISSUES.md). В текущем объёме разрешены только исправления в feature/tz3. Не запускать S1, не менять main и не выпускать релиз.

## Этап C · KI-15…17 · 31.12.2026

**Ветка feature/tz3, только исправления.** Последний проверенный код — `6856dc6edb682ebf8c7bd14892e4e90cd5ec6f1d`, предыдущее исправление — `b2d6a5d1664df0ef1a7fdc371d772513965af7b3`. S1, будущие функции, слияние с main и публикация релиза вне текущего объёма.

Изменены batchconv/api.py, requests.py, json_input.py, handoff.py и compute/colab_handoff.py, colab/encoder_worker.py, scripts/generate.py, сгенерированный IPYNB, tests/test_api.py, test_tz3.py и test_colab_worker.py. Документы — HANDOFF, DEVELOPMENT_STATUS, TEST_REPORT, KNOWN_ISSUES, CHANGELOG, docs/REMOTE_QA. Все 27 целевых проверок прошли, включая разбор JSON, оба формата манифестов и повтор ячеек блокнота. Команды в [TEST_REPORT](TEST_REPORT.md).

Проверки `python -m pytest -q` на ПК и [Actions №17](https://github.com/tpebopfx/BatchConv-App/actions/runs/52823158065) — по 235 из 235. JVM, четыре прогона Chromium, тесты без FFmpeg, памяти и места, 67 проверок размеров, 59 проверок частоты и 4 нагрузочных сценария прошли. В №17 APK собран и прошёл инспекцию. Оба аудита остановлены KI-01, сборка для скачивания не выдана. Обновлены архитектура, журнал решений, матрицы, документация Colab, инструкции миграции, разбор предупреждений и [материалы проверок](TEST_REPORT.md).

По итогам прогона открыта KI-18. Её исправление описано выше. Для KI-01 по-прежнему требуется исправленная версия Pillow. Реальное устройство и официальный Colab не проверены.

## Этап C · исправление KI-15 · 30.12.2026

**Граница работы уточнена владельцем.** Только исправления в `feature/tz3`. S1 и новые ветки отложены. Не начинать будущие функции, не менять main, не публиковать релиз.

База `b4fcf2da2bad5e4106a503a3817500799197f983`, прежний код `5bda275`. Проверены изменения batchconv/api.py, tests/test_tz3.py и [30 ответов](docs/evidence/stabilization/options.json). Получить SHA этого исправления можно через `git log -1 --diff-filter=A --format=%H -- docs/evidence/stabilization/options.json`. Обновлены KNOWN_ISSUES.md, docs/REMOTE_QA.md, REQUIREMENTS_TRACKER.md, ROADMAP.md, CHANGELOG.md, TEST_REPORT.md, DEVELOPMENT_STATUS.md, HANDOFF.md.

`python -m pytest -q tests/test_tz3.py -k 'options_errors or omitted_options or retry_identity or offline_image'` — 4 из 4. Полный pytest — 226 из 226, JVM, проверки ресурсов, без FFmpeg и четыре прогона Chromium прошли. [Протокол](TEST_REPORT.md). Следующая работа — [KI-16](KNOWN_ISSUES.md). Проверить JSON и готовые манифесты, согласовать отказы, пересобрать блокнот и повторить регрессию. KI-01 подтверждён аудитом. Сохранить обязательность независимых испытаний Android и Colab.

## Этап A · анализ будущих функций · 30.12.2026

Ветка `feature/tz3`. Владелец разрешил отправку только документации этого этапа. Последний локально проверенный снимок — `b953f4f095c024fbff5d864dfb4bd1cceffe02c7`, последнее изменение приложения — `5bda275c816df79f99e138f8ed3b86c484836700`. Найти коммит отчёта можно через `git log -1 --diff-filter=A --format=%H -- docs/FUTURE_FEATURES.md`.

**Результат.** В [отчёте](docs/FUTURE_FEATURES.md) разобраны все разделы каталога. Рекомендация — перейти к C без подготовительных правок B. Будущие функции, новые схемы, правила выпуска и изменения кода не согласованы. Обновлены ARCHITECTURE.md, DECISIONS.md, ROADMAP.md, REQUIREMENTS_TRACKER.md, TEST_REPORT.md, DEVELOPMENT_STATUS.md и HANDOFF.md. Для возврата достаточно отдельной правки документов.

**Проверки снимка.** `python -m pytest -q` — 224 из 224. Проверки JVM, четыре прогона Chromium и обе матрицы прошли. [Команды и ограничения](TEST_REPORT.md). Предыдущий Android CI №16 относится к db0c84c и завершился ошибкой аудита. Текущая версия не подтверждена как стабильная.

**Следующие действия после разрешения на код**

1. Проверить ветку и изменения с момента отчёта. Не повторять этап A без новых требований. Сначала взять отдельно [KI-15](KNOWN_ISSUES.md). Проверить отсутствие поля и пустой объект, пять неверных типов, отказ до постановки в очередь и допустимый повтор. Сверить Local и Colab.
2. Продолжить [этап S1](docs/MIGRATION.md) с учётом результатов регрессии. При ревью сохранить независимость уровня интерфейса, операции и исполнителя. Не вводить поля под будущие панели.
3. Отдельно отслеживать KI-01. После исправления Pillow проверить обе поставки, аудит и CI конкретного кандидата. Сохраняются проверки A05s, официального Colab, подписания и лицензий. Этап D возможен только после стабильной приёмки действующих ТЗ и отдельного разрешения.

## S0 · дополнение №4 · 30.12.2026

Ветка feature/tz3. Снимок для тестов и [запуска №16](https://github.com/tpebopfx/BatchConv-App/actions/runs/52776815866) — `db0c84c4b7f265cf1124be87dedb20b2d82fcdea`. Последнее изменение приложения — `5bda275c816df79f99e138f8ed3b86c484836700`. Сводное ТЗ с дополнениями №1–4 сверено побайтно по двум блокам и передаётся отдельно. SHA-256 файла — `e46c244af6085a2f35c4f7ee16ce863c2f4eb96fdd761a163bb198062332394e`. Технические документы и материалы измерений в этом этапе не меняют поведение приложения.

ZIP и Git совпали по всем 234 файлам. Локальный и GitHub JUnit по 224 из 224, проверки JVM и четыре прогона Chromium успешны. Аудит ПК остановлен KI-01. Новая находка [KI-15](KNOWN_ISSUES.md) — пять неверных типов options принимаются как умолчания при локальном запуске. Исправление отдельно после S0. [Протокол и воспроизведение](TEST_REPORT.md) · [План](docs/MIGRATION.md) · [Обновлённый трекер](REQUIREMENTS_TRACKER.md).

**S0 завершён.** Промежуточные документы и инструменты сравнения — `ed37d244ef9881a04e6eb03af741ee1c96011d9d`. В повторном ZIP совпали ответы, все 30 проверок типов, SHA-256 результата и PTS. Финальная запись S0 добавляет только отчёты, [SBOM](docs/evidence/providers_s0/components.cdx.json) и [сверку №16](docs/evidence/providers_s0/actions-16.json). Её SHA можно получить через `git log -1 --format=%H -- docs/evidence/providers_s0/actions-16.json`. CI относится только к db0c84c. Сборка ARM64 и инспекция успешны. Оба аудита завершились ошибкой KI-01, общий итог failure, выдача APK пропущена. Следующий шаг — отдельное исправление KI-15. Сетевой режим не включён.

### Порядок возобновления

1. Сверить Git по AGENTS.md. В рамках S0 добавлены docs/MIGRATION.md, EXECUTION_PROVIDERS.md, REMOTE_QA.md и docs/evidence/providers_s0. Обновлены TECHNICAL_SPEC, QA, BUILD_WARNINGS, LICENSE_REVIEW, ARCHITECTURE, DECISIONS, ROADMAP, CHANGELOG, CONTRIBUTING, HANDOFF, DEVELOPMENT_STATUS, REQUIREMENTS_TRACKER, KNOWN_ISSUES, TEST_REPORT и DELIVERY_REPORT. Повторить `python scripts/check_progress.py` и `python docs/evidence/providers_s0/check_matrix.py`. При наличии исходного дополнения передать путь к TXT последней команде.
2. Сверить Pillow с официальным выпуском и advisory. При появлении исправления вести его отдельно с lock, Android recipe, описью и обоими аудитами. Сохранить приоритет этой работы.
3. Ближайшая правка до смены архитектуры — KI-15 в batchconv/api.py, отдельный тест на десять вариантов для трёх обработчиков, проверка отсутствия задачи после отказа и повтора с тем же импортом. Сохранить независимым коммитом после регрессии.
4. Затем S1 по [плану](docs/MIGRATION.md). Работу над реализацией вести в отдельной ветке от проверенного состояния. Текущее разрешение на push относится к feature/tz3. Не передавать в main или другие ветки без соответствующих полномочий. Один этап за сессию. До S2 нет маршрутизации заданий через новые интерфейсы, до успешного S2 не переходить к серверу.
5. Открыты [физическая проверка](docs/GALAXY_A05S.md), [официальный Colab](docs/COLAB_ACCEPTANCE.md), [лицензии](docs/LICENSE_REVIEW.md) и [подпись](docs/SIGNING.md). Не объявлять версию стабильной и не публиковать APK.

## Архив предыдущих этапов

## ADD-05 · испытания частоты кадров · 30.12.2026

[GitHub Actions №15](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713) проверил `5bda275c816df79f99e138f8ed3b86c484836700` из feature/tz3. **Итог — failure.** Пройдены 224 теста, сборка ARM64 и инспекция APK. Аудиты ПК и APK остановлены из-за Pillow 13.0.0, CVE-2026-137940. Выдача APK пропущена. После этого SHA изменены только документы, снимки и результаты. Стабильной версии и релизного APK нет.

`feature/tz3`, код `5bda275c816df79f99e138f8ed3b86c484836700`. Новые тесты FPS локально — 34 из 34. В [Actions №15](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713) прошли 224 из 224 тестов и Chromium. Аудит ПК заблокирован KI-01. В [протоколе](docs/FRAME_RATE.md) и [данных](docs/evidence/frame-rates.json) сохранены по 59 сценариев FFmpeg 6.1.1 и 7.1.5, по 45 MP4 без сдвига PTS, девять MKV/WebM со сдвигом до 0,5 мс, пять явных преобразований частоты. В обоих финальных прогонах stderr пуст. В комплекте для телефона 12 роликов, на ПК проверено 24 результата. Локально блокнот v1/v2 сохранил все временные метки трёх видео. Реальный Android и сеанс Colab остаются открытыми.

Локально прошла полная регрессия, 224 из 224. Обновлены docs/FRAME_RATE.md, docs/evidence/frame-rates.json и fps-local.xml. В [проверке на 10 мин](docs/FRAME_RATE.md) оба профиля сохранили 17 262 кадра при 2877/100 FPS. Сдвиг PTS нулевой, все десять отметок звука совпали при измерении с шагом 0,125 мс. Первое ожидание в тесте коротких роликов истекло через 120 с. Дополнительная проверка длинного образца выполнена отдельно с пределом ожидания 900 с и теми же критериями. Тайм-аут приложения и тесты коротких роликов не изменялись. Сверены отчёты №15, обновлены TEST_REPORT, DELIVERY_REPORT, трекер, реестр проблем, docs/QA, BUILD_WARNINGS, LICENSE_REVIEW и опись APK. См. [протокол](TEST_REPORT.md) и [реестр](KNOWN_ISSUES.md).

## Действия на момент ADD-05

1. Сверить доступность исправленной Pillow и фактические условия KI-01. До исправления оставить аудит включённым. Затем обновить оба lock-файла, рецепт, контроль версии в инспекторе и тестах, тексты лицензий и опись источников. Если всё ещё заблокировано, продолжать доступные испытания независимо от Pillow.
2. Для [Galaxy A05s](docs/GALAXY_A05S.md) и [Google Colab](docs/COLAB_ACCEPTANCE.md) есть отдельный тестовый набор с 41 незаполненной строкой. Дополнительно использовать 16 образцов из BatchConv-Geometry-QA-d1aafc1.zip с отдельным журналом. Для ADD-05 подготовлены BatchConv-FPS-QA-5bda275.zip и ещё 24 строки проверки. В [протоколе](TEST_REPORT.md) записаны SHA-256 и условия прогона. 30.12 телефон не подключён, управляемый браузер не запустился. Не переносить в матрицу результаты Linux как результаты Android или Google.
3. Проверить условия распространения и [подпись](docs/SIGNING.md). Владелец не разрешал выпуск, слияние и обращение к внешним авторам. PLAN-06 описан в [ТЗ](docs/TECHNICAL_SPEC.md) как будущая работа.
4. Хеш старой локальной сборки ниже относится к прежним доказательствам. Не подменять им APK №15 и не раздавать диагностические файлы из старых каталогов Cloud.

## История этапов

## Предыдущий этап · нестандартные размеры · 30.12.2026

Код `d1aafc1` в `feature/tz3`. В [протоколе геометрии](docs/ENCODER_GEOMETRY.md) и [измерениях](docs/evidence/geometry.json) зафиксированы результаты для ENC-02 и ADD-01. Обновлены README, CHANGELOG, RELEASE_NOTES, инструкция Galaxy A05s и трекер. 190 из 190 тестов прошли локально и в CI. На FFmpeg 6.1.1 и 7.1.5 совпали результаты 67 сценариев, на 7.1.5 пройдены ещё 18, включая входы около 8K. В комплекте для телефона 16 входов, проверенных пока только на ПК.

[GitHub Actions №14](https://github.com/tpebopfx/BatchConv-App/actions/runs/52708115655) проверил код `d1aafc1bfc7c1f133d6089a1d35a11036ef88573`. Статус **failure**. Чистая сборка ARM64 и проверка APK прошли, аудит ПК и аудит APK обнаружили CVE-2026-137940 в Pillow 13.0.0. Выдача APK пропущена. После d1aafc1 менялись только документы и отчёты. Обновлены TEST_REPORT, трекер, реестр проблем, сводка поставки, docs/QA, ACCEPTANCE, BUILD_WARNINGS, LICENSE_REVIEW и docs/evidence/actions-14. Для выпуска нужны успешный CI точного SHA кандидата, проверка на устройстве, подпись и проверка условий распространения.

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

## Откуда продолжать

1. Прочитайте AGENTS.md, этот файл, DEVELOPMENT_STATUS.md и REQUIREMENTS_TRACKER.md. Сверьте факты с TEST_REPORT.md. Не начинайте заново с GitHub 1.0.0.
2. Работайте в ветке `feature/tz3` репозитория `tpebopfx/BatchConv-App`. В этой среде её рабочее дерево — `/workspace/BatchConv-App-tz3`. Проверьте `git status -sb`, `git log -5 --oneline`, изменения и состояние ветки на GitHub. Владельцем разрешён push в рабочую ветку. Не меняйте main и не создавайте релиз.
3. В GitHub снимок `cc5e36b0e9afac2db104295aedbab01601c7becd` совпадает по дереву файлов с локальным `6c1b6a0`. Ранние идентификаторы из [журнала](docs/QA.md) относятся к отдельной истории импорта архива в `BatchConv-App-Enhanced`. Не отправляйте эту независимую историю поверх ветки GitHub.
4. Последний запуск [GitHub Actions №13](https://github.com/tpebopfx/BatchConv-App/actions/runs/52585012646) относится к `13c08e31932a2241fd325e935e9a1eed0294ae29`. Начиная с 9a86cc6 менялись только документы и доказательства. Сверить `git diff --stat 13c08e3 HEAD`. Нельзя считать более поздний HEAD проверенным GitHub по этому отчёту.

## Где остановились

Сборка и инспекция ARM64 в №13 прошли. 163 теста, JVM и три сценария Chromium успешны. GitHub завершил запуск с failure из-за двух аудитов Pillow 13.0.0. APK не выгружен. Отчёты в docs/evidence/actions-13 и actions-13.xml. Последняя репетиция release с временным ключом прошла, данные о нативном кеше и повторной проверке зафиксированы в TEST_REPORT.md.

При возобновлении сверьте состояние зависимостей и доступность устройств. Продолжайте по разделу «Следующие действия» ниже. Для ADD-01…04 остались проверки на устройстве. Исходная матрица по-прежнему содержит 81 подтверждённый сценарий из 112.

## Дополнение №1 · 29.12.2026

- `f15427d` добавил [требования ADD-01…04](docs/TECHNICAL_SPEC.md) и их контроль в трекере. Полный исходный текст ТЗ остаётся у владельца.
- `6a0f684` изменил batchconv/api.py, encoder.py, UI, worker, схемы Colab и notebook, tests/test_tz3.py и scripts/ui_check.py. Размер выбирается по геометрии выбранного видео.
- `e0a21d3` добавил файлы в LICENSES/upstream, ui/licenses.json, выдачу через batchconv/api.py, контроль в scripts/check_android_apk.py и tests/test_license_catalog.py.
- `609f2d8` изменил ui, BatchConvBridge.java, BatchConvWebViewClient.java, scripts/quality.sh, три сценария Chromium и тесты безопасности. В [№9](https://github.com/tpebopfx/BatchConv-App/actions/runs/52526118812) успешны минимальная установка, 143 теста, JVM и Chromium. Обнаружена KI-01.
- `9c316a0` добавил ProjectLink.java и ProjectLinkTest.java, проверку в scripts/test_transfers.sh, DEX и tests/test_frontend_security.py. Изменены оба класса Android и ui/app.js. Локально дважды по 143 теста, проверены сборка с готовыми библиотеками и обработка ссылок на модели Android.
- Сценарий scripts/ui_check.py теперь закрывает повторное приветствие при создании снимков. Обновлены README, CONTRIBUTING, CHANGELOG, RELEASE_NOTES, KNOWN_ISSUES, docs/QA и 7 изображений. Все три сценария Chromium пройдены. Подробности в [протоколе](TEST_REPORT.md).
- В №9 для 609f2d8 пройдены сборка и инспекция APK, оба аудита заблокированы KI-01. Отчёты в docs/evidence/actions-9. При повторной проверке 0e31d9a в scripts/ui_check.py, ui_transitions.py и ui_addendum.py заменено нестабильное ожидание Playwright через eval. Три прогона и 10 повторов смены порта прошли. Для 65c9fae прошли все 143 теста и три сценария Chromium в Actions и из ZIP на ПК. В docs/evidence сохранены JUnit и аудит ПК №10. В №10 остановка на недоступной загрузке Apache Ant 1.9.4. Для устранения изменены scripts/prepare_android.sh, buildozer.spec и README_APK.md. В CI используется системный Ant из Ubuntu. На ПК проверены пакет 1.10.14, выбор пути без сети, 9 тестов, bash -n и actionlint. В ea6fcef на GitHub подтверждено использование системного Ant 1.10.14 без загрузки с archive.apache.org. Блокировки KI-01, KI-02, KI-03, KI-07 остаются.

## История до дополнения №1

[GitHub Actions №8](https://github.com/tpebopfx/BatchConv-App/actions/runs/52477411585) завершился с **failure**. 133 из 133 pytest, JVM, Chromium, минимальная установка, подготовка SDK, чистая сборка ARM64 и статическая проверка прошли. Аудиты ПК и APK нашли CVE-2026-137940 в Pillow 13.0.0. Выдача APK пропущена. В [протоколе](TEST_REPORT.md) есть ссылки на отчёты и хеши. Статус требований — [81 из 112](REQUIREMENTS_TRACKER.md). Остались 30 проверок на Android и одна в официальной сессии Colab.

- В `4e93917` исправлены обработка stderr FFmpeg, проверка CRC и временных меток в batchconv/converters.py и notebook. Тесты находятся в tests/test_media_verification.py и tests/test_tz3.py. Старый файл BatchConv-QA-093.patch уже применён.
- В `59d5e7d` и `2c87fc7` изменены .github/workflows/build-android.yml, quality.yml, scripts/check_audit.py, audit_android.py, prepare_android.sh, quality.sh и tests/test_audit.py. Проверен отказ при недоступном источнике аудита. Исправлен поиск avdmanager после сбоя №7. QA-008 и QA-093 прошли в №7 и №8.
- В `dd2c44a` изменены BatchConvBridge.java, DocumentTransfers.java, ui/app.js, messages.json, scripts/ui_check.py, scripts/quality.sh, quality.yml, scripts/check_android_apk.py, tests/test_frontend_security.py, tests/test_tz3.py, scripts/test_transfers.sh и tests/java/DocumentTransfersTest.java. Проверены очередь, контроль размера, отказ close и повтор одного файла Colab. Остаётся KI-13. См. [ADR-11](DECISIONS.md).
- В `4f5aa28` сохранён JUnit. После перерыва сверены итог сборки и оба аудита. Их копии в docs/evidence/actions-8/. Обновлены HANDOFF.md, DEVELOPMENT_STATUS.md, TEST_REPORT.md, KNOWN_ISSUES.md, REQUIREMENTS_TRACKER.md, RELEASE_NOTES.md и DELIVERY_REPORT.md. Исходные журналы не включены.

### Как различать артефакты

Исходный APK из прежней локальной проверки имел SHA-256 `daf39e9afb731f28f29ccfae59962c2bd81a18ba068754e04f425de243ab7fb4`. Именно к нему относится необязательный аргумент scripts/check_progress.py. Для dd2c44a результаты локальной повторной упаковки и чистой сборки GitHub различаются. Смотрите [опись №8](docs/evidence/actions-8/components.cdx.json). Не подменяйте бинарный файл GitHub локальным. Ключ владельца не использовался. Не удаляйте установленную версию ради смены подписи, так можно потерять данные.

В этой среде вспомогательные пробы находятся в /workspace/scratch/tz3-ci. Каталоги bridge-probe и ff8 содержат тесты с временным провайдером и FFmpeg 8.0.2 для Linux. Они дополняют репозиторные тесты. Новому окружению эти каталоги для сборки не нужны.

## Следующие действия

1. Для SEC-01 по указанию владельца дождитесь рабочей версии Pillow с исправлением CVE-2026-137940. Когда будет доступно исправление, обновите desktop lock и recipes/pillow, проверьте патч, чистую инсталляцию и отсутствие уязвимости у фактической версии из APK. Не добавляйте исключение ради зелёного CI.
2. QA-009 уже пройден локально. В двух сборках libwebp 1.6.0 и одинаковые хеши всех 135 ELF. Это предыдущее сравнение в одной среде. Между локальной упаковкой dd2c44a и CI №8 совпали хеши 55 из 135 ELF. При следующей смене рецепта повторите сравнение в пустом каталоге, обновите SBOM, SHA-256 и аудит. Результаты текущего сравнения — [android-builds.json](docs/evidence/android-builds.json).
3. Для ADD-01…04 на устройстве проверить размеры и выход FFmpeg, открытие ссылок и копирование без обработчика, 46 карточек в авиарежиме и hideWelcome после остановки процесса, включая повторное включение. При доступе к ARM64 выполните оставшиеся QA-013…028 и реальные импорты и экспорты. Для KI-13 нужны QA-043…045, QA-095…097 и QA-106 на обеих сторонах границы API 28 и 29. Запишите версию WebView, размер страницы, запуск в авиарежиме, работающие кодеки и поведение после отмены. Условия и оставшиеся сценарии см. в [матрице](docs/ACCEPTANCE.md).
4. QA-085 на движущемся эталоне подтверждён, KI-10 описывает ограничения. Для QA-112 владелец запросил проверку на синтетических образцах при наличии доступа. Используйте [порядок Colab](docs/COLAB_ACCEPTANCE.md) только в разрешённой официальной сессии. Не запрашивайте пароль и не используйте личные файлы. Для KI-03 передайте владельцу [список решений](docs/LICENSE_REVIEW.md).
5. После этапа обновите статус, трекер, отчёт, решения и этот файл. Сделайте отдельный commit. Следуйте AGENTS.md. Для стабильной версии обязателен успешный запуск GitHub Actions на том же SHA.

## Где запускать

В этой среде доступны `/workspace/clean314` для тестов, `/workspace/android-env` для Buildozer, JDK 17 и системный Chromium. В новой среде следуйте [CONTRIBUTING.md](CONTRIBUTING.md) и [README_APK.md](README_APK.md). Системный браузер выбирается через CHROMIUM. Локальная сборка из исходного этапа находится в bin и verified старого рабочего дерева. Оба каталога исключены из Git. Публикационный ключ и данные владельца не входят в проект.

## Синхронизация трекера

Команда `python scripts/check_progress.py` сверяет 29 исходных задач и 4 дополнения, 112 сценариев, шесть пунктов P2, ссылки и доказательства. Передайте путь к сохранённому APK дополнительным аргументом для проверки SHA-256. При изменении статуса QA одновременно обновляйте docs/ACCEPTANCE.md, строку трекера, счётчики и доказательства. Для новой сборки сначала обновите комплект доказательств.
