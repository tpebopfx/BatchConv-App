# Как внести изменение

Сначала прочитайте [AGENTS.md](AGENTS.md). Сохраните проверенный commit и результат тестов. Создайте отдельную ветку командой `git switch -c feature/short-description`. Для исправления приложите воспроизведение и номер QA из [матрицы](docs/ACCEPTANCE.md).

## Настройка и проверка на Linux

Рекомендуется Python 3.14. Нужны Git, JDK 17, Node.js, FFmpeg и FFprobe с libx264, AAC, FLAC, FFV1, LAME и Opus. Для Chromium нужны системные библиотеки Playwright.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements-dev.lock
python -m pip check
python scripts/generate.py
ruff check .
node --check ui/app.js
bash scripts/test_transfers.sh
python -m pytest -q
bandit -r batchconv main.py colab -ll
python -m playwright install chromium
python -m scripts.ui_check
python -m scripts.ui_transitions
python -m scripts.ui_addendum
python -m scripts.check_audit --run
```

При наличии Chromium можно задать переменную CHROMIUM с полным путём к бинарнику. Для обновления демонстрационных снимков задайте BATCHCONV_SCREENSHOTS=1. Проверьте полученные изображения. Используйте только синтетические данные. На чистом Ubuntu runner полный сценарий тестов выполняет `bash scripts/quality.sh`. Аудит выполняется отдельно и блокирует релиз при ошибке.

Чтобы обновить изображения README, запустите `BATCHCONV_SCREENSHOTS=1 python -m scripts.ui_check` и `BATCHCONV_ADDENDUM_SHOTS=docs python -m scripts.ui_addendum`. Проверьте выбранные снимки перед коммитом. Окно при запуске должно открыться повторно, а язык после перезагрузки должен сохраниться.

Дополнительный браузерный прогон ui_transitions требует Linux и реального FFmpeg. Для предсказуемой паузы первый проход читает тестовый файл в реальном времени. В отдельном минимальном образе Python с requirements.lock без FFmpeg и FFprobe запустите `python -m scripts.no_media_check`. Сценарий QA-085 с шумом воспроизводится командой `python -m scripts.target_check`. Для роликов с движением см. [протокол](TEST_REPORT.md).

## Что проверить перед слиянием

- Добавьте положительный и отрицательный сценарии. Проверяйте структуру, значения, файлы и отсутствие утечек. Не заменяйте имеющиеся проверки формальными условиями.
- Измените оба языка в ui/messages.json. Проверьте темы и узкий экран. При изменении медиаядра пересоберите notebook, зафиксируйте его в том же commit и после этого убедитесь, что повторная генерация не меняет Git diff.
- Зависимости задаются в requirements*.txt. Обновите соответствующие lock-файлы через pip-compile с --generate-hashes --allow-unsafe, проверьте чистую установку и аудит. Для Android проверьте также рецепты и фактический состав APK.
- Проверьте миграцию существующей истории, остановку процесса, повтор, отмену, свободное место и сохранение результата. Выполните Android-проверки по [инструкции](README_APK.md).
- Опишите в PR риски, команды, результаты и что осталось непроверенным. Удалите из отчётов имена реальных файлов, пути, URI, токены и журналы окружения. Запишите изменение в CHANGELOG.md.

Слияние допускается после успешных обязательных проверок. Подпись и публикация выполняются владельцем отдельно. Правила сохранения предыдущих версий действуют и для исправлений.
