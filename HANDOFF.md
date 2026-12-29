# Передача работы

## Откуда продолжать

1. Прочитайте AGENTS.md, этот файл, DEVELOPMENT_STATUS.md и REQUIREMENTS_TRACKER.md. Сверьте факты с TEST_REPORT.md. Не начинайте заново с GitHub 1.0.0.
2. Работайте в ветке `feature/tz3` репозитория `tpebopfx/BatchConv-App`. В этой среде её рабочее дерево — `/workspace/BatchConv-App-tz3`. Проверьте `git status -sb`, `git log -5 --oneline`, изменения и состояние ветки на GitHub. Владельцем разрешён push в рабочую ветку. Не меняйте main и не создавайте релиз.
3. В GitHub снимок `cc5e36b0e9afac2db104295aedbab01601c7becd` совпадает по дереву файлов с локальным `6c1b6a0`. Ранние идентификаторы из [журнала](docs/QA.md) относятся к отдельной истории импорта архива в `BatchConv-App-Enhanced`. Не отправляйте эту независимую историю поверх ветки GitHub.
4. [Запуск №6](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832) на cc5e36b завершился ошибкой. Сборка и проверка APK прошли, провалены QA-093 и оба аудита. Ранее собранный локально APK не является артефактом этого запуска. Полного успешного запуска CI нет.

## Актуальная контрольная точка · KI-13

После `2c87fc7` исправлены BatchConvBridge.java, добавлены DocumentTransfers.java, tests/java/DocumentTransfersTest.java и scripts/test_transfers.sh. Обновлены ui/app.js, messages.json, scripts/ui_check.py, quality.sh, check_android_apk.py, quality.yml, tests/test_frontend_security.py, test_tz3.py и документация. Пройдены JVM, компиляция с Android 36, тесты Chromium и смежные pytest. Подробнее в [отчёте](TEST_REPORT.md). Сверьте последний ручной запуск на SHA правок. Если ещё не запущен, запустите build-android.yml на feature/tz3, проверьте sdkmanager, avdmanager, весь Quality, сборку и отчёты android-dependencies. Повторите полную регрессию. Не закрывайте KI-13 без устройства.

## Предыдущая контрольная точка · №7

[Запуск №7](https://github.com/tpebopfx/BatchConv-App/actions/runs/52475941332) для `59d5e7ddd19226015c31142e10285d597e4c3011`. Тесты 133/133, QA-008 и QA-093 подтверждены, аудит ПК заблокирован KI-01. Обновлены docs/evidence/actions-7.xml, оба трекера, протокол, статус и реестр. В №7 p4a не нашёл avdmanager, APK не создан. После d2e3bf9 исправлен scripts/prepare_android.sh. Подтверждён список API в p4a, подробности в [отчёте](TEST_REPORT.md). После ближайших правок повторить workflow, проверить обнаружение API 36 и аудит APK. KI-13 относится к разделам 11, 26 и 29 ТЗ. Не считать JVM проверкой физического Android.

## Предыдущая контрольная точка · проверки GitHub

Проверенный код обработки медиа — `4e93917d8db6e43da3be79a7b9630709dc8635f2`. Следующим этапом обновлены .github/workflows/build-android.yml и quality.yml, scripts/check_audit.py, audit_android.py, quality.sh, prepare_android.sh и tests/test_audit.py. Проверки и блокировки перечислены в [протоколе](TEST_REPORT.md). Повторная отправка build-android.yml во время работы отменяет текущий процесс. См. [известные ограничения](KNOWN_ISSUES.md).

## Исправление QA-093

Исходное состояние — `126faa6`. Патч BatchConv-QA-093.patch применён. Не применяйте его повторно. Изменены batchconv/converters.py, colab/BatchConv_Encoder.ipynb, tests/test_tz3.py и tests/test_media_verification.py. После включения пройдены 10 связанных тестов на каждой из двух версий FFmpeg. Подробности в [протоколе](TEST_REPORT.md). Отдельная проверка на Android остаётся обязательной.

## Предыдущие локальные проверки

После паузы обновлены регламент и шесть документов, scripts/check_progress.py, scripts/no_media_check.py, scripts/ui_transitions.py, scripts/quality.sh, scripts/ui_check.py, scripts/target_check.py, tests/test_tz3.py, ui/app.js, ui/messages.json, batchconv/encoder.py, batchconv/jobs.py, colab/encoder_worker.py и colab/BatchConv_Encoder.ipynb. Поэтапный перечень и причины — в [статусе](DEVELOPMENT_STATUS.md) и [решениях](DECISIONS.md).

Регрессия на чистой распаковке дала 112 из 112 тестов без пропусков. Chromium прошёл. Ранее были подтверждены 80 из 112 сценариев на ПК. После отказа QA-093 в CI см. актуальный [трекер](REQUIREMENTS_TRACKER.md). Собран и проверен статически ARM64 debug APK с SHA-256 `daf39e9afb731f28f29ccfae59962c2bd81a18ba068754e04f425de243ab7fb4`. Запуска на устройстве не было. Не устанавливайте поверх существующего приложения без подтверждения совместимости подписи. Удаление предыдущей версии может привести к потере данных. Доказательства в [TEST_REPORT.md](TEST_REPORT.md).

## Следующие действия

1. Для SEC-01 по указанию владельца дождитесь рабочей версии Pillow с исправлением CVE-2026-137940. Когда будет доступно исправление, обновите desktop lock и recipes/pillow, проверьте патч, чистую инсталляцию и отсутствие уязвимости у фактической версии из APK. Не добавляйте исключение ради зелёного CI.
2. QA-009 уже пройден локально. В двух сборках libwebp 1.6.0 и одинаковые хеши всех 135 ELF. Для передачи выбран APK из чистой сборки. При следующей смене рецепта повторите сравнение в пустом каталоге, обновите SBOM, SHA-256 и аудит. Результаты текущего сравнения — [android-builds.json](docs/evidence/android-builds.json).
3. При доступе к ARM64 сначала выполните QA-013…028 и реальные импорты/экспорты. Запишите версию WebView, размер страницы, запуск в авиарежиме, работающие кодеки и поведение после отмены. Условия и оставшиеся сценарии см. в [матрице](docs/ACCEPTANCE.md).
4. QA-085 на движущемся эталоне подтверждён, KI-10 описывает границы результата. Проверьте QA-045 через системный провайдер, QA-103 и QA-104 после перезапуска Android. Для каждого дефекта сначала воспроизведите отказ, исправьте причину и дополните регрессию. Сценарий QA-112 требует согласия на передачу синтетических тестовых файлов Google в официальной сессии.
5. После этапа обновите статус, трекер, отчёт, решения и этот файл. Сделайте отдельный commit. Следуйте AGENTS.md. Для стабильной версии обязателен успешный запуск GitHub Actions на том же SHA.

## Где запускать

В этой среде доступны `/workspace/clean314` для тестов, `/workspace/android-env` для Buildozer, JDK 17 и системный Chromium. В новой среде следуйте [CONTRIBUTING.md](CONTRIBUTING.md) и [README_APK.md](README_APK.md). Системный браузер выбирается через CHROMIUM. Локальная сборка из исходного этапа находится в bin и verified старого рабочего дерева. Оба каталога исключены из Git. Публикационный ключ и данные владельца не входят в проект.

## Синхронизация трекера

Команда `python scripts/check_progress.py` сверяет 29 задач, 112 сценариев, пять пунктов P2, ссылки и доказательства. Передайте путь к сохранённому APK дополнительным аргументом для проверки SHA-256. При изменении статуса QA одновременно обновляйте docs/ACCEPTANCE.md, строку трекера, счётчики и доказательства. Для новой сборки сначала обновите комплект доказательств.
