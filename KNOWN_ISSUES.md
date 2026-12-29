# Ограничения · Known issues

## Реестр на 29.12.2026

Все строки таблицы открыты. При повторной проверке укажите commit, среду и ссылку на доказательство в [протоколе](TEST_REPORT.md). Статус исполнения находится в [трекере](REQUIREMENTS_TRACKER.md).

| ID | Приоритет и область | Наблюдение | Что нужно для закрытия |
| --- | --- | --- | --- |
| KI-01 | P0 · SEC-01 | CVE-2026-137940 в Pillow 13.0.0 на ПК и в APK. В ответе аудита отсутствует исправленная версия | Обновить зависимость и рецепт после выпуска исправления, повторить оба аудита, тесты изображений и чистую сборку |
| KI-02 | P0 · AND, SAF, REL | Нет доступного ARM64 Android. Не доказаны первый старт, выбор, сохранение, восстановление и повтор | Реальные QA-013…028, QA-031, QA-039…049 и QA-095…097 на матрице устройств |
| KI-03 | P0 · MED-02 | Разрешение на распространение диагностического варианта x264 не подтверждено | Проверка GPL, исходников, прав и нативных зависимостей владельцем |
| KI-05 | P0 · MED-01, ENC-02 | Наличие ARM64 ELF подтверждено. Исполнение кодеков на Android не измерялось | Runtime, 4K, MP3, Opus, FFprobe, 4 и 16 КиБ, реальное декодирование и сохранение |
| KI-06 | P1 · UI, LANG | Chromium не воспроизводит Android-диалоги, паузу Activity и смену origin | Проверить QA-101…106, доступность, системные сообщения, обе темы и порт после перезапуска |
| KI-07 | P1 · CLOUD | Официальная сессия Google не проверена | QA-112 с разрешёнными образцами и открытием скачанного результата |
| KI-08 | P1 · ENC, DATA | Есть короткие синтетические пробы VFR, HDR, синхронизации и гонок. Длинные ролики и границы лимитов требуют проверки | Пройти оставшиеся строки матрицы с измеряемыми эталонами |
| KI-09 | P0 · REL-01 | Для cc5e36b GitHub Actions №6 завершился с ошибкой. Нет подписанной владельцем сборки и испытания обновления | Пройти все обязательные проверки на SHA кандидата, проверить сертификат, versionCode, миграцию и откат |
| KI-11 | P0 · DATA-01, QA-093 | Подтверждено на двух образцах. FFmpeg 6.1.1 сообщает ошибку в stderr, но возвращает 0. Проверка игнорирует stderr | После принятия исправления проверить целый MKV, повреждения FLAC, отмену, повторить CI и испытать на Android |
| KI-12 | P1 · REL-01 | Gradle 8.14.3 сообщил об использовании возможностей, несовместимых с Gradle 9.0. Есть предупреждения SDK и Cython | Перед обновлением инструментов разобрать предупреждения Gradle с `--warning-mode all`, проверить p4a и новую чистую сборку |

## Проверенные наблюдения

**KI-04 · закрыто локально.** В исходном процессе сборки потребовалась ручная корректировка libsharpyuv. Исправленный рецепт проверен из распакованного архива в новой папке без готовых нативных компонентов и затем повторно. В обоих APK есть все пять библиотек WebP. [Сравнение](docs/evidence/android-builds.json). В журнале CI №6 подтверждены libsharpyuv и libwebp.

**KI-10 · QA-085.** На шумовом восьмисекундном образце отклонение от 25 МБ составило −17,07% и −14,02%. Оба предупреждения показаны. На двух двухминутных контрольных роликах получены отклонения от −2,69% до −2,62%. Поведение соответствует приблизительной цели §22.5 на этих образцах. Результаты для [шума](docs/evidence/target-size.json) и [движения](docs/evidence/target-motion.json) сохранены раздельно. На другие файлы точность не гарантируется.

## Русский

- Приёмка Android не завершена. Реальный запуск WebView, авиарежим, прерывания SAF, экспорт, память, длительная нагрузка, устройства с размером страницы 16 КиБ и установка поверх предыдущей версии требуют проверки. В GitHub Actions диагностический APK собран и проверен статически. Итог CI отрицательный, подпись владельца не проверялась.
- Аудит Pillow 13.0.0 сообщает CVE-2026-137940 без указанной исправленной версии. В этой сборке нет исключения аудита. Распространение варианта FFmpeg с x264 требует проверки обязательств GPL, патентных вопросов и комплекта исходников.
- Целевой размер приблизителен. MP4 использует одну основную видеодорожку и первый аудиопоток при его наличии. Строгий FFV1 отклоняет повёрнутые видео, субтитры и неподходящее представление звука, в том числе типичный AAC с декодированием в float. MKV не гарантирует перенос произвольных субтитров, служебных данных и вложений. Удаление метаданных не гарантирует обезличивание.
- Сложные VFR/HDR, повреждения отдельных дорожек, дрейф звука, пограничные размеры и все варианты сбоев питания полностью не проверены. Android-вариант без zscale не предлагает подтверждённое преобразование HDR в SDR. Локальные VP9 и аппаратные профили не гарантируются.
- Ручной путь Colab проверен локально с заменой интерфейса передачи файлов. Официальная сессия требует отдельной проверки. В интерфейсе к очереди конвертера можно добавить одно выбранное в энкодере видео.
- Непроверенные сценарии перечислены в [матрице](docs/ACCEPTANCE.md). Данные браузерной страницы после её перезагрузки могут потребовать повторного выбора исходника.

## English

- Android runtime acceptance is pending, including offline start, WebView lifecycle, SAF interruptions, exports, sustained load, 16 KiB devices and upgrade testing. GitHub Actions built and inspected a debug APK, but the overall run failed. Production signing remains untested.
- The Pillow 13.0.0 audit reports CVE-2026-137940 with no fixed version listed. There is no audit exception. The x264-enabled FFmpeg build requires a GPL, patent and corresponding-source review before distribution.
- Target size is an estimate. MP4 selects one main video and the first available audio track. Strict FFV1 rejects rotation, subtitles and unsupported audio representations, including typical floating-point AAC decoding. MKV may reject incompatible streams. Metadata removal cannot guarantee anonymization.
- Complex VFR, HDR, corruption, sync drift, limits and power loss still need extended testing. HDR conversion requires appropriate filters. VP9 and hardware encoding are not guaranteed.
- Colab tests use a local upload/download adapter. A clean official session remains untested. Batch schema v2 supports adding one selected encoder video through the UI. Standalone encoder jobs still use v1. Reloading a browser page may require source reselection.
