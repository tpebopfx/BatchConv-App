# S2.1.6 · повторная проверка на Linux

Проверка охватывает совместимость S2 и S2.1, изоляцию инструментов, задания в очереди и исполнение ячеек из поставляемого блокнота. Исходники ветки уведомлений и экспериментального сервера не подмешиваются. Используйте тестовые данные. Скрипты, импортирующие старый снимок, запускайте только с проверенным кодом BatchConv.

## Подготовка

Используйте [окружение проекта](../../../CONTRIBUTING.md). Нужны Python 3.14 с включёнными assert, FFmpeg и FFprobe, libseccomp2, Node.js, JDK и Chromium. Все команды ниже запускаются в Bash из корня проекта с отчётом. Для сравнения нужны оба коммита в локальной истории. Укажите путь до Chromium своей системы. Каталог опыта должен быть новым.

```bash
set -euo pipefail
export CHROMIUM=/usr/bin/chromium
OUT=$(mktemp -d)
ROOT=$PWD
for revision in 1d510156d51b25a0ffcda8b02de8f8cd7a66f201 36e9de8d0bad7ad24b5b174a204e57bf8795266b; do
    short=${revision:0:7}
    git archive --format=zip --prefix=BatchConv-App/ "$revision" -o "$OUT/$short.zip"
    unzip -q "$OUT/$short.zip" -d "$OUT/$short"
done
BASE=$OUT/1d51015/BatchConv-App
CHECK=$OUT/36e9de8/BatchConv-App
```

Для сравнения используйте те же версии Python, FFmpeg, библиотек и шрифтов. При различиях Git или алгоритма сжатия сверяйте байты каждого файла после распаковки. Не храните результаты испытаний в дереве исходников.

## Совместимость

```bash
cd "$CHECK"
python "$ROOT/docs/evidence/s216/public_calls.py" "$BASE"
python "$ROOT/docs/evidence/s216/cross_notebook.py" "$BASE"
python docs/evidence/s214/history_compat.py "$BASE"
for tree in "$BASE" "$CHECK"; do
    name=$(basename "$(dirname "$tree")")
    (
        cd "$tree"
        export PYTHONPATH=$PWD
        python "$CHECK/scripts/check_media_plans.py" > "$OUT/$name-plans.json"
        python "$CHECK/docs/evidence/s21/compare_media.py" > "$OUT/$name-inventory.json"
        python "$CHECK/docs/evidence/providers_s0/measure.py" > "$OUT/$name-api.json"
        python "$CHECK/docs/evidence/s215/compare_views.py" > "$OUT/$name-views.json"
    )
done
for group in plans inventory views; do
    cmp "$OUT/1d51015-$group.json" "$OUT/36e9de8-$group.json"
done
python - "$OUT" <<'PY'
import json, sys
from pathlib import Path
def comparison(name):
    data = json.loads((Path(sys.argv[1])/f"{name}-api.json").read_text())
    data.pop("median")
    samples = data.pop("samples")
    assert len(samples) == 5
    return data, [sample["output_sha256"] for sample in samples]
assert comparison("1d51015") == comparison("36e9de8")
PY
```

- [public_calls.py](public_calls.py) сравнивает сигнатуры согласованных функций, конструкторов и методов, а для исключений проверяет их тип. Учитываются точки входа из [плана](../../S2_1.md) и используемые совместимые экспорты. Внутренние зависимости старых монолитных файлов не являются гарантированным интерфейсом. Например, в S2 класс FormatRegistry был доступен также через jobs, а read_object через api и requests. Устойчивые пути для них — batchconv.formats и batchconv.json_input.
- [cross_notebook.py](cross_notebook.py) получает манифесты в одном интерпретаторе, запускает ячейки другого снимка через Python с флагом -I, затем меняет роли. Проверяются отказы и успешные результаты. При неподходящей схеме выбор файлов должен остановиться до запроса исходников. При полном отказе пакета скачивание не начинается. Содержимое ZIP при частичном успехе проверяется побайтно. После смены задания в той же сессии старый результат не передаётся повторно. Интеграция с настоящим Google Colab остаётся отдельной проверкой.
- В сравнении API исключены время и потребление памяти. Условия нагрузки различались. Для пяти повторов сравниваются SHA-256 готового видео. В отдельной матрице снимков проверяются 5 экранов в 8 сочетаниях языка, темы и ширины.

## Очередь, история и мультимедиа

```bash
cd "$CHECK"
for pass in 1 2 3; do
    PYTHONPATH=. python "$ROOT/docs/evidence/s216/queue_stress.py"
done
PYTHONPATH=. python docs/evidence/s214/open_histories.py
PYTHONPATH=. python docs/evidence/s214/open_processes.py
python -I docs/evidence/s214/bytecode.py
python -m scripts.pressure_check
python -m scripts.check_geometry
python -m scripts.check_fps
python -m scripts.stress_encoder
python -m scripts.target_check
```

[queue_stress.py](queue_stress.py) запускает по четыре серии из 20 изображений. Для каждого импорта восемь клиентов в сумме выполняют четыре отправки с одним ключом. Каждому импорту должен соответствовать ровно один результат. Архив проверяется по CRC, размерам и пикселям. На этапе очистки семь запросов читают результаты одновременно с удалением. Допустимы целый файл и HTTP 404 после удаления. Распределение между этими ответами зависит от порядка захвата блокировки. Повторное использование ключа после очистки должно вернуть 410. В конце каждой серии проверяются SQLite, рабочие каталоги, результаты и временные импорты.

Для отдельного двухминутного образца с движением и звуком используются два прохода и цель 25 000 000 байт. Запускайте в свежем временном каталоге.

```bash
cd "$CHECK"
python - <<'PY'
import hashlib, json, subprocess, tempfile
from pathlib import Path
from scripts.target_check import measure
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "motion.mkv"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
        "testsrc2=size=1280x720:rate=25:duration=120", "-f", "lavfi", "-i",
        "sine=frequency=440:sample_rate=48000:duration=120",
        "-c:v", "mpeg2video", "-b:v", "7850k", "-c:a", "aac", "-b:a", "128k", "-ac", "2", str(path)
    ], check=True)
    with path.open("rb") as src:
        digest = hashlib.file_digest(src, "sha256").hexdigest()
    for preset in ("fastest", "balanced"):
        row = measure(path, Path(folder), path.stat().st_size, digest, preset)
        row.update(resolution="1280x720", duration_s=120, audio=True)
        print(json.dumps(row))
PY
```

## Регрессия

```bash
cd "$CHECK"
python -m pip check
ruff check .
python -m compileall -q batchconv main.py colab scripts recipes
python scripts/check_progress.py
bash scripts/test_transfers.sh
sha256sum ui/*.{js,json} colab/*.{ipynb,json} > "$OUT/generated.sha256"
python scripts/generate.py
sha256sum -c "$OUT/generated.sha256"
python -m pytest -q --junitxml="$OUT/tests.xml" --tb=short
bandit -r batchconv main.py colab -ll
for script in ui_check ui_transitions ui_addendum ui_fps; do
    python -m "scripts.$script"
done
python -m scripts.check_audit --run
```

Для проверки режима без FFmpeg используйте минимальное окружение из [workflow качества](../../../.github/workflows/quality.yml). Аудит запускайте отдельно с сетью. Успех функциональных тестов не отменяет ошибку аудита. Контроль физического Android, автономного развёртывания из GitHub и сессии Google фиксируется отдельно.
