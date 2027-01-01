# S2.1.7 · проверка перед объединением

Проверяемый снимок приложения [4636cc1](https://github.com/tpebopfx/BatchConv-App/tree/4636cc138d6d0e33315d3c71b1790cc6f8917981). [Android CI №23](https://github.com/tpebopfx/BatchConv-App/actions/runs/53174763944) запущен вручную на feature/s2-1-structure. Отчётный коммит имеет собственный SHA. Состояние запуска относится только к указанному снимку.

## Совместимость с S3

Из [снимка S3](https://github.com/tpebopfx/BatchConv-App/tree/d437540a662790300e9d067877f7b54fce33ec64) взят исключительно каталог batchconv_server. Его содержимое совпадает с проверенным серверным кодом 25cf267. Модуль обработки изображений взят из S2.1.6. Проверяются две конкретные версии. Результат не распространяется на произвольное сочетание веток.

[Результаты трёх прогонов](s3.json) · [ограничения стенда](https://github.com/tpebopfx/BatchConv-App/blob/d437540a662790300e9d067877f7b54fce33ec64/docs/S3.md)

Воспроизводить от обычного пользователя Linux с Python 3.14, OpenSSL и доступом к обоим объектам Git. Использовать только встроенный образец. Скрипты слушают адрес 127.0.0.1 на случайном порту, сами генерируют временные удостоверения, отключают слушатель и завершают дочерние процессы. Не сохранять ключи или необработанные журналы в Git.

```bash
set -euo pipefail
umask 077
APP=4636cc138d6d0e33315d3c71b1790cc6f8917981
SERVER=d437540a662790300e9d067877f7b54fce33ec64
LAB=$(mktemp -d)
git archive "$APP" batchconv requirements.lock pyproject.toml scripts/check_audit.py | tar -x -C "$LAB"
git archive "$SERVER" batchconv_server | tar -x -C "$LAB"
git show "$SERVER:requirements.lock" | cmp - "$LAB/requirements.lock"
git diff --exit-code 25cf267 "$SERVER" -- batchconv_server
cd "$LAB"
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1
python -m venv lab-env
lab-env/bin/python -m pip install --only-binary=:all: --require-hashes -r batchconv_server/requirements.lock
lab-env/bin/python -m pip check
for pass in 1 2 3; do
    lab-env/bin/python -m batchconv_server
    lab-env/bin/python -m batchconv_server.lost_response
    lab-env/bin/python -m unittest -v batchconv_server.checks
done
```

Проверить завершение каждого процесса и все шесть случаев в каждом прогоне. В двух отрицательных опытах ожидается отклонение TLS при недоверенном центре сертификации и несовпадении адреса. При потере подтверждения три повтора должны находить одно задание и одну квитанцию. После сбоя незавершённый результат не должен выдаваться как готовый. Штатный образец BMP 12×8 должен давать проверенный PNG.

Статические проверки и аудит запускаются из того же каталога инструментами основного окружения из requirements-dev.lock. Для аудита используется объединённый список с точными версиями всех 11 пакетов. Самостоятельное чтение одного вложенного файла сканером может пропустить общие зависимости.

```bash
ruff check batchconv_server
bandit -r batchconv_server -ll
python -m batchconv_server.audit
```

## Проверки Android CI

1. Сверить head_sha, head_branch, событие workflow_dispatch, попытку запуска и сведения о заданиях. Проверить каждый обязательный шаг, в том числе шаги сборки и инспекции внутри задания ARM64.
2. Скачать доступные отчёты через GitHub Actions. До разбора сверить идентификатор запуска, размер ZIP, SHA-256 из метаданных GitHub и CRC каждой записи. Данные временных удостоверений, логи с путями и параметры окружения не публиковать.
3. Сравнить состав JUnit по парам имени класса и теста с полной регрессией S2.1.6. При сравнении учитывать замену синтетического пути в опубликованном XML. Любая ошибка или пропуск проверки требует разбора.
4. Сопоставить отчёты pip-audit с requirements.lock и фактическим списком Python-дистрибутивов из CycloneDX. Встроенный модуль android 1.0 поставляется самим python-for-android и не соответствует пакету с таким именем на PyPI.
5. Сверить архитектуру, выравнивание, разрешения, версию, подпись, наличие модулей, лицензий, блокнота и отсутствие пакета сервера. Отдельно сравнить инвентаризацию с [№22](../foundation/actions-22.json). При отсутствии APK для загрузки явно различать проверки на runner и проверки локальной сборки.

Проверка кода на Linux и создание APK не подтверждают поведение на физическом устройстве. Критерии стабильности описаны в [AGENTS.md](../../../AGENTS.md).
