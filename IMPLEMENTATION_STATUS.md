# Состояние реализации ТЗ 3.0

Рабочая ветка разработки — feature/tz3. Базовый снимок архива — ba2cd03. Реализация проверяется по сценариям, статус уточняется в [журнале](docs/QA.md). Открытые испытания не засчитываются как пройденные.

| Задачи | Реализация | Проверка и оставшаяся граница |
| --- | --- | --- |
| CI-01…03 | requirements*.lock, статический SQL, генератор, проверки CI | Ruff, Bandit, test_sql_paging_and_unicode и исходные тесты. Запуск GitHub требует переноса проекта |
| SEC-01…02 | Разрешённые форматы, квоты, рецепты Pillow и Flask | test_upload_mismatch_animated_and_unicode. Аудит блокирует выпуск |
| AND-01…03, SAF-01 | main.py, android_src, android_res | test_android_boundaries, компиляция Java и проверка APK. Требуется реальная Activity |
| MED-01…02, CODEC-01…02 | recipes, formats, проверка APK | test_optional_ffmpeg_audio_profiles_roundtrip, test_real_silent_hd. Android-декодирование и лицензии требуют проверки |
| ENC-01…06 | Отдельное владение исходниками, параметры попыток, геометрия и проверка результата | test_retry_identity_retention_archive, test_real_rotation, test_ffv1_integer_audio_and_float_guard, test_remux_multiple_tracks, test_size_directions. Открыты сложные медиа и производительность |
| UI-01…03, LANG-01 | JS, локальный каталог, независимые профили и статусы | scripts/ui_check.py. WebView, системные диалоги и поведение на телефоне проверяются отдельно |
| DATA-01…02 | Импорты, блокировки публикации, ZIP и очистки | test_cancel_boundary, test_control_first_pass, test_retry_identity_retention_archive. Требуется проверка при завершении процесса Android |
| CLOUD-01…02 | Блокнот, v1/v2 и пакетный worker | test_notebook_replay, test_schema_v2_partial_and_duplicates, test_colab_mixed_batch_and_no_local_engine. Официальная сессия открыта для испытаний |
| REL-01, QA-01 | Контроль подписи, разрешений, ABI, ELF, workflow и матрица | test_reject_invalid_apk_report, test_apk_guard_multiple_and_stale. Проверку подписанного выпуска выполняет владелец с доступом к ключу |

Ответственный за воспроизводимые исправления и автотесты — разработчик рабочей ветки. За проверку устройств — тестировщик Android. За ключ, разрешение распространения, тег и публикацию — владелец. Обязанности описывают роли для следующего этапа.
