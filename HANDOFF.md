# Передача работы

## §10.3 · Если нет браузера

База `609f2d8`. Дополнены ProjectLink.java, BatchConvBridge.java, BatchConvWebViewClient.java, ui/app.js, проверка APK, тесты Java и Python, документация, матрица и трекер. javac c API 36, scripts/test_transfers.sh и 7 профильных тестов прошли. Временная модель Android на JVM проверила три ссылки, шесть отказов, выбор языка и темы, запись в буфер после нажатия и проверку значений hideWelcome. Для базы [№9](https://github.com/tpebopfx/BatchConv-App/actions/runs/52526118812) пройдены [143 теста](docs/evidence/actions-9.xml), Chromium и минимальная установка, аудит ПК выявил KI-01. Локальные JUnit FFmpeg 6 и 7 содержат те же 143 успешных случая. Общая оболочка вернула 1. Локальный APK 609f2d8 с повторным использованием нативных библиотек прошёл проверку 56 текстов. Дождаться итога №9, отдельно повторить регрессию и Actions с новой обработкой ссылок. KI-02 требует устройство. [Дополнение №1](docs/TECHNICAL_SPEC.md).

## ADD-02…04 · Меню, лицензии и приветствие

База `e0a21d3`. Обновлены ui, BatchConvBridge.java, BatchConvWebViewClient.java, scripts/quality.sh, три сценария ui_*, tests/test_frontend_security.py, трекер, CONTRIBUTING.md и DECISIONS.md. Пройдены три сценария Chromium, включая 46 карточек, повтор при 503, RU/EN, две темы, ширину 320 и 768 px, модель двух портов. Пройдены 8 тестов безопасности и каталога, javac --release 8, bash scripts/test_transfers.sh, Ruff, node --check и actionlint. Далее полный pytest, диагностика APK и GitHub Actions. Проверки на физическом устройстве открыты. [Дополнение №1](docs/TECHNICAL_SPEC.md).

## ADD-03 · Содержимое каталога

База `6a0f684`. Обновлены LICENSES, ui/licenses.json, batchconv/api.py, scripts/check_android_apk.py, tests/test_license_catalog.py и трекер. Ruff и 6 тестов по фильтру apk or notices прошли. Проверены 56 файлов, 46 компонентов, охват 18 Python-пакетов и отказы для посторонних путей. Далее подключить меню, раскрытие и приветствие. Правовая проверка KI-03 остаётся обязательной. [Дополнение №1](docs/TECHNICAL_SPEC.md).

## ADD-01 · Размер видео

База `f15427d`. Изменены batchconv/api.py и encoder.py, ui/index.html, app.js, style.css и messages.json, worker Colab, две схемы и notebook, tests/test_tz3.py и scripts/ui_check.py. 21 тест по геометрии, профилям и Colab пройден. На реальном файле 720 × 1280 получены 480 × 854 и 360 × 640 на ПК и в локальном worker. В первой версии сценария Playwright тестовая задержка захватила новый файл, после перестановки фикстур оба сценария Chromium прошли, включая смену файла и сброс размера. Ruff и node --check прошли. Далее ADD-02…04 и CI. Физический Android и Google Colab не проверены. [Дополнение №1](docs/TECHNICAL_SPEC.md).

## ТЗ 3.0 · согласованные дополнения

База `50136a0`. Добавлены docs/TECHNICAL_SPEC.md и ADD-01…04 в REQUIREMENTS_TRACKER.md, обновлены README.md и scripts/check_progress.py. Сохранён исходный снимок 50136a0, проверены чистая ветка и SHA-256 ТЗ. Набор из 112 исходных сценариев не изменён. Далее выполнить ADD-01…04, повторить регрессию, проверить CI. Блокировка KI-01 сохраняется. [Дополнение №1](docs/TECHNICAL_SPEC.md).

## Откуда продолжать

1. Прочитайте AGENTS.md, этот файл, DEVELOPMENT_STATUS.md и REQUIREMENTS_TRACKER.md. Сверьте факты с TEST_REPORT.md. Не начинайте заново с GitHub 1.0.0.
2. Работайте в ветке `feature/tz3` репозитория `tpebopfx/BatchConv-App`. В этой среде её рабочее дерево — `/workspace/BatchConv-App-tz3`. Проверьте `git status -sb`, `git log -5 --oneline`, изменения и состояние ветки на GitHub. Владельцем разрешён push в рабочую ветку. Не меняйте main и не создавайте релиз.
3. В GitHub снимок `cc5e36b0e9afac2db104295aedbab01601c7becd` совпадает по дереву файлов с локальным `6c1b6a0`. Ранние идентификаторы из [журнала](docs/QA.md) относятся к отдельной истории импорта архива в `BatchConv-App-Enhanced`. Не отправляйте эту независимую историю поверх ветки GitHub.
4. Для этой версии последний проверенный в GitHub Actions коммит приложения — `dd2c44affdbad0fcfac04a416f442021f249dd06`. Поздние коммиты с протоколами проверяйте отдельно командой `git diff --stat dd2c44a HEAD`. Не приписывайте им запуск другого SHA.

## Откуда продолжать после №8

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
3. При доступе к ARM64 сначала выполните оставшиеся QA-013…028 и реальные импорты и экспорты. Для KI-13 нужны QA-043…045, QA-095…097 и QA-106 на обеих сторонах границы API 28 и 29. Запишите версию WebView, размер страницы, запуск в авиарежиме, работающие кодеки и поведение после отмены. Условия и оставшиеся сценарии см. в [матрице](docs/ACCEPTANCE.md).
4. QA-085 на движущемся эталоне подтверждён, KI-10 описывает границы результата. Проверьте QA-045 через системный провайдер, QA-103 и QA-104 после перезапуска Android. Для каждого дефекта сначала воспроизведите отказ, исправьте причину и дополните регрессию. Сценарий QA-112 требует согласия на передачу синтетических тестовых файлов Google в официальной сессии.
5. После этапа обновите статус, трекер, отчёт, решения и этот файл. Сделайте отдельный commit. Следуйте AGENTS.md. Для стабильной версии обязателен успешный запуск GitHub Actions на том же SHA.

## Где запускать

В этой среде доступны `/workspace/clean314` для тестов, `/workspace/android-env` для Buildozer, JDK 17 и системный Chromium. В новой среде следуйте [CONTRIBUTING.md](CONTRIBUTING.md) и [README_APK.md](README_APK.md). Системный браузер выбирается через CHROMIUM. Локальная сборка из исходного этапа находится в bin и verified старого рабочего дерева. Оба каталога исключены из Git. Публикационный ключ и данные владельца не входят в проект.

## Синхронизация трекера

Команда `python scripts/check_progress.py` сверяет 29 исходных задач и 4 дополнения, 112 сценариев, пять пунктов P2, ссылки и доказательства. Передайте путь к сохранённому APK дополнительным аргументом для проверки SHA-256. При изменении статуса QA одновременно обновляйте docs/ACCEPTANCE.md, строку трекера, счётчики и доказательства. Для новой сборки сначала обновите комплект доказательств.
