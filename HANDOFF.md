# Передача работы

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
4. Последний проверенный в [GitHub Actions №11](https://github.com/tpebopfx/BatchConv-App/actions/runs/52531251567) коммит — `ea6fcef287ed86f56da234df277964c68c3b7f06`. Последние изменения приложения — `9c316a0`. Сверьте `git diff --stat ea6fcef HEAD`. Последующий коммит с документами и отчётами не получал отдельного запуска.

## Где остановились

Сборка ARM64 и проверка APK в №11 прошли. Падение №10 из-за загрузки Apache Ant устранено. Все 143 теста, обе проверки JVM и три сценария Chromium успешны. Полный CI завершился с **failure** из-за CVE-2026-137940 в Pillow 13.0.0 на ПК и в APK. На момент последней проверки исправленной версии нет. APK не выгружен. Отчёты сохранены в docs/evidence/actions-11 и actions-11.xml. Обновлены TEST_REPORT.md, DEVELOPMENT_STATUS.md, REQUIREMENTS_TRACKER.md, KNOWN_ISSUES.md, DELIVERY_REPORT.md, docs/QA.md и docs/ACCEPTANCE.md.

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
4. QA-085 на движущемся эталоне подтверждён, KI-10 описывает границы результата. Проверьте QA-045 через системный провайдер, QA-103 и QA-104 после перезапуска Android. Для каждого дефекта сначала воспроизведите отказ, исправьте причину и дополните регрессию. Сценарий QA-112 требует согласия на передачу синтетических тестовых файлов Google в официальной сессии.
5. После этапа обновите статус, трекер, отчёт, решения и этот файл. Сделайте отдельный commit. Следуйте AGENTS.md. Для стабильной версии обязателен успешный запуск GitHub Actions на том же SHA.

## Где запускать

В этой среде доступны `/workspace/clean314` для тестов, `/workspace/android-env` для Buildozer, JDK 17 и системный Chromium. В новой среде следуйте [CONTRIBUTING.md](CONTRIBUTING.md) и [README_APK.md](README_APK.md). Системный браузер выбирается через CHROMIUM. Локальная сборка из исходного этапа находится в bin и verified старого рабочего дерева. Оба каталога исключены из Git. Публикационный ключ и данные владельца не входят в проект.

## Синхронизация трекера

Команда `python scripts/check_progress.py` сверяет 29 исходных задач и 4 дополнения, 112 сценариев, шесть пунктов P2, ссылки и доказательства. Передайте путь к сохранённому APK дополнительным аргументом для проверки SHA-256. При изменении статуса QA одновременно обновляйте docs/ACCEPTANCE.md, строку трекера, счётчики и доказательства. Для новой сборки сначала обновите комплект доказательств.
