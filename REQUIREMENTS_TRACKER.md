# Трекер требований · ТЗ 3.0 и дополнения №1–5

## Сверка KI-37…41 · 02.01.2027

[Протокол для 1f89b46](docs/evidence/recheck-n/README.md) подтверждает повторные проверки на Linux, в Chromium и в Android CI. Результат аудитов SEC-01 остаётся BLOCKED. Проверки устройства не закрыты. Учёт прежний — 81 из 112 проверок основного ТЗ и 34 из 120 проверок дополнения №4. Новых требований и отдельных зачётов за повторную регрессию нет.

## Дополнение №5 · Android

[Условия NTF](docs/TECHNICAL_SPEC.md) учитываются отдельно от 112 и 120 проверок предыдущих ТЗ.

| ID | Приоритет | Статус | Проверка и следующее действие |
| --- | --- | --- | --- |
| NTF-01 | P1 | IMPLEMENTED | [Robolectric и pytest](docs/evidence/ntf/report.json) проверили прогресс, смену задания, завершение и тайм-аут. [KI-36](docs/evidence/ntf/ki36/local.json) проверена на Linux с FFmpeg. [Сборка и инспекция №24](docs/evidence/ntf/ki36/actions-24.json) пройдены, оба аудита выявили KI-01. На телефоне проверить фон, завершение и выключение экрана |
| NTF-02 | P1 | IMPLEMENTED | [FFmpeg и очередь](docs/evidence/ntf/tests.xml), Chromium и [действия Android](docs/evidence/ntf/robo/README.md) проверены отдельно. Осталось управление из шторки на устройстве |
| NTF-03 | P1 | IMPLEMENTED | [Robolectric и JVM](docs/evidence/ntf/report.json) проверили RU/EN, акцент, данные и запрос разрешения. Осталось проверить системное оформление и отказ на телефоне |
| NTF-04 | P1 | BLOCKED | KI-02. Нужен физический Android для [сквозных испытаний](docs/NOTIFICATION_QA.md) |

**Внутреннее структурирование.** [S2.1.0…S2.1.7](docs/S2_1.md) уточняет порядок выполнения MOD, EP, LOCAL, COL и CI дополнения №4. Статусы шагов ведутся отдельно, без изменения подсчёта 112 и 120 требований.

**Граница приёмки.** [Каталог будущих функций, этап A](docs/FUTURE_FEATURES.md) содержит 30 пунктов анализа F01…F30. Они не включены в задачи текущего ТЗ, QA-001…112 и [матрицу дополнения №4](docs/REMOTE_QA.md). Решение о реализации не принято. PLAN-04 и PLAN-06 сохраняют прежние статусы. Будущие критерии обучения и обновлений описаны в разделе 13 отчёта.

Основа — §03 и приложение А от 28.12.2026. Исходный локальный код — `d276a52`, импорт в GitHub — `cc5e36b`. Идентификаторы §03 сохранены. Этапы документации и передачи относятся к §01…03, §31…36 и приложениям. Каждая строка QA ниже связана с задачей и наследует её приоритет. Ожидаемые результаты приведены в [матрице](docs/ACCEPTANCE.md), условия — в [отчёте](TEST_REPORT.md), коды KI — в [реестре проблем](KNOWN_ISSUES.md).

**VERIFIED** означает подтверждение в указанной среде. Одинаковые шаги на Android требуют отдельного доказательства. **IMPLEMENTED** означает наличие кода до проверки, **IN_PROGRESS** — частичное выполнение, **NOT_STARTED** — работа не начата, **BLOCKED** — требуется указанное внешнее условие. Не вычисляйте готовность релиза как процент успешно выполненных тестов.

## Дополнение №4 · исполнители · 31.12.2026

[Продолжение трекера по всем 120 ID](docs/REMOTE_QA.md) включает требование, приоритет, контрольный этап, статус, тест или следующее действие. Используйте три цифры после дефиса. Например, CI-001 и CI-01 относятся к разным матрицам. Статусы исходной приёмки ниже сохранены.

| Группа | Проверок | P0 | P1 | VERIFIED | IN_PROGRESS | IMPLEMENTED | BLOCKED | NOT_STARTED |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MOD · Модули | 5 | 4 | 1 | 5 | 0 | 0 | 0 | 0 |
| EP · Контракт исполнителя | 10 | 9 | 1 | 9 | 1 | 0 | 0 | 0 |
| LOCAL · Локальная регрессия | 15 | 14 | 1 | 13 | 2 | 0 | 0 | 0 |
| COL · Ручной Colab | 9 | 8 | 1 | 6 | 2 | 0 | 1 | 0 |
| NET · Сервер и безопасность | 21 | 20 | 1 | 0 | 0 | 0 | 0 | 21 |
| TR · Передача и восстановление | 23 | 14 | 9 | 0 | 0 | 0 | 0 | 23 |
| MED · Медиа и платформы | 15 | 9 | 6 | 0 | 0 | 0 | 2 | 13 |
| MIG · Совместимость и миграция | 5 | 5 | 0 | 0 | 1 | 0 | 0 | 4 |
| UI · Интерфейс | 9 | 3 | 6 | 0 | 0 | 0 | 0 | 9 |
| CI · Сборка и выпуск | 8 | 7 | 1 | 1 | 1 | 0 | 3 | 3 |
| **Всего** | **120** | **93** | **27** | **34** | **7** | **0** | **6** | **73** |

[Девять исходных наблюдений](docs/PRE_S3_REVIEW.md) проверены повторно на a72169e. [Результаты стабилизации](docs/STABILIZATION_S2.md) подтверждают QA-056 и четыре повторно открытых сценария дополнения на ПК.

## 29 задач §03

| ID | Приоритет | Статус | Требование | Доказательства или контроль | Оставшееся действие |
| --- | --- | --- | --- | --- | --- |
| CI-01 | P0 | VERIFIED | Устранить 19 ошибок Ruff в Python и notebook (04). | Ruff, QA-002…003 | После правок повторять генерацию и линтер |
| CI-02 | P0 | VERIFIED | Воспроизводимые тестовые зависимости, jsonschema, наличие FFmpeg и контроль пропусков (04). | QA-001…004, 286 тестов без пропусков на 5fd8796 | Сохранять lock и контроль пропусков при обновлениях |
| CI-03 | P0 | VERIFIED | Переписать сборку SQL в HistoryDatabase, проверить миграции и Bandit (05). | QA-006, QA-100, test_migration_preserves_v1_and_rolls_back | Проверено в SQLite на ПК. Обновление Android отдельно в REL-01 |
| SEC-01 | P0 | BLOCKED | Проверить предупреждение ImageMath, закрыть выбор декодеров и ввести проверку зависимостей (06). | QA-007…008, [ПК](docs/evidence/actions-15/desktop-audit.json) и [APK](docs/evidence/actions-15/android-audit.json) №15 | KI-01. Нужна исправленная версия и повторный аудит |
| SEC-02 | P0 | IMPLEMENTED | Обновить реальный Android-рецепт Pillow, проверить ARM64-модули и их версии (07). | APK, SBOM, _imaging, _webp | KI-02. После чистой сборки проверить импорт на устройстве ARM64 |
| AND-01 | P0 | BLOCKED | Открывать, обслуживать и уничтожать WebView в UI-потоке Android (08–09). | Компиляция Java, QA-014 | KI-02. Проверить Looper при создании и закрытии |
| AND-02 | P0 | BLOCKED | Дождаться готовности сервера, восстановить экран после ошибки без второго сервера (08–09). | main.py, health, QA-013…022 | KI-02. Проверить холодный старт, ошибку и повтор на Android |
| AND-03 | P0 | IMPLEMENTED | Защитить связку WebView, JS-мост, порт и токен. Ограничить навигацию и внешние вызовы (10). | QA-025, test_android_boundaries | KI-02. Проверить навигацию, токен и dev-config в WebView |
| MED-01 | P0 | BLOCKED | Подтвердить запуск FFmpeg и измерить реальные возможности каждого профиля в APK (12–14). | ELF и SBOM, QA-067…071 на ПК | KI-05. Записать диагностику кодеков из самого APK |
| MED-02 | P0 | BLOCKED | Проверить лицензионные флаги и обновление FFmpeg до распространения APK (12). | QA-012, recipes/ffmpeg, LICENSES | KI-03. Получить заключение по правам и соответствующим исходникам |
| ENC-01 | P0 | VERIFIED | Отделить срок жизни выбранного видео от одной попытки обработки (18). | QA-052…054, QA-062, test_cancel_and_retry | Проверено в локальном API. Нативный выбор отдельно в SAF-01 |
| ENC-02 | P0 | IN_PROGRESS | Исправить ориентацию, геометрию и проверку результата (20–21, 25). | QA-072…080, test_geometry, test_real_rotation, [нестандартные размеры](docs/ENCODER_GEOMETRY.md), [HEVC и поворот](docs/evidence/media-kit.json), [нагрузка](docs/evidence/encoder-stress.json) | KI-08. Проверить сложные источники, время и воспроизведение на Android |
| DATA-01 | P0 | VERIFIED | Исключить удаление активных файлов, незавершённый результат и ложный успех (18–19, 25–26). | QA-059…063, QA-093…094, QA-099 | На ПК и в CI. Выполнение на ARM64 отдельно в MED-01 |
| REL-01 | P0 | BLOCKED | Собрать ARM64 APK и доказать запуск, подпись, состав, разрешения и выравнивание (31–33). | QA-010…012, [подпись](docs/SIGNING.md), [135 ELF в CI №15](docs/evidence/actions-15/components.cdx.json) | KI-02, KI-09. Нужны устройство, успешный CI на SHA кандидата, подпись владельца и обновление |
| SAF-01 | P1 | BLOCKED | Корректный выбор одного видео и группы файлов, отмена и маршрутизация ответа (11). | Java-мост, QA-031, QA-039…046 | KI-02. Пройти системный диалог, отмену, поток без SIZE |
| CODEC-01 | P1 | IMPLEMENTED | Реальные выходы MP3 и Ogg Opus, верный набор кодеков, диагностика (13–14). | QA-067…070, FFmpeg на ПК | KI-05. Подтвердить файлы и воспроизведение на Android |
| CODEC-02 | P1 | IMPLEMENTED | Основной MP4 H.264/AAC на Android. Явный выбор запасного профиля (14, 21). | QA-071…073, QA-082, x264 в сборке | KI-05. Воспроизвести MP4 с AAC на ARM64 и явный резервный выбор |
| UI-01 | P1 | VERIFIED | Взаимоисключающие пустой список и карточки, корректные скрытые элементы (15). | QA-029…030, QA-032, Chromium | Проверено в браузере. Поведение Android входит в QA-01 |
| UI-02 | P1 | VERIFIED | Профиль каждого файла, смешанная очередь, пользовательский выбор (16). | QA-033…037, scripts/ui_check.py | Проверено в Chromium. Системный диалог отдельно в SAF-01 |
| UI-03 | P1 | IN_PROGRESS | Честный прогресс, частичный успех, пауза и отмена с подтверждением сервера (17, 19). | QA-051…065, test_control_first_pass | 3/1/1 и ETA проверены в Chromium. Проверить системные прерывания Android |
| ENC-03 | P1 | IMPLEMENTED | Разнести анализ, возможности, состояние задачи и результат по отдельным полям (17). | QA-047, QA-050, Chromium | KI-02. Проверить нативные успешный и ошибочный анализ |
| ENC-04 | P1 | IN_PROGRESS | Устранить зависание и разрешить повтор после успеха, отказа и отмены (17–19). | QA-050…060, повтор после ошибки места | KI-02. Проверить нативные отмены после прогона очереди на ПК |
| ENC-05 | P1 | VERIFIED | Корректный рост, уменьшение, единицы измерения и отклонение от цели (23). | QA-083, QA-085…087, test_size_directions, test_target_warning, Chromium | Проверена арифметика. Достижимость заданного объёма отдельно в QA-085 |
| ENC-06 | P1 | IN_PROGRESS | Привести пять режимов к проверяемым гарантиям и одинаковым правилам локально и в Colab (21–25). | QA-079…094, test_encoder.py, test_colab_worker.py | KI-08. Проверить VFR, HDR и сравнение в официальном Colab |
| DATA-02 | P1 | IN_PROGRESS | Доработать экспорт, очистку истории и ZIP без потери готовых данных (26). | QA-095…100, ZIP с одинаковыми именами | KI-02. Проверить MediaStore и повторное сохранение на Android |
| LANG-01 | P1 | IN_PROGRESS | Полная локализация RU/EN и сохранение выбора на случайном порту (27–28). | QA-101…105, Chromium, два каталога | KI-06. Проверить системные сообщения Android и смену порта |
| CLOUD-01 | P1 | IMPLEMENTED | Безопасная подготовка notebook и подтверждение сохранения двух файлов (29). | QA-106…110, test_notebook_replay | KI-02, KI-07. Проверить частичное сохранение и ручной цикл |
| CLOUD-02 | P1 | IMPLEMENTED | Ручные задания для обычного конвертера и очереди через Colab (30, отдельный этап). | QA-111, test_colab_mixed_batch_and_no_local_engine | KI-07. Пройти QA-112 с пакетом и открыть результаты |
| QA-01 | P1 | BLOCKED | Интеграционные проверки UI, API, бинарного файла и физического телефона (32–36 и приложения). | Полная регрессия на ПК, Chromium и статическая проверка APK | KI-02, KI-09. Нужны телефон и проверка финального кандидата |

## [Дополнение №1](docs/TECHNICAL_SPEC.md) · 29.12.2026

| ID | Приоритет | Статус | Требование | Проверки | Оставшееся действие |
| --- | --- | --- | --- | --- | --- |
| ADD-01 | P1 | IMPLEMENTED | Автоматический размер исходника и отдельный выбор результата | test_size_preview_matches_plan, test_new_resolution_real_output_and_colab, scripts.ui_check, scripts.ui_addendum, [проверки размеров](docs/ENCODER_GEOMETRY.md) | Подтвердить APK на устройстве и ручную сессию Colab |
| ADD-02 | P1 | IMPLEMENTED | Боковая навигация и точные адреса GitHub и Telegram | scripts.ui_addendum, ProjectLinkTest.java, test_only_project_links_from_an_explicit_android_gesture | KI-02. Проверить внешние приложения, отсутствие обработчика, копирование и возврат на Android |
| ADD-03 | P1 | IMPLEMENTED | Офлайн-каталог лицензий и раздел о проекте | test_all_notices_available_offline, scripts.ui_addendum, 46 карточек и 57 файлов в APK №15 | KI-02. Проверить чтение в WebView без сети, правовая проверка KI-03 |
| ADD-04 | P1 | IMPLEMENTED | Приветственное окно с запоминанием выбора | scripts.ui_addendum, повторный запуск, модель смены порта, отмена отключения | KI-02. Проверить SharedPreferences после перезапуска процесса |

## [Дополнение №3](docs/TECHNICAL_SPEC.md) · 30.12.2026

| ID | Приоритет | Статус | Требование | Проверки | Оставшееся действие |
| --- | --- | --- | --- | --- | --- |
| ADD-05 | P1 | IMPLEMENTED | Точная дробная частота видео в конвертере и энкодере | [Протокол FPS](docs/FRAME_RATE.md), tests/test_fps.py, scripts.ui_fps, scripts.check_fps, QA-078 | KI-02. Повторить импорт, экспорт и отображение с физического Android |

## Планы §03 после стабилизации

Для P2 введены локальные идентификаторы. Переход к этим задачам требует отдельного согласования объёма.

| ID | Приоритет | Статус | Задача и будущая проверка |
| --- | --- | --- | --- |
| PLAN-01 | P2 | NOT_STARTED | Профили редакторов. Импорт образцов в целевые редакторы |
| PLAN-02 | P2 | NOT_STARTED | Сравнение коротких фрагментов. Проверка границ интервала |
| PLAN-03 | P2 | NOT_STARTED | Измерение качества на неизменяемом наборе образцов |
| PLAN-04 | P2 | NOT_STARTED | Аппаратное ускорение дополнительных профилей. Проверка на разных SoC |
| PLAN-05 | P2 | NOT_STARTED | Возобновляемая передача. Реализация отложена до S3–S5 дополнения №4. Приёмка NET и TR, прерывание и удаление |
| PLAN-06 | P2 | NOT_STARTED | [Дополнение №2](docs/TECHNICAL_SPEC.md). Обновление компонентов через официальные источники GitHub. В ТЗ заданы UPD-01…07. Реализация отложена до проверки платформы и канала поставки |

## 112 сценариев приложения А

Краткие условия приведены для поиска. При статусе IMPLEMENTED или IN_PROGRESS выполните оставшиеся утверждения из соответствующей строки матрицы. Для BLOCKED сначала получите указанную среду. Групповая задача может оставаться открытой при пройденном отдельном сценарии.

| Сценарий | Задача | Приоритет | Статус | Что проверить | Основание или оставшаяся проверка |
| --- | --- | --- | --- | --- | --- |
| QA-001 | CI-02 | P0 | VERIFIED | Установить только заявленный тестовый lock в пустом окружении | pip check, импорт зависимостей в чистом Python 3.14 |
| QA-002 | CI-01 | P0 | VERIFIED | Запустить ruff check . из корня с включённым notebook | ruff check . |
| QA-003 | CI-01 | P0 | VERIFIED | Проверить повторную генерацию notebook и каталогов локализации | scripts/generate.py, сравнение SHA-256, nbformat.validate |
| QA-004 | CI-02 | P0 | VERIFIED | Запустить полный набор pytest в окружении с эталонными кодеками | pytest на ПК и в GitHub Actions №21, 286 из 286 · [JUnit](docs/evidence/foundation/actions-21.xml) |
| QA-005 | CI-02 | P0 | VERIFIED | Подготовить отдельный образ без FFmpeg | Docker без FFmpeg и сети · scripts/no_media_check.py, JPEG 47×53 и ffmpeg_unavailable |
| QA-006 | CI-03 | P0 | VERIFIED | Запустить Bandit с релизным порогом и тест SQLite с Unicode и апострофом | Bandit -ll, test_sql_paging_and_unicode |
| QA-007 | SEC-01 | P0 | VERIFIED | Подставить новый нерассмотренный advisory в тест политики | test_reject_nonfree_and_incomplete_audit |
| QA-008 | SEC-01 | P0 | VERIFIED | Смоделировать недоступный источник данных аудита | test_unavailable_audit_source, HTTP 503 на локальном прокси, Incomplete audit, CI №7 и №8 |
| QA-009 | SEC-02 | P0 | VERIFIED | Сравнить холодную и повторную сборку после изменения рецепта | QA-009 · libwebp 1.6.0 в чистой и повторной сборках, совпали SHA-256 всех 135 ELF, docs/evidence/android-builds.json |
| QA-010 | REL-01 | P0 | VERIFIED | Передать проверке APK два файла, один устаревший | test_apk_guard_multiple_and_stale |
| QA-011 | REL-01 | P0 | VERIFIED | Проверить заведомо неверные package, подпись и ABI в тестовых отчётах | test_reject_invalid_apk_report |
| QA-012 | MED-02 | P0 | VERIFIED | Передать анализатору отчёт -buildconf с --enable-nonfree | test_reject_nonfree_and_incomplete_audit |
| QA-013 | AND-02 | P0 | BLOCKED | Установить совместимый debug APK и запустить без интернета | Реальное устройство · KI-02 |
| QA-014 | AND-01 | P0 | BLOCKED | Сверить Looper при создании, настройке и уничтожении WebView | Реальное устройство · KI-02 |
| QA-015 | AND-02 | P0 | BLOCKED | Задержать сервер на время больше прежних 150 мс | Реальное устройство · KI-02 |
| QA-016 | AND-02 | P0 | BLOCKED | Имитировать недоступный health | Реальное устройство · KI-02 |
| QA-017 | AND-02 | P0 | BLOCKED | Имитировать недоступный Java-класс | Реальное устройство · KI-02 |
| QA-018 | AND-02 | P0 | BLOCKED | Временно не отдать app.js тестовому клиенту | Реальное устройство · KI-02 |
| QA-019 | AND-01 | P0 | BLOCKED | Открыть выбор файла и вернуться без выбора 10 раз | Реальное устройство · KI-02 |
| QA-020 | AND-01 | P0 | BLOCKED | Свернуть приложение во время анализа и вернуться | Реальное устройство · KI-02 |
| QA-021 | AND-01 | P0 | BLOCKED | Пересоздать Activity при незавершённом старом callback | Реальное устройство · KI-02 |
| QA-022 | AND-01 | P0 | BLOCKED | Имитировать остановку renderer в тестовой среде | Реальное устройство · KI-02 |
| QA-023 | AND-01 | P0 | BLOCKED | Открыть клавиатуру у поля целевого размера с жестовой навигацией | Реальное устройство · KI-02 |
| QA-024 | AND-01 | P0 | BLOCKED | Сменить на системную навигацию кнопками и крупный текст | Реальное устройство · KI-02 |
| QA-025 | AND-03 | P0 | VERIFIED | Проверить отказ запроса без токена и с несогласованным origin | test_android_boundaries, test_api_auth_upload_convert_status_and_download |
| QA-026 | AND-03 | P0 | BLOCKED | Проверить /api/dev-config на Android | test_android_boundaries в режиме Android на ПК · KI-02 |
| QA-027 | AND-03 | P0 | BLOCKED | Открыть разрешённую ссылку Telegram | Реальное устройство · KI-02 |
| QA-028 | REL-01 | P0 | BLOCKED | Запустить на PAGE_SIZE=16384 | Реальное устройство · KI-02 |
| QA-029 | UI-01 | P1 | VERIFIED | Открыть пустой конвертер | scripts/ui_check.py · Chromium |
| QA-030 | UI-01 | P1 | VERIFIED | Добавить WAV | scripts/ui_check.py · Chromium |
| QA-031 | SAF-01 | P1 | BLOCKED | Добавить .WAV с заглавным расширением через SAF | Реальное устройство · KI-02 |
| QA-032 | UI-01 | P1 | VERIFIED | Удалить последний файл | scripts/ui_check.py · Chromium |
| QA-033 | UI-02 | P1 | VERIFIED | Добавить WAV, PNG и MP4 | scripts/ui_check.py · Chromium |
| QA-034 | UI-02 | P1 | VERIFIED | Назначить вручную AAC одному WAV, добавить второй WAV | scripts/ui_check.py · Chromium |
| QA-035 | UI-02 | P1 | VERIFIED | Сменить язык и тему после ручного выбора | scripts/ui_check.py · Chromium |
| QA-036 | UI-02 | P1 | VERIFIED | Убрать доступность выбранного вручную кодека при повторном probe | scripts/ui_check.py · управляемое исчезновение AAC при повторном запросе |
| QA-037 | UI-02 | P1 | VERIFIED | Добавить неподдерживаемый файл вместе с корректным | scripts/ui_check.py · Chromium |
| QA-038 | SEC-01 | P0 | VERIFIED | Выбрать файл с неверным расширением относительно содержимого | test_upload_mismatch_animated_and_unicode |
| QA-039 | SAF-01 | P1 | BLOCKED | Отменить выбор в энкодере и выбрать четыре документа в конвертере | Реальное устройство · KI-02 |
| QA-040 | SAF-01 | P1 | BLOCKED | Выбрать видео и перейти на другую вкладку до окончания копирования | Реальное устройство · KI-02 |
| QA-041 | SAF-01 | P1 | BLOCKED | Выбрать тот же документ после удаления | Реальное устройство · KI-02 |
| QA-042 | SAF-01 | P1 | VERIFIED | Выбрать 21 небольшой файл | scripts/ui_check.py · 21 файла в Chromium |
| QA-043 | SAF-01 | P1 | BLOCKED | Провайдер не сообщает SIZE | Реальное устройство · KI-02 · DocumentTransfersTest на JVM, нужен системный провайдер |
| QA-044 | SAF-01 | P1 | BLOCKED | Прервать чтение провайдера в середине | Реальное устройство · KI-02 · DocumentTransfersTest на JVM, нужен системный провайдер |
| QA-045 | SAF-01 | P1 | IMPLEMENTED | Проверить границы 524 288 000 и 524 288 001 байт при достаточном месте | Реальное устройство · DocumentTransfersTest и запись на диск с тестовым провайдером на JVM. Реальные MP4 через Flask 200 и 413. Нужна проверка SAF по [инструкции](docs/GALAXY_A05S.md), KI-13 |
| QA-046 | SAF-01 | P1 | VERIFIED | Использовать длинное имя с кириллицей, эмодзи и несколькими точками | test_upload_mismatch_animated_and_unicode + Chromium, 320 px |
| QA-047 | ENC-03 | P1 | VERIFIED | Успешный анализ браузерного MP4 | scripts/ui_check.py · Chromium |
| QA-048 | ENC-03 | P1 | BLOCKED | Успешный нативный анализ | Реальное устройство · KI-02 |
| QA-049 | ENC-03 | P1 | BLOCKED | Ошибка нативного анализа | Реальное устройство · KI-02 |
| QA-050 | ENC-03 | P1 | VERIFIED | Начать A и сразу выбрать B, ответ A задержать | scripts/ui_check.py · задержка A, выбор B и удаление A |
| QA-051 | ENC-04 | P1 | VERIFIED | Дважды быстро нажать запуск | scripts/ui_transitions.py · один POST, одно задание и один рабочий каталог |
| QA-052 | ENC-01 | P0 | VERIFIED | Имитировать потерю ответа POST и его повтор с тем же ключом | test_retry_identity_retention_archive, Chromium |
| QA-053 | ENC-01 | P0 | VERIFIED | Повторить ключ с изменёнными настройками | test_retry_identity_retention_archive |
| QA-054 | ENC-04 | P1 | VERIFIED | Завершить кодирование и повторить на том же видео | test_retry_identity_retention_archive, Chromium |
| QA-055 | ENC-01 | P0 | VERIFIED | Две попытки одного входа со своими passlog | test_two_pass_attempts_and_cancel_before_read |
| QA-056 | ENC-04 | P1 | VERIFIED | Отменить queued до первого чтения | test_two_pass_attempts_and_cancel_before_read, test_cancelled_waiting и 20 отмен на паузе FFmpeg с повтором 202 |
| QA-057 | UI-03 | P1 | VERIFIED | Приостановить первый проход и продолжить | scripts/ui_transitions.py · тот же процесс и этап, при расчёте ETA вычтено время паузы |
| QA-058 | ENC-04 | P1 | VERIFIED | Отменить задачу из paused | scripts/ui_transitions.py · FFmpeg завершён при отмене из паузы, повтор доступен после подтверждения |
| QA-059 | DATA-01 | P0 | VERIFIED | Отменить между проходами | test_cancel_boundary[between_passes] |
| QA-060 | DATA-01 | P0 | VERIFIED | Отменить во время проверки результата | test_cancel_boundary[verify] |
| QA-061 | DATA-01 | P0 | VERIFIED | Отправить отмену одновременно с публикацией | test_concurrent_publish_cancel_and_zip_clear |
| QA-062 | ENC-01 | P0 | VERIFIED | Запросить DELETE активного импорта | test_retry_identity_retention_archive |
| QA-063 | ENC-01 | P0 | VERIFIED | Имитировать queue_full | test_racing_queue_full_preserves_native_saf_import_for_retry |
| QA-064 | UI-03 | P1 | VERIFIED | Убрать связь на три опроса | scripts/ui_check.py · Chromium |
| QA-065 | UI-03 | P1 | VERIFIED | Получить 3 успеха, 1 ошибку и 1 отмену | scripts/ui_transitions.py · 3/1/1 и сверка ZIP по именам, содержимому и CRC |
| QA-066 | DATA-01 | P0 | VERIFIED | Завершить приложение в ходе работы и открыть снова | test_missing_lame_and_restart, восстановление БД на ПК |
| QA-067 | CODEC-01 | P1 | VERIFIED | Подать таблицу с libvpx и libvpx-vp9 | test_codec_names |
| QA-068 | CODEC-01 | P1 | VERIFIED | Убрать libmp3lame, оставить только decoder mp3 | test_missing_lame_and_restart |
| QA-069 | CODEC-01 | P1 | VERIFIED | Проверить выбранную сборку MP3 на реальном WAV | test_optional_ffmpeg_audio_profiles_roundtrip, verify_profile |
| QA-070 | CODEC-01 | P1 | VERIFIED | Проверить Ogg Opus | test_optional_ffmpeg_audio_profiles_roundtrip, verify_profile |
| QA-071 | CODEC-02 | P1 | VERIFIED | Подать немое видео | test_real_silent_hd, test_target_size_worker_does_not_reserve_audio_bitrate_for_silent_video |
| QA-072 | CODEC-02 | P1 | VERIFIED | Подать 3840 × 2160 SDR | test_4k_orientation_sound_and_seek[0], перемотка, AAC и цветовая метка |
| QA-073 | ENC-02 | P0 | VERIFIED | Подать 3840 × 2160 с углом −90° | test_4k_orientation_sound_and_seek[-90], два декодированных кадра |
| QA-074 | ENC-02 | P0 | VERIFIED | Подать портретный 720 × 1280 и максимум 1080p | test_geometry, test_fit_dimensions_preserves_portrait_and_prevents_upscale |
| QA-075 | ENC-02 | P0 | VERIFIED | Проверить квадратный и сверхширокий эталоны | test_geometry |
| QA-076 | ENC-02 | P0 | VERIFIED | Проверить неквадратные пиксели с известным DAR | test_sar_round_reference · круг и SAR 16:15 |
| QA-077 | ENC-02 | P0 | VERIFIED | Проверить файл с cover art перед основным видео | test_cover_before_movie · заголовок с обложкой перед основным потоком |
| QA-078 | ENC-02 | P0 | VERIFIED | Выбрать исходную частоту 30000/1001 и VFR | test_source_timestamps_and_sound · сверка PTS и трёх импульсов · [ADD-05](docs/FRAME_RATE.md) |
| QA-079 | ENC-02 | P0 | VERIFIED | Подать HDR без выбора политики | test_hdr_policy_real_metadata · подтверждённые теги PQ/HLG |
| QA-080 | ENC-02 | P0 | VERIFIED | Подать HLG с включённым HDR→SDR без необходимых фильтров | test_hdr_policy_real_metadata · HLG без фильтров, проверка варианта remux |
| QA-081 | ENC-02 | P0 | VERIFIED | Подать BT.2020 без признаков PQ/HLG | test_bt2020_primaries_without_hdr_transfer_are_not_assumed_hdr |
| QA-082 | CODEC-02 | P1 | VERIFIED | Переключить quality на MPEG-4 Part 2 | test_mpeg4_fallback_does_not_receive_libx264_specific_crf_or_preset |
| QA-083 | ENC-05 | P1 | VERIFIED | Рассчитать 25 МБ на 120 с с AAC 160 кбит/с | test_size_directions |
| QA-084 | ENC-05 | P1 | VERIFIED | Подать цель, которую полностью занимает звук | test_target_bitrate_respects_audio_budget_and_validates_impossible_size |
| QA-085 | ENC-05 | P1 | VERIFIED | Обработать 120 МБ до примерно 25 МБ на контрольном файле | scripts.target_check.measure · 8435ff3, 119 760 199 → 24 347 939 и 24 341 577 байт. На шуме и при выходе на байт за ±5% есть предупреждение |
| QA-086 | ENC-05 | P1 | VERIFIED | Проверить рост 100 000 000 → 149 520 000 | test_size_directions, build_comparison |
| QA-087 | ENC-05 | P1 | VERIFIED | Проверить исходный размер 0, отсутствие данных, равенство и разницу в один байт | test_size_directions, check_size_boundaries и check_history_sizes в Chromium |
| QA-088 | ENC-06 | P1 | VERIFIED | Выполнить FFV1 с поддерживаемым целочисленным звуком | test_ffv1_integer_audio_and_float_guard |
| QA-089 | ENC-06 | P1 | VERIFIED | Проверить AAC с float-декодированием | test_ffv1_integer_audio_and_float_guard |
| QA-090 | ENC-06 | P1 | VERIFIED | Проверить remux с двумя аудио и субтитрами | test_remux_multiple_tracks |
| QA-091 | ENC-06 | P1 | VERIFIED | Включить удаление личных метаданных при наличии title=TEST_METADATA | test_retry_identity_retention_archive |
| QA-092 | ENC-02 | P0 | VERIFIED | Передать в проверку декодируемый файл неверной геометрии | test_refuse_substituted_valid_video · декодируемая подмена отклонена |
| QA-093 | DATA-01 | P0 | VERIFIED | Имитировать повреждённый последний участок второй аудиодорожки | test_verify_damaged_second_track, overwrite и bit_flips, CI №7 и №8, FFmpeg 6.1.1 и 7.1.5 |
| QA-094 | DATA-01 | P0 | VERIFIED | Имитировать недостаток места на втором проходе | test_low_space_after_first_pass |
| QA-095 | DATA-02 | P1 | BLOCKED | Сохранить результат через MediaStore | Реальное устройство · KI-02 |
| QA-096 | DATA-02 | P1 | BLOCKED | Отменить создание документа на API 28 | Реальное устройство · KI-02 · DocumentTransfersTest на JVM, нужен системный провайдер |
| QA-097 | DATA-02 | P1 | BLOCKED | Нажать экспорт двух результатов подряд | Реальное устройство · KI-02 · DocumentTransfersTest на JVM, нужен системный провайдер |
| QA-098 | DATA-02 | P1 | VERIFIED | Создать ZIP из двух одноимённых результатов | test_retry_identity_retention_archive |
| QA-099 | DATA-02 | P1 | VERIFIED | Очистить историю во время ZIP | test_concurrent_publish_cancel_and_zip_clear · локальный ZIP, MediaStore отдельно |
| QA-100 | CI-03 | P0 | VERIFIED | Загрузить более 50 записей с одинаковыми секундами создания | test_sql_paging_and_unicode, 103 записи |
| QA-101 | LANG-01 | P1 | VERIFIED | Сменить язык RU→EN при открытом энкодере | scripts/ui_transitions.py · RU→EN, названия вкладок, настройки, описание режима и 10 полей анализа |
| QA-102 | LANG-01 | P1 | VERIFIED | Сменить EN→RU в паузе и по завершении | scripts/ui_transitions.py · EN→RU, подтверждены действия, проценты и тот же идентификатор попытки |
| QA-103 | LANG-01 | P1 | BLOCKED | Создать ошибку и нативный Toast в каждом языке | Реальное устройство · KI-02 |
| QA-104 | LANG-01 | P1 | BLOCKED | Проверить холодный запуск с изменившимся портом | Реальное устройство · KI-02 |
| QA-105 | LANG-01 | P1 | VERIFIED | Пройти четыре вкладки на 320 px в двух темах и двух языках | scripts/ui_transitions.py · 16 сочетаний, проверка границ, обрезки и доступности кнопок в Chromium |
| QA-106 | CLOUD-01 | P1 | BLOCKED | Сохранить только один из двух файлов Colab | JS обработал частичное сохранение. Нужен системный диалог Android · KI-02 · scripts.ui_check проверяет повтор каждого документа |
| QA-107 | CLOUD-01 | P1 | VERIFIED | Подготовить манифест без локального FFmpeg | test_offline_image_and_manual_job · PATH без кодеков, локальный JSON |
| QA-108 | CLOUD-01 | P1 | VERIFIED | Передать другой файл с тем же именем и длиной | test_schema_v2_partial_and_duplicates |
| QA-109 | CLOUD-01 | P1 | VERIFIED | Передать манифест с неизвестным ключом или противоречивым расширением | test_schema_and_worker_reject_malformed_v1 · обе проверки |
| QA-110 | CLOUD-01 | P1 | VERIFIED | Выполнить второй notebook-запуск в той же сессии | test_notebook_replay, адаптер локальной загрузки |
| QA-111 | CLOUD-02 | P1 | VERIFIED | Передать v2 с PNG, WAV и MP4 при ошибке одного элемента | test_schema_v2_partial_and_duplicates |
| QA-112 | CLOUD-02 | P1 | BLOCKED | Пройти ручной цикл в чистой официальной сессии Colab | Официальная сессия · KI-07. [Четыре локальных прогона JSON v1 и v2](docs/evidence/handoff-desktop.json), [процедура](docs/COLAB_ACCEPTANCE.md) |
