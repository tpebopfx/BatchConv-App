# Протокол испытаний BatchConv 1.4.0

## 30.12.2026 · [GitHub Actions №15](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713)

[GitHub Actions №15](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713) проверил `5bda275c816df79f99e138f8ed3b86c484836700` из feature/tz3. **Итог — failure.** Пройдены 224 теста, сборка ARM64 и инспекция APK. Аудиты ПК и APK остановлены из-за Pillow 13.0.0, CVE-2026-137940. Выдача APK пропущена. После этого SHA изменены только документы, снимки и результаты. Стабильной версии и релизного APK нет.

| Проверка | Фактический результат |
| --- | --- |
| [Установка и регрессия](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713/job/163311478514) | Минимальная установка и полный набор прошли. [JUnit](docs/evidence/actions-15.xml) — 224 из 224 за 79,22 с. Нет пропусков, ошибок и падений. Bandit не нашёл проблем уровня -ll. Включены JVM, проверки недостатка ресурсов и все четыре набора Chromium. |
| [Сборка ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713/job/163313300835) | Диагностическая сборка, minSdk 24, targetSdk 36, versionCode 102410400. Проверены подпись, манифест, разрешения, ZIP, 135 ELF с выравниванием сегментов, 57 текстов лицензий и индекс. По [SBOM](docs/evidence/actions-15/components.cdx.json) SHA-256 APK — `f0528f01366b9c46451e43874c1eb45fd5c079aa1b19527bc8c4220ebe01877f`. Доступа к самому APK нет. |
| [Аудит ПК](docs/evidence/actions-15/desktop-audit.json) и [аудит APK](docs/evidence/actions-15/android-audit.json) | Проверены 8 и 17 пакетов соответственно. Единственное обнаружение в каждом — CVE-2026-137940, список исправленных версий пуст. Данные совпадают с №14. Оба шага завершились ошибкой. |

Через `gh api` сверены head_sha, шаги и журналы. Три ZIP отчётов checks, audit и android-dependencies совпали с SHA-256 из API. В JUnit исключено имя машины. В [описи](docs/LICENSE_REVIEW.md) по сравнению с №14 изменены хеши libcrypto.so и libpython3.14.so. Сравнение разных SHA не устанавливает побайтовую воспроизводимость одного коммита. [Предупреждения сборки](docs/BUILD_WARNINGS.md) проверены повторно.

## ADD-05 · испытания частоты кадров · 30.12.2026

`feature/tz3`, код `5bda275c816df79f99e138f8ed3b86c484836700`. Новые тесты FPS локально — 34 из 34. В [Actions №15](https://github.com/tpebopfx/BatchConv-App/actions/runs/52763948713) прошли 224 из 224 тестов и Chromium. Аудит ПК заблокирован KI-01. В [протоколе](docs/FRAME_RATE.md) и [данных](docs/evidence/frame-rates.json) сохранены по 59 сценариев FFmpeg 6.1.1 и 7.1.5, по 45 MP4 без сдвига PTS, девять MKV/WebM со сдвигом до 0,5 мс, пять явных преобразований частоты. В обоих финальных прогонах stderr пуст. В комплекте для телефона 12 роликов, на ПК проверено 24 результата. Локально блокнот v1/v2 сохранил все временные метки трёх видео. Реальный Android и сеанс Colab остаются открытыми.

Локально прошла полная регрессия, 224 из 224. Обновлены docs/FRAME_RATE.md, docs/evidence/frame-rates.json и fps-local.xml. В [проверке на 10 мин](docs/FRAME_RATE.md) оба профиля сохранили 17 262 кадра при 2877/100 FPS. Сдвиг PTS нулевой, все десять отметок звука совпали при измерении с шагом 0,125 мс. Первое ожидание в тесте коротких роликов истекло через 120 с. Дополнительная проверка длинного образца выполнена отдельно с пределом ожидания 900 с и теми же критериями. Тайм-аут приложения и тесты коротких роликов не изменялись. Сверены отчёты №15, обновлены TEST_REPORT, DELIVERY_REPORT, трекер, реестр проблем, docs/QA, BUILD_WARNINGS, LICENSE_REVIEW и опись APK. См. [протокол](TEST_REPORT.md) и [реестр](KNOWN_ISSUES.md).

`python -m pytest -q --junitxml=pytest.xml` — [224 из 224 локально](docs/evidence/fps-local.xml) за 532,80 с во время параллельных испытаний. В [JUnit GitHub Actions](docs/evidence/actions-15.xml) те же 224 теста, тот же порядок, 0 пропусков. Запуски `python -m scripts.ui_check`, `scripts.ui_transitions`, `scripts.ui_addendum`, `scripts.ui_fps` прошли в Chromium. Проверены также JVM (`bash scripts/test_transfers.sh`), `python -m scripts.pressure_check` с ограничением памяти и ENOSPC, `python -m pip check`, Ruff, Node, actionlint, генерация блокнота, Bandit на уровне -ll и согласованность трекера. Все проверки пройдены. Аудит зависимостей учитывается отдельно.

Команды `python -m pytest -q tests/test_fps.py`, `python -m scripts.check_fps` в Debian и из контейнера Ubuntu 24.04. Отдельно через Chromium воспроизведён вызов импорта оболочки для 5 локальных копий, 4 задания без повторной загрузки, очистка, ширина 320/390/768. `python -I` выполнил ячейки с заменой только файлового обмена Google. Для BatchConv-FPS-QA-5bda275.zip проверены CRC и 24 записи SHA256SUMS. SHA-256 ZIP — `a370246a103a051e15ade72b4e5b1e023050d83f1740bbc98174acd48ee302ab`. Журнал устройства оставлен незаполненным.

## ADD-05 · промежуточное сохранение · 30.12.2026

База e0794eb в feature/tz3, снимок перед изменениями SHA-256 `b0ab9dd30d0223c482bde4d6c89eacabaf8b8c50a8a3fdce9cf39c551895927d`. Код предыдущего прогона CI — d1aafc1. После перерыва восстановлены незакоммиченные изменения. В batchconv/encoder.py, converters.py, verification.py, formats.py и блокноте сохранены точные частоты и исправлена передача меток. В ui/app.js, index.html и messages.json добавлены FPS очереди, анализа, результата и истории. Обновлены ТЗ, трекер, DECISIONS, README, CHANGELOG и CONTRIBUTING. Добавлены tests/test_fps.py, scripts/check_fps.py, scripts/ui_fps.py, проверки в quality.sh и check_progress.py.

До правок тесты source_timestamps прошли 2/2. Для неоднородных меток проба FFmpeg показала сдвиг до 3269 мкс. Первый расширенный прогон остановился на несовместимом с FFV1/FLAC звуке AAC, для строгих режимов подготовлен ALAC. Генератор округлял образец 28,77123 до 397417/13813. Зафиксирована шкала исходного тестового MP4 и сохранена проверка фактической дроби. После коррекции пройдены scripts.ui_check и scripts.ui_fps в Chromium. В 49 сценариях на FFmpeg 6.1.1 и 7.1.5 нашлись два сообщения FFmpeg 7 о совпадении DTS при дополнительном декодировании MKV в null. На том же файле при 60 различных PTS и шаге проверки 1 мкс совпадения исчезли. Добавлена проверка stderr. В полном наборе теперь 59 сценариев, включая MPEG-4 Part 2 и WebM.

## 30.12.2026 · [GitHub Actions №14](https://github.com/tpebopfx/BatchConv-App/actions/runs/52708115655)

Ветка `feature/tz3`, проверенный head_sha `d1aafc1bfc7c1f133d6089a1d35a11036ef88573`. Итог **failure**. Отдельный запуск для сборки диагностического APK выполнен по запросу владельца. Код приложения, тесты и workflow после этого SHA не менялись.

| Проверка | Результат |
| --- | --- |
| [Набор проверок](https://github.com/tpebopfx/BatchConv-App/actions/runs/52708115655/job/163123408292) | [JUnit](docs/evidence/actions-14.xml) — 190 из 190 за 63,695 с, из них 27 новых. Ошибок, пропусков и падений нет. Bandit — 0 ошибок и 0 находок на настроенном уровне. Пройдены JVM, ENOSPC, Chromium, в том числе смена размеров. Прошла отдельная минимальная установка. |
| [Диагностическая сборка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52708115655/job/163124851879) | ARM64 debug, minSdk 24, targetSdk 36, versionCode 102410400. Выполнены сборка, проверка подписи, разрешений, выравнивания ZIP, сегментов 135 ELF, 57 текстов лицензий и индекса. SHA-256 APK по [SBOM](docs/evidence/actions-14/components.cdx.json) — `3a6ec65258e9d3a35e20c0e03d1ebe10fa923c45e705f20555ab5af4fb420404`. Шаг выдачи APK пропущен. |
| [Аудит ПК](docs/evidence/actions-14/desktop-audit.json) и [аудит APK](docs/evidence/actions-14/android-audit.json) | В каждом найдена одна уязвимость Pillow 13.0.0, CVE-2026-137940. Аудиты 8 и 17 пакетов совпали с №13, fix_versions пуст. Оба шага завершились ошибкой. |

Команды `gh api` для runs/52708115655, jobs, logs и artifacts. Сверены SHA-256 всех трёх ZIP по digest в API, проверены содержимое JUnit и результаты обоих аудитов. Из JUnit перед сохранением удалено имя машины. В [журнале предупреждений](docs/BUILD_WARNINGS.md) разобраны повторные сообщения. У четырёх ELF в [описи](docs/LICENSE_REVIEW.md) хеши отличаются от №13. Код проверялся на разных SHA, побайтовая воспроизводимость одного SHA пока не установлена. Запуск на Android и официальная сессия Colab не выполнены.

## Нестандартные размеры · испытания на ПК · 30.12.2026

Код `d1aafc1` в `feature/tz3`. В [протоколе геометрии](docs/ENCODER_GEOMETRY.md) и [измерениях](docs/evidence/geometry.json) зафиксированы результаты для ENC-02 и ADD-01. Обновлены README, CHANGELOG, RELEASE_NOTES, инструкция Galaxy A05s и трекер. 190 из 190 тестов прошли локально и в CI. На FFmpeg 6.1.1 и 7.1.5 совпали результаты 67 сценариев, на 7.1.5 пройдены ещё 18, включая входы около 8K. В комплекте для телефона 16 входов, проверенных пока только на ПК.

- `python -m pytest -q --junitxml=tests.xml` — 190 пройдено за 179,45 с, 0 пропусков. Среди них 27 в tests/test_unusual_dimensions.py. Команда `python -m scripts.check_geometry` запущена дважды на одном SHA в разных окружениях. Сверено содержимое JSONL. 236 775 комбинаций на каждом, 61 кодирование, два строгих режима, четыре ожидаемых отказа. Для дополнительных 18 сценариев использован inspect_clip из того же модуля. Результаты в geometry.json.
- Отдельный прогон через Flask и FFmpeg 7.1.5 на комплекте для телефона дал 15 полностью прочитанных результатов с теми же PTS и один ожидаемый отказ. Для 12 повторных обработок сопоставлено 36 кадров, включая полосы у границ. `python -I` с имитацией обмена файлами Google исполнил ячейки блокнота, v1 и v2 успешно. Загрузок в Google не было.
- В архиве BatchConv-Geometry-QA-d1aafc1.zip проверены CRC и 30 контрольных сумм. SHA-256 архива `ba8837bd2707201fc88281f2785102b0ceaee64053974d0b15db194c0616e512`. В Galaxy-A05s.csv все 16 проверок устройства остаются NOT_RUN. Текущая матрица приёмки — 81 из 112.

## Нестандартные разрешения · первый этап · 30.12.2026

База cf2720f, сохранён снимок Git перед правкой. В batchconv/encoder.py исправлены округление за границы нечётного входа, двойное округление SAR и геометрия тонких кадров. Обновлён colab/BatchConv_Encoder.ipynb. Добавлены scripts/check_geometry.py, tests/test_unusual_dimensions.py, расширены scripts/ui_addendum.py и scripts/quality.sh. Изменение касается ТЗ §20.3 и ADD-01. Строгие режимы не получают фильтр масштабирования.

До исправления 1279×719, 1367×767, 735×1299, 853×479 и 3×3 отклонялись при выборе рамки больше входа, 1920×3 превращалось в 1920×2 с ошибкой 50%. После правки первые пять перекодированы, для 1920×3 получено 1280×2. python -m pytest -q tests/test_unusual_dimensions.py — 27/27 на FFmpeg 7.1.5 и 6.1.1. python -m scripts.ui_addendum — успешно в Chromium. Математическая проверка 236 775 сочетаний выявила четыре нарушения порядка на тонких кадрах в первой версии исправления. После корректировки повтор успешен. В первом расширенном прогоне ошибочно сравнивались скрытый дубликат 720p и исходный размер. Уточнена проверка эквивалентных размеров для 5×3196. Статус устройства, Colab и Pillow не изменён.

## 30.12.2026 · возобновление после [GitHub Actions №13](https://github.com/tpebopfx/BatchConv-App/actions/runs/52585012646)

Проверено исполнение от 29.12.2026 на `feature/tz3`, head_sha `13c08e31932a2241fd325e935e9a1eed0294ae29`. Начиная с 9a86cc6 менялись документы и доказательства. **Итог CI — failure**, сборка и инспекция прошли, два аудита остановили выдачу. Временный APK недоступен для скачивания. По SBOM его SHA-256 `249a8c634e1802caf3250b7339a770be9c16dbf002e80842dba96ab827a1a599`. Независимой проверки хеша бинарного файла GitHub не проводилось.

| Проверка | Фактический результат |
| --- | --- |
| [Установка и тесты](https://github.com/tpebopfx/BatchConv-App/actions/runs/52585012646/job/162711688611) | Отдельная минимальная установка успешна. [JUnit](docs/evidence/actions-13.xml) — 163 из 163 за 45,840 с, 0 пропусков, ошибок и падений. Bandit — 0 ошибок и 0 находок в отчёте с порогом -ll. Пройдены Ruff, проверка JS, две JVM-проверки, pressure_check и три сценария Chromium |
| [Сборка и статическая проверка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52585012646/job/162713112617) | ARM64 debug, minSdk 24, targetSdk 36, versionCode 102410400, проверены подпись, ZIP, сегменты 135 ELF, 57 текстов лицензий и каталог. В [SBOM](docs/evidence/actions-13/components.cdx.json) 34 нативных файла, 50 модулей Python, 51 расширение и 18 Python-дистрибутивов |
| [Аудит ПК](docs/evidence/actions-13/desktop-audit.json) и [аудит APK](docs/evidence/actions-13/android-audit.json) | Проверены 8 и 17 пакетов соответственно. В каждом отчёте только Pillow 13.0.0 с CVE-2026-137940, fix_versions пуст. Мост android 1.0 из p4a не является пакетом PyPI. 30.12 проверен [PyPI](https://pypi.org/project/pillow/) — 13.0.0 остаётся последней версией |
| [Сравнение с №11](docs/evidence/actions-11/components.cdx.json) | Наборы имён и версии одинаковы. Совпадают 133 из 135 хешей ELF. Отличаются libcrypto.so и libpython3.14.so. Между запусками менялся код. Побайтовая воспроизводимость не подтверждена |
| Верификация доказательств | Через GitHub API проверены head_sha, job и статусы этапов. Хеши трёх ZIP совпали с digest GitHub, CRC верны. В JUnit из копии для Git удалено имя машины. Для 17 пакетов из APK имена и версии совпали с [инвентарём исходников](docs/evidence/source-inventory.json). [Разбор предупреждений](docs/BUILD_WARNINGS.md) |

### Репетиция release с временным ключом

Перед остановкой 29.12 завершился повторный `buildozer -v android release` с файлами проекта из 13c08e3, в локальной среде с уже собранными нативными библиотеками до исправления LAME и настроенным хранилищем доверенных CA. Получен неподписанный ARM64 APK с обновлённым индексом. Команды `bash scripts/verify_android.sh unsigned-release`, `bash scripts/sign_release.sh`, `bash scripts/verify_android.sh release`, `sha256sum -c SHA256SUMS` прошли. Схема повторно отклонила отсутствие ключа, неверные пароль и сертификат, недопустимое значение previous-code, попытку отката и повторную запись. Временный ключ удалён.

30.12 повторены `apksigner verify --verbose --print-certs`, `scripts/check_android_apk.py --release` с тестовым сертификатом, сравнение двух SBOM через cmp и проверка SHA-256 локального образца. Подписи v2/v3, 57 текстов и весь набор проверок прошли. Добавление одного файла в отдельную копию после подписи привело к ожидаемому DOES NOT VERIFY. Поиск временных каталогов ключа подтвердил очистку. Локальный опыт проверяет механизм с одноразовым сертификатом. Нативную сборку после исправления LAME проверяет №13. Ключа владельца, его допуска на распространение и успешного release workflow нет.

### Что остаётся проверить

В исходной матрице подтверждены **81 из 112** на ПК. Открыты 30 Android-сценариев и QA-112. 30.12 `adb devices` не обнаружил устройств, KVM отсутствует. Повторная попытка открыть Colab после восстановления Cloud остановилась при запуске управляемого браузера. Передача в Google не выполнялась. [Четыре локальные проверки](docs/evidence/handoff-desktop.json) не закрывают QA-112. Для исходников, приложенного испытательного набора и обновлённого ТЗ выдаются отдельные SHA-256.

## Локальные этапы 29.12.2026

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

## 29.12.2026 · [GitHub Actions №11](https://github.com/tpebopfx/BatchConv-App/actions/runs/52531251567)

Проверена ветка `feature/tz3`, head_sha `ea6fcef287ed86f56da234df277964c68c3b7f06`. **Итог процесса — failure.** Успешны минимальная установка, тесты, сборка и статическая проверка APK. Оба обязательных аудита заблокированы KI-01. Шаг передачи APK пропущен. Стабильность версии не подтверждена.

| Проверка | Результат |
| --- | --- |
| [Тесты](https://github.com/tpebopfx/BatchConv-App/actions/runs/52531251567/job/162525020777) | [JUnit](docs/evidence/actions-11.xml) — 143 из 143 за 40,162 с, 0 пропусков и ошибок. Пройдены Ruff, две проверки JVM, три сценария Chromium. В отчёте Bandit 0 находок уровня medium и выше |
| [Подготовка Android и сборка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52531251567/job/162526487407) | В журнале Ant 1.10.14, Buildozer нашёл /usr/share/ant. Нет обращения к старому архиву. Сбой №10 устранён. buildozer и verify_android.sh завершились с успехом |
| [Опись APK](docs/evidence/actions-11/components.cdx.json) | ARM64, minSdk 24, targetSdk 36, versionCode 102410400, подпись v2, разрешение INTERNET, резервное копирование отключено. Проверены 135 ELF, 18 библиотек Python, каталог и 56 файлов лицензий |
| [ПК](docs/evidence/actions-11/desktop-audit.json) и [APK](docs/evidence/actions-11/android-audit.json) | 8 пакетов ПК и 17 поставляемых дистрибутивов PyPI в APK. Модуль android 1.0 принадлежит p4a. Единственная находка в обоих аудитах — Pillow 13.0.0, CVE-2026-137940. fix_versions пуст. Повторная проверка `python -m pip --no-cache-dir index versions pillow` после возобновления показала 13.0.0 |

В отчёте GitHub для APK указан SHA-256 `53942e435ab5676b09d7cfd963ee1f3d6cb463acd72753b57a35bf43a7204dc1`. Бинарный файл GitHub недоступен для независимой проверки. Три доступных архива отчётов получены через gh api. Сверены CRC, размер и SHA-256 с digest GitHub. Из JUnit удалено имя узла.

```text
245fd0e4f9b79f22845e55fffafba8fd270b7d2ee7b51f231731fc6f291aad32  checks.zip
373d4a26eedff69e945cc93edd2a0b7235492ce8918012fc496314686cc60d70  audit.zip
b5eadeb1f59d92c07ffa902edf2e39f4902ee74f7431bc5f609ba45c225c54b7  android-dependencies.zip
```

В №9 и №11 совпали версии всех 18 библиотек, состав 135 ELF и хеши 133 из них. Различаются libcrypto.so и libpython3.14.so. Это разные коммиты. У локальной упаковки 9c316a0 совпали 55 хешей с №11. Побайтовая воспроизводимость остаётся открытой. Предупреждения Cython, Gradle и LAME учтены в KI-12. Реальные Android-диалоги, запуск кодеков и официальная сессия Colab остаются в плане приёмки. Отчётный коммит после ea6fcef изменяет только документацию и её доказательства.

После восстановления среды проверены ветки и head_sha. Проверка `python scripts/check_progress.py` подтвердила 33 задачи, 112 сценариев и 5 пунктов P2. Пройдены 26 тестов командой `python -m pytest -q -k 'progress or catalog or frontend_security or audit or android_apk'`. Отчёты и снимки сверены с исходными файлами.

## 29.12.2026 · [GitHub Actions №10](https://github.com/tpebopfx/BatchConv-App/actions/runs/52529773363)

Ветка feature/tz3, head_sha `65c9faec2bc294ba84b48bbd25adb8114707643d`. Успешны минимальная установка, [Quality / tests](https://github.com/tpebopfx/BatchConv-App/actions/runs/52529773363/job/162519941481), обе проверки JVM и три сценария Chromium. [JUnit](docs/evidence/actions-10.xml) содержит 143 из 143 за 54,216 с без ошибок и пропусков. Bandit не нашёл замечаний уровня medium и выше. [Аудит ПК](docs/evidence/actions-10/desktop-audit.json) проверил 8 зависимостей, обнаружил CVE-2026-137940 в Pillow 13.0.0 без указания исправленной версии. [Сборка ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52529773363/job/162521555194) завершилась с ошибкой сети при обращении к archive.apache.org за Apache Ant 1.9.4. Возник URLError с errno 101. В этом запуске не было проверки APK и аудита Android. Итог **failure**.

Сценарий scripts/prepare_android.sh теперь устанавливает apt-пакет ant и проверяет его запуск и выбор через SpecParser. В buildozer.spec объявлен android.ant_path для переопределения APP_ANDROID_ANT_PATH. Для проверки взят ant 1.10.14-1 из индекса Ubuntu 24.04, сверена SHA-256 `1172d6e9f5bebb5a7d2a79cbef18342ee9085beafb4749de46882e9b93f028cb`. Пройдены ant -version с JDK 17 и проверка Buildozer с запретом buildops.download. Для локальной пробы TargetAndroid нужно указать targetname android, первый вызов без него завершился ошибкой инициализации пробы. Без APP_ANDROID_ANT_PATH по-прежнему применяется локальное значение по умолчанию. Пройдены bash -n, actionlint и 9 тестов по фильтру android or apk or build.

Из ZIP 65c9fae сверены 188 файлов побайтно, CRC и контрольная сумма. Пройдены check_progress, Ruff, node --check, actionlint, JVM, повторная генерация Colab. В служебной команде после успешной генерации неверно завершился блок Python. Исправленная команда прошла. Из распакованного ZIP выполнены `python -m pytest -q` (143 из 143 за 133,18 с), Bandit, `python -m scripts.ui_check`, `python -m scripts.ui_transitions` и `python -m scripts.ui_addendum`. Все три сценария прошли с включённой CSP. Файлы приложения совпадают с локально собранным 9c316a0.

## 29.12.2026 · [Дополнение №1](docs/TECHNICAL_SPEC.md)

Исходный снимок перед изменениями — 50136a0. Хеш повторного вложения ТЗ совпал с указанным в дополнении. 29 задач основного ТЗ и 4 дополнения проверяет `python scripts/check_progress.py`. Сохранена матрица 112 сценариев.

| Область | Что проверено и с каким результатом |
| --- | --- |
| ADD-01 | Для 6a0f684 прошёл 21 тест геометрии, профилей и Colab. Через реальный FFmpeg из видео 720 × 1280 получены 480 × 854 и 360 × 640. Схемы v1, v2 и локальный worker проверены. В Chromium проверены выбор 720p, 480p, запрет смены размера при копировании потоков, возврат из строгого режима, замена и очистка исходника |
| ADD-02 | В 9c316a0 пройдены `javac --release 8` с API 36 и `bash scripts/test_transfers.sh`. Проверены точные адреса, запрет перенаправлений, отсутствие жеста и прямой переход в Colab. Временная модель JVM проверила три запуска внешних ссылок, шесть отказов при отсутствии обработчика и запрете системы, RU/EN, две темы, копирование только по нажатию и закрытую Activity. Модель не входит в сборку |
| ADD-03 | `tests/test_license_catalog.py`, `scripts.ui_addendum`, сверка индекса и 56 файлов с содержимым APK. 46 блоков открыты на ширине 320 px, поиск и повтор после HTTP 503 проверены для индекса и текста. Внешних запросов за содержимым не было |
| ADD-04 | `scripts.ui_addendum` и `scripts.ui_check`. Приветствие, Escape и возврат фокуса в меню, закрытие по фону, повторное открытие, отказ от показа, восстановление через «О приложении», два порта на модели JS-моста. Модель JVM проверила запрет недопустимых значений и чтение настройки другим экземпляром моста |
| Статика | `ruff check .`, `node --check ui/app.js`, actionlint, `python scripts/generate.py` и проверка отсутствия изменений в colab, nbformat.validate, pip check и Bandit уровня medium и выше пройдены |

### Регрессия на ПК и локальная проверка Android

- Для 609f2d8 два JUnit содержат те же 143 успешных сценария, что и [GitHub №9](docs/evidence/actions-9.xml). Оболочка параллельного запуска вернула код 1 без объяснения. Для 9c316a0 прогоны разделены. Из отдельного `git archive` выполнены `python -m pytest -q --junitxml=tests7.xml` с FFmpeg 7.1.5 и `python -m pytest -p no:cacheprovider -q --junitxml=/review/tz3-10-6.xml` в Ubuntu 24.04 без сети с FFmpeg 6.1.1. Коды обоих процессов 0. Успешно по 143 из 143, без пропусков, за 193,21 и 151,67 с соответственно.
- В Chromium выполнены `python -m scripts.ui_check`, `python -m scripts.ui_transitions`, `python -m scripts.ui_addendum`. Проверены 320, 390, 400 и 768 px, язык, темы, анимации и уменьшенное движение. В первом варианте задержка для проверки замены файла затронула добавленный ролик. Исправлен порядок фикстур. При генерации снимков после reload приветствие преградило доступ к кнопке. Сценарий теперь проверяет язык и явно закрывает окно. Все три сценария прошли с генерацией снимков. При сборе вывода исправлен путь к журналам нового прогона.
- `buildozer -v android debug`, `bash scripts/verify_android.sh debug`, `sha256sum -c SHA256SUMS` прошли с повторным использованием готовых нативных библиотек. SHA-256 локального APK 609f2d8 — `fc0d383ceb4f294690a19975d87f04a6355d3b3dc1ab61377ebc29bdce8f33f2`. Для 9c316a0 — `d170fccebd21d03209df57d942d9b0fd24a64e1f9e7432d9bc94f3e43b9f2d3e`. Проверены CRC и побайтно 66 ресурсов из ui, LICENSES и colab в обоих APK. Обнаружены 18 библиотек Python и 135 ELF. `python -m scripts.audit_android` для 9c316a0 вернул 1, одна находка KI-01. `python -m pip --no-cache-dir index versions Pillow` показал 13.0.0.
- Физический Android, настоящий системный выбор, реальный запуск внешних приложений и буфер обмена, официальная сессия Google Colab, подпись владельца и выпуск не проверены. Сведения о сборках разных SHA разделены ниже.

### Повторная проверка из ZIP 0e31d9a

При распаковке сверены 185 файлов, CRC и воспроизводимость генерации блокнота. 143 из 143 pytest, Bandit, ui_check и ui_transitions прошли. В ui_addendum один прогон завершился ошибкой EvalError при ожидании window.ready, потому что script-src запрещает eval. В трёх сценариях ожидание переведено на DOM-атрибут готовности и опрос через протокол автоматизации. Политика CSP приложения не менялась. После исправления все три сценария прошли. Смена порта с имитацией JS-моста дополнительно проверена 10 раз из 10.

## 29.12.2026 · [GitHub Actions №9](https://github.com/tpebopfx/BatchConv-App/actions/runs/52526118812)

Коммит `609f2d8e17e2c29d3af9299316c1b057b644b8db`. Успешны минимальная установка, [143 из 143 тестов](docs/evidence/actions-9.xml) за 52,736 с, JVM, три сценария Chromium, Bandit, [сборка и инспекция ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52526118812/job/162509081359), включая 56 текстов и индекс. Итог **failure**. В [аудите ПК](docs/evidence/actions-9/desktop-audit.json) и [аудите APK](docs/evidence/actions-9/android-audit.json) единственная находка — CVE-2026-137940 в Pillow 13.0.0, список исправленных версий пуст. Выгрузка APK пропущена.

В [описи](docs/evidence/actions-9/components.cdx.json) указан SHA-256 `37e7e7a1d15bea2f51351c61484572e1cb14d88a361986cb63d86231feaf9d5a`. Перечни 18 Python-библиотек и 135 ELF совпали с локальной упаковкой этого SHA. Одинаковые хеши у 55 ELF из 135. SHA-256 трёх архивов с отчётами совпали с digest GitHub.

## 29.12.2026 · [GitHub Actions №8](https://github.com/tpebopfx/BatchConv-App/actions/runs/52477411585)

Ветка feature/tz3, head_sha `dd2c44affdbad0fcfac04a416f442021f249dd06`. Успешны минимальная установка, [Quality / tests](https://github.com/tpebopfx/BatchConv-App/actions/runs/52477411585/job/162343460865) и подготовка SDK. На GitHub пройдено 133 из 133 тестов pytest за 51,446 с без пропусков и ошибок. Успешны также тесты на JVM и оба прогона Chromium. [JUnit без имени узла](docs/evidence/actions-8.xml). Сборка и статическая проверка ARM64 прошли. **Итог всего процесса — failure** из-за двух обязательных аудитов. Проверки не отключались, выдача приложения пропущена.

### Чистая сборка GitHub

[Журнал ARM64](https://github.com/tpebopfx/BatchConv-App/actions/runs/52477411585/job/162344655969) подтверждает обнаружение API 36 и NDK 28c, успешные buildozer и verify_android.sh. В APK 1.4.0, versionCode 102410400, minSdk 24, targetSdk 36, подпись v2, разрешение INTERNET, 135 ELF с проверкой 16 КиБ. Предупреждение о расположении SDK из №6 отсутствует. В [описи APK](docs/evidence/actions-8/components.cdx.json) SHA-256 `34b056e1ca965d76a8544585df6078c58391ff04f4fe097fdd10e5a3de7465fb`. Это значение отчёта CI. Получить бинарный файл с GitHub и независимо пересчитать его хеш нельзя, выгрузка заблокирована.

| Проверка | Итог |
| --- | --- |
| [ПК](docs/evidence/actions-8/desktop-audit.json) | Проверены все 8 пакетов из requirements.lock. Найдена CVE-2026-137940 в Pillow 13.0.0 |
| [APK](docs/evidence/actions-8/android-audit.json) | Проверены все 17 дистрибутивов PyPI из 18 библиотек. Локальный модуль android 1.0 поставляет p4a. Та же CVE в Pillow, других находок в этом аудите нет |
| Доступность исправления | В обоих JSON поле fix_versions пустое. `python -m pip --no-cache-dir index versions pillow` 29.12.2026 снова показывает последней 13.0.0 |
| Выходы GitHub | Архивы скачаны через gh api. SHA-256 всех трёх совпали с digest GitHub. В android-dependencies только два JSON, без APK, подписи и исходных журналов |
| Сравнение с локальной упаковкой dd2c44a | Имена и версии 18 библиотек Python и перечень 135 ELF совпали. Совпали хеши 55 ELF, у 80 они отличаются. Побайтовая идентичность разных окружений не установлена. Сравнение QA-009 относится к двум предыдущим локальным сборкам |

SHA-256 загруженных архивов для проверки происхождения данных

```text
451f57ce8222b496e9c79f1d2733e1ed6e9a5368b5395d8fe90622a888d910f6  checks.zip
0f0a887e62206bc634f57187955461db4b68b63852b6105ff0aaa62cf731efef  audit.zip
8c72c102b629720f9f5d534d9b2505ae1f32cae6a4eadde1169d3a29a11677f1  android-dependencies.zip
```

**Разбор журнала.** Все пять SyntaxError относятся к намеренно некорректным примерам в Lib/test CPython. После пяти неудачных поисков готовых пакетов p4a собрал компоненты, их наличие подтверждает опись. У ПК MarkupSafe 3.0.4, в APK 3.0.3. Сохраняются предупреждения Cython и Kivy. При включённом подробном режиме Gradle указал на запись namespace в генерируемом build.gradle. Такой синтаксис присваивания планируется удалить в Gradle 10. Прогон не является проверкой совместимости с новой версией Gradle.

### Другие проверки коммита dd2c44a

| Дополнительная локальная проверка | Результат |
| --- | --- |
| Распаковка `git archive dd2c44a` отдельно от репозитория | Успешны `pip check`, Ruff, node --check, Bandit -ll, scripts/check_progress.py и scripts/test_transfers.sh |
| `python -m pytest -q` в Python 3.14.10 | FFmpeg 7.1.5 — 133/133 за 160,47 с. Контейнер Ubuntu 24.04 с FFmpeg 6.1.1 без сети — 133/133 за 134,48 с |
| Мост на JVM с тестовыми реализациями Android API | Тестовый провайдер проверил ожидание закрытия, отказ close, отмену, повтор JSON, устаревший идентификатор, отказ публикации, очистки и чтения, короткий вход, удаление временного файла и повтор с неизвестной длиной. Вспомогательная проверка в /workspace/scratch/tz3-ci/bridge-probe, на телефоне не запускалась |
| `buildozer -v android debug`, `bash scripts/verify_android.sh debug`, `sha256sum -c SHA256SUMS` | Локальная повторная упаковка с готовым дистрибутивом p4a, JDK 17. APK 33 167 258 байт, SHA-256 `8823b79db74b5f8276cbe95d313e166ea2b7259e5a8d208d670d7430b03afa27`. Пройдена инспекция, 135 ELF. Восемь упакованных файлов UI и Colab побайтово совпали с dd2c44a |
| `python -m scripts.audit_android` | У локального APK 18 библиотек Python, 17 проверяемых дистрибутивов. Код 1 из-за Pillow 13.0.0, CVE-2026-137940 |

Дополнительные пробы на ПК

- Из архива FFmpeg 8.0.2 с SHA-256 из recipes/ffmpeg собран ограниченный набор кодеков Linux. `python -m pytest -q tests/test_tz3.py::test_verify_damaged_second_track tests/test_media_verification.py` прошёл 7/7. Отдельно приняты целые MKA с двух версий FFmpeg, MKV и MP4, отклонены оба повреждённых MKA. Запуска ARM64-кода на устройстве не было.
- Отдельный JVM-прогон с тестовым провайдером и записью на диск `java -ea -Xmx64m -cp classes SizeProbe` передал 524 288 000 байт при неизвестном размере. При 524 288 001 байте каталог импорта остался пуст. Пределы реального провайдера входят в QA-045.
- Проверены размеры UTF-8 для тестовой пары Colab. JSON с 20 длинными именами занял 20 915 байт, notebook — 128 519 байт. Оба меньше 256 КиБ. 21-й элемент отклонён.
- В процессе Python 3.14 на ПК через sys.modules отключены десять отсутствующих в журнале модулей CPython (`_bz2`, `_dbm`, `_gdbm`, `_lzma`, `_multiprocessing`, `_posixshmem`, `_uuid`, `_zstd`, `grp`, `readline`). С Settings.for_android прошли health, запрет dev-config, профили, PNG → JPEG и WebP, история, ZIP с проверкой CRC и декодированием обоих изображений. Реальный WebView не участвовал.
- `adb devices` не нашёл подключённых устройств. Физический Android, системный провайдер, официальная сессия Colab и обновление приложения с подписью владельца не проверены.

## 29.12.2026 · KI-13

База `2c87fc7`. Пройдены `bash scripts/test_transfers.sh` на JDK 17, `javac --release 8` с android.jar API 36 и локальными классами p4a, `node --check ui/app.js`, `ruff check .`, actionlint. Из tests/test_frontend_security.py и tests/test_tz3.py для фильтра `-k "schema_v2 or apk or bridge or native or frontend"` прошли 12 тестов, включая размер UTF-8 пары Colab. JVM проверяет передачу по блокам, короткое чтение с указанной длиной, неизвестный размер, отказ чтения, нехватку места, 524 288 000 и 524 288 001 байт, отмену, запоздалый callback, повтор, очередь двух разных документов и отказ close. Длинный поток синтетический, без записи 500 МиБ на устройство.

В первом запуске scripts.ui_check Playwright сразу вызвал функцию заглушки при установке сценария отмены. После исправления тестовой функции пройдены scripts.ui_check и scripts.ui_transitions с системным Chromium. Подтверждены RU/EN, обе комбинации частичного сохранения, повтор с теми же данными одного файла, отмена, ошибка моста, запрет автоматического открытия. Не проверены SAF, реальный MediaStore, поведение Activity и освобождение занятого провайдером места.

## 29.12.2026 · повторный запуск №7

[GitHub Actions №7](https://github.com/tpebopfx/BatchConv-App/actions/runs/52475941332), head_sha `59d5e7ddd19226015c31142e10285d597e4c3011`, feature/tz3. Минимальная установка и [тесты](https://github.com/tpebopfx/BatchConv-App/actions/runs/52475941332/job/162338588168) успешны. В [JUnit без имени хоста](docs/evidence/actions-7.xml) 133 теста за 46,581 с, без пропусков и сбоев, включая QA-008 и оба повреждения QA-093. Новых относительно №6 — 21. Сверены SHA-256 скачанных архивов checks и audit с GitHub. В аудите ПК одна уязвимость на 8 пакетов, KI-01. Выдача APK заблокирована. [Диагностическая сборка](https://github.com/tpebopfx/BatchConv-App/actions/runs/52475941332/job/162339634285) остановилась на обнаружении Android SDK в p4a. APK и отчёта зависимостей APK нет.

### Исправление обнаружения Android SDK

В №7 отдельная ссылка только на sdkmanager удовлетворила Buildozer, но в pythonforandroid/build.py на bb42398b проверяется наличие avdmanager. В изолированном SDK вызов `pythonforandroid.build.get_available_apis(sdk_dir)` повторил BuildInterruptingException. В scripts/prepare_android.sh перенесён весь комплект команд в cmdline-tools/latest, оставлена ссылка на sdkmanager для Buildozer, добавлена предварительная проверка списка API. Локально с имеющимися платформами без переустановки и старыми CLI 4.0.0 `bash -n`, `sdkmanager --version`, `avdmanager list target` и функция p4a прошли. Возвращены [34, 36]. Старый локальный комплект содержит метаданные tools и предупреждает о расположении. Результат на CLI GitHub проверить в следующей чистой сборке.

На локальном дереве при подготовке этого коммита `python -m pytest -q --junitxml=…` прошёл на FFmpeg 7.1.5 за 160,02 с, в контейнере с 6.1.1 за 124,52 с. Оба раза 133 из 133. После уточнения текста отказа повторены 15 тестов аудита. На 59d5e7d прошли scripts.ui_check, scripts.ui_transitions (Chromium), Bandit -ll, node --check, nbformat.validate и повторная генерация без diff. В копии проекта Gradle прошлой сборки `./gradlew help --no-daemon --offline --warning-mode all` выявил устаревающую запись namespace в шаблоне p4a. Для полной диагностики проверяется вывод assembleDebug.

## 29.12.2026 · подготовка повторного запуска

Медиа в `4e93917`. Поверх этого SHA изменены проверки CI. Команда `python -m pytest -q tests/test_audit.py` дала 15 из 15. В контейнере Ubuntu 24.04 с отключённой сетью прошло 22 из 22 по фильтру `-k "audit or report or exact_pin"`. Реальный pip-audit с пустым кешем получил 503 от тестового прокси при подключении к pypi.org, проверка завершилась с Incomplete audit. Проверены пустой, неполный, устаревший и испорченный отчёты, повтор пакета, подмена версии, тайм-аут и запись идентификатора при ненулевом коде.

В отдельном каталоге `python -m scripts.check_audit --run` для requirements.lock и `python -m scripts.audit_android` для ранее сохранённого docs/evidence/android.cdx.json проверили 8 и 17 пакетов. Оба завершились с кодом 1 из-за CVE-2026-137940, исправленные версии отсутствуют. Повторить на новой сборке. Пройдены `ruff check .`, `bash -n` для scripts/*.sh, `actionlint -no-color .github/workflows/*.yml` и проверка запуска sdkmanager через новую ссылку (локально 4.0.0). Проверка полного окружения SDK предстоит на GitHub.

## Исходная проверка архива

28 декабря 2026 · ветка feature/tz3 · код приложения `d276a52bf93502c8f61dd73308cabf99a5c8978c`. Это проверка диагностического варианта. Стабильная версия не подтверждена.

| Среда | Результат | Доказательство |
| --- | --- | --- |
| Регрессия Linux, Python 3.14.10 | 112 пройдено, 0 ошибок, 0 пропусков, 104,01 с при повторном прогоне из ZIP. Сохранены 59 исходных тестов, добавлено 53 | [JUnit XML](docs/evidence/pytest.xml) |
| Chromium 156.0.8078.79, Playwright, локальный Flask | Пройдено. RU/EN, две темы, ширина 320 px, четыре вкладки, смешанная очередь, повтор, ручная передача, пропажа кодека и проверка JS-моста | [Итог запуска](docs/evidence/chromium.txt) · [сценарий](scripts/ui_check.py) |
| Настольные кодеки | FFmpeg и FFprobe 7.1.5, Pillow 13.0.0 с JPEG, zlib и WebP. Синтетические входы | [Runtime ПК](docs/evidence/desktop-runtime.json) |
| Android, локальная компиляция | Сборка ARM64 debug успешна. Включённые в APK файлы UI и notebook совпадают с исходниками | [Статическая инспекция](docs/evidence/apk-inspection.txt) |
| Установка, Android WebView, реальные SAF и MediaStore | Не проверено. ADB не показал подключённых устройств, /dev/kvm отсутствует | [Матрица устройств](#устройства-и-среды) |
| Colab | Пройдены локальные проверки схем, worker и повторное выполнение ячеек с адаптером загрузки. Официальная сессия Google не запускалась | test_notebook_replay, test_schema_v2_partial_and_duplicates, test_colab_mixed_batch_and_no_local_engine |
| GitHub Actions | [Запуск №6](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832) на cc5e36b завершился с ошибкой. APK собран и проверен, выдача пропущена | [Инструкция](README_APK.md) |

**Счётчики разных проверок независимы.** [Матрица ТЗ](docs/ACCEPTANCE.md) содержит 81 из 112 подтверждённых сценариев. Остались 30 на Android и один в официальной сессии Colab. Один тест может покрывать несколько пунктов и наоборот. Статус конкретного требования приведён в [трекере](REQUIREMENTS_TRACKER.md).

## Включение патча QA-093 · 29.12.2026

Перед изменениями сохранён `126faa6`. Успешны проверка SHA-256 патча, `git apply --check` и побайтовая сверка четырёх изменённых файлов с проверенной копией. `python scripts/generate.py`, `ruff check .` и `git diff --check` прошли. Команда `python -m pytest -q tests/test_media_verification.py tests/test_tz3.py::test_verify_damaged_second_track tests/test_tz3.py::test_cancel_boundary tests/test_colab_worker.py::test_colab_worker_remux_preserves_stream_codec` дала 10 из 10 на Debian с FFmpeg 7.1.5 и 10 из 10 в Ubuntu 24.04 с FFmpeg 6.1.1 (в контейнере отключён только кеш pytest). ADB не обнаружил подключённых устройств. Старый APK ниже относится к исходной сборке до патча.

## Разбор журналов GitHub Actions от 28.12.2026

[BatchConv Android CI №6](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832) · `feature/tz3` · `cc5e36b0e9afac2db104295aedbab01601c7becd` · **failure**. Проверка 29.12.2026. Файлы журнала и ответы GitHub по шагам совпали. Проверены 43 записи ZIP и контрольные суммы архива. Доступны артефакты `checks` и `audit`. Исходные журналы и персональные данные в репозиторий не включены.

| Задание | Подтверждённый результат |
| --- | --- |
| [quality / minimal](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832/job/162034428341) | Успешная установка и импорт в минимальном окружении |
| [quality / tests](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832/job/162034427883) | Проверки Ruff и документов прошли. В JUnit 111 успешных тестов, 1 отказ, 0 пропусков. В `tests/test_tz3.py:642` тест `test_verify_damaged_second_track` не получил ожидаемый RuntimeError. FFmpeg и FFprobe 6.1.1-3ubuntu5. Шаги Bandit и Chromium после pytest не выполнялись |
| [quality / audit](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832/job/162034428566) | Код 1. Содержимое audit.json совпадает с [локальным отчётом](docs/evidence/desktop-audit.json). Единственная запись — Pillow 13.0.0, CVE-2026-137940. Список исправленных версий в этом отчёте пуст |
| [ARM64 diagnostic build](https://github.com/tpebopfx/BatchConv-App/actions/runs/52384868832/job/162035356346) | Gradle и verify_android.sh успешно завершились. Аудит зависимостей APK обнаружил одну уязвимость и вернул код 1. Шаг загрузки APK пропущен |

В журнале сборки строки 36939 и 37176 подтверждают получение и проверку debug APK 1.4.0, versionCode 102410400, API 24–36, подпись v2 и 135 ELF с выравниванием 16 КиБ. Строки 37314–37316 относятся к последующему отказу аудита. Все 18 дистрибутивов Python совпали по имени и версии с [локальным SBOM](docs/evidence/android.cdx.json). Это согласуется с [локальной находкой](docs/evidence/android-audit.json) по Pillow, но отдельный Android-отчёт этого запуска не был выгружен. По одному журналу нельзя установить идентификатор Android-уязвимости или хеш собранного APK.

В `.github/workflows/build-android.yml` компиляция запускается и при ошибке Quality. Для выгрузки требуются успешные Quality и все предыдущие шаги сборки, значение `ANDROID_DISTRIBUTION_APPROVED=true` и событие вне pull request. Уже двух отказов достаточно для пропуска выгрузки. Значение переменной в этом запуске неизвестно. Проверки не отключались. Новый запуск после обновления Pillow всё равно потребует повторной проверки QA-093.

**Предупреждения.** Пять неудачных попыток найти готовые пакеты MarkupSafe, Pillow, PyJNIus, android и Kivy компенсированы сборкой из исходников. Эти модули обнаружены при инспекции. Версия NDK в журнале — 28c, совпадает с заявленной. SDK сообщил о нестандартном расположении cmdline-tools. В зависимостях отмечены устаревающие конструкции Cython. Gradle 8.14.3 предупреждает о несовместимости с Gradle 9.0. До обновления требуется запуск с `--warning-mode all` и проверка источника предупреждений (KI-12). Исполнение на Android не проверялось.

Сверка выполнялась через `gh api` для заданий и артефактов запуска, `gh run download 52384868832`, чтение JUnit XML и audit.json, `python scripts/check_progress.py` и `git diff --check`. В регламенте теперь явно требуется полностью успешный GitHub Actions для точного коммита кандидата.

### QA-093 · воспроизведение 29.12.2026

Проверены две установки FFmpeg с FFprobe на Linux x86_64. В изолированном контейнере Ubuntu 24.04 установлен тот же пакет 6.1.1-3ubuntu5, что и в журнале GitHub. На Debian установлен 7.1.5-0+deb13u1. Код в cc5e36b и 087e410 одинаковый. Команда `python -m pytest -q tests/test_tz3.py::test_verify_damaged_second_track` воспроизвела ошибку на 6.1.1 и прошла на 7.1.5.

Каждая версия создала по одному двухсекундному MKA с двумя потоками FLAC. В копии каждого файла 128 байт внутри предпоследнего пакета второй дорожки заменены нулями. Первая дорожка декодируется. Обе установки проверили **те же четыре файла**, чтобы отделить эффект декодера от версии, создавшей образец.

| Вход | Исходная проверка 6.1.1 | Исходная проверка 7.1.5 | Экспериментальная проверка 6.1.1 и 7.1.5 |
| --- | --- | --- | --- |
| Два целых файла | Приняты оба | Приняты оба | Приняты оба |
| Две копии с повреждением | **Ошибочно приняты обе** | Обе отклонены | Обе отклонены |

В обоих случаях FFmpeg 6.1.1 выводит `invalid residual` и `decode_frame() failed` в stderr, но с `-xerror` возвращает код 0. Версия 7.1.5 для тех же файлов возвращает 183. Функция `verify_media_output` в batchconv/converters.py при проверке декодирования отбрасывает stderr и полагается на код завершения. Это позволяет пропустить повреждение на данном этапе. Запуск на Android с его версией FFmpeg этим опытом не проверялся.

**Вариант исправления проверялся на отдельной копии.** При `-v error` сообщения читаются порциями без хранения исходного текста. Учитываются как ошибки декодирования, так и ненулевой код завершения. Дополнительная проверка CRC выявляет повреждения, при которых меняются два бита, а файл ещё удаётся декодировать. Одного `-err_detect crccheck+explode` на версии 6.1.1 оказалось недостаточно.

Первый вариант отклонил целый MKV в test_colab_worker_remux_preserves_stream_codec. На каждой установке результат был 117 из 118. При записи декодированных кадров в null округление разных временных меток до одного значения вызывало диагностическое сообщение о DTS. Во втором варианте только для проверки заданы `-fps_mode:v passthrough` и `-enc_time_base:v 1:1000000`. Сам видеофайл не изменяется.

**Результаты эксперимента с патчем BatchConv-QA-093.patch** (SHA-256 `320b5958d2adfc1195bbb9a3e0bae97e22ed55433bf4b089310e5d80e65b1ef4`). База — `087e410`. Изменены только в эксперименте batchconv/converters.py, colab/BatchConv_Encoder.ipynb, tests/test_tz3.py и tests/test_media_verification.py. На момент эксперимента патч был передан отдельно. На базе `126faa6` он включён в ветку.

| Проверка экспериментальной копии | Результат |
| --- | --- |
| Ubuntu 24.04, FFmpeg 6.1.1, `python -m pytest -p no:cacheprovider -q` | 118 успешных, 0 ошибок, 0 пропусков, 112,08 с |
| Debian, FFmpeg 7.1.5, `python -m pytest -q` | 118 успешных, 0 ошибок, 0 пропусков, 138,96 с |
| Chromium, `python -m scripts.ui_check` и `python -m scripts.ui_transitions` | Оба пройдены |
| `ruff check .`, `bandit -r batchconv main.py colab -ll` | Пройдено. Bandit не сообщил замечаний уровня Medium и выше |
| `git apply --check`, применение в чистой распаковке, `python scripts/generate.py`, `nbformat.validate` | Пройдено, четыре файла совпали с проверенной копией. Для nbformat использовано отдельное окружение с пакетом 5.11.1 |

Дополнительные проверки включают две битовые ошибки в одном пакете FLAC, нулевой код выхода при сообщении декодера, 2 МиБ диагностического вывода, ненулевой код без сообщения, отмену и тайм-аут. Удаление временных данных при отмене проверено существующими тестами. В этом эксперименте не проводилась сборка для Android и проверка в GitHub Actions.

## Локальная регрессия до запуска №6


Команды выполняются из корня проекта. Для регрессии использована чистая распаковка `git archive` из d276a52 и повторно из 4f3d9c1. Пути отчётов ниже относительные, в комплекте сохранены обезличенные результаты.

| Команда | Результат |
| --- | --- |
| `python -m pip install --require-hashes -r requirements.lock`, `python -m pip check` | Чистая минимальная установка, импорт API, Flask и PIL успешен |
| `python -m pip install --require-hashes -r requirements-dev.lock`, `python -m pip check` | Чистая тестовая установка с jsonschema и Playwright успешна |
| `ruff check .`, `node --check ui/app.js`, `bash -n` по каждому scripts/*.sh | Пройдено. Ранее было 19 замечаний Ruff |
| `python scripts/generate.py` и сравнение SHA-256 UI и notebook, `nbformat.validate` | Повторная генерация не изменила данные. Структура блокнота корректна |
| `python -m pytest -q --junitxml=reports/tests.xml` | 112 из 112. В XML удалено имя узла |
| `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check` | Пройдено на ПК. Снимки README сделаны со сгенерированными тестовыми файлами |
| `bandit -r batchconv main.py colab -ll -f json -o reports/bandit.json` | [0 замечаний Medium и выше](docs/evidence/bandit.json), в том числе устранён B608. Проверка не утверждает отсутствие низкоприоритетных находок |
| `actionlint -no-color .github/workflows/*.yml` | Пройдено локально. Проверку окружения GitHub runner это не заменяет |
| `buildozer -v android debug`, `bash scripts/verify_android.sh debug` | Успешно. Хост сборки Linux x86_64 с Python 3.12 и Java 17. В GitHub workflow Python 3.14. Встроенный в Android Python по рецепту 3.14.2 |
| `pip-audit --require-hashes -r requirements.lock -f json -o audit.json` | **Не пройдено**. В [8 зависимостях ПК](docs/evidence/desktop-audit.json) найдено CVE-2026-137940 для Pillow 13.0.0 |
| `python -m scripts.audit_android` после проверки APK | **Не пройдено**. Та же запись в [17 установленных пакетах PyPI](docs/evidence/android-audit.json). Модуль android 1.0 поставляет p4a. Аудит PyPI не охватывает нативный C/C++ и Gradle |

В отчётах аудита список исправленных версий для CVE пуст. Исключений нет. Проверки остаются обязательными. Для повторения сборки на чистой машине и создания переменной RUNNER_TEMP см. [README_APK.md](README_APK.md).

## Диагностический APK

| Поле | Значение |
| --- | --- |
| Имя | batchconv-1.4.0-arm64-v8a-debug.apk |
| SHA-256 файла | `daf39e9afb731f28f29ccfae59962c2bd81a18ba068754e04f425de243ab7fb4` |
| applicationId, versionCode | org.batchconv.batchconv, 102410400 |
| Подпись | apksigner verify, v2, Android Debug. Совместимость с ключом владельца не устанавливалась |
| ABI и API | arm64-v8a, minSdk 24, targetSdk 36 |
| Манифест | INTERNET, allowBackup=false, extractNativeLibs=true, networkSecurityConfig указан |
| ZIP и ELF | zipalign -c -P 16 -v 4 пройден. 135 ELF, включая вложенные модули, PT_LOAD 0x4000. Среди прямых NEEDED не обнаружено отсутствующих зависимостей относительно комплекта библиотек и NDK API 24 |
| Состав | [CycloneDX](docs/evidence/android.cdx.json) содержит 18 дистрибутивов Python и хеши ELF. Flask 3.1.3, Pillow 13.0.0, Kivy 2.3.2, PyJNIus 1.7.0. Найдены _imaging, _webp, _sqlite3, FFmpeg и FFprobe |
| Ограничение | Выравнивание и наличие библиотек не доказывают запуск. Бинарник не является подписанным владельцем кандидатом |

При первой компиляции обнаружена зависимость libwebp от libsharpyuv. В рецепт добавлена недостающая библиотека. После обновления рецепта QA-009 повторён на чистом дереве нативной сборки и с повторным использованием нового комплекта. Для передачи выбран APK чистой сборки.

## Воспроизведённые ошибки и исправления

- Базовый архив на Python 3.12.14 дал 58 успешных тестов и отказ импорта jsonschema. После добавления тестового lock все исходные проверки сохранены.
- Сбой при повороте −90° воспроизводился в нормализации углов. test_real_rotation и test_real_silent_hd проверяют повёрнутые файлы.
- Преждевременный статус при превышении размера результата обнаружен в регрессии. Очистка выполняется до показа терминального состояния. Повторный набор прошёл.
- test_low_space_after_first_pass проверяет недостаток свободного места перед вторым проходом, отсутствие частичного файла и успешный повтор. test_verify_damaged_second_track локально на FFmpeg 7.1.5 подтверждает отказ при повреждении второй дорожки, когда первая декодируется.
- Первый APK сохранял allowBackup=true. Проверяемый экземпляр собран повторно с false. Проверка манифеста теперь контролирует этот флаг.
- В браузере воспроизведены потеря ответа принятого POST, обрывы опроса, запоздалый ответ A после выбора B, двойной запуск, выбор 21 файла, загрузка ZIP и две попытки энкодера с одним исходником.
- Проверки отказа подписи, неправильного package и ABI используют специально подготовленные отчёты. Проверка собственного APK выполнялась отдельными реальными инструментами Android SDK.

## Устройства и среды

| Конфигурация §33 | Статус | Что фиксировать |
| --- | --- | --- |
| Samsung Galaxy A05s SM-A057F, Android 15 | Не проверено | Версия WebView, RAM, место, старт в авиарежиме, 4K и нагрев |
| API 24 | Не проверено | Минимальная версия, синтаксис JS, запуск и выбор файла |
| API 28 и 29 | Не проверено | Отмена создания документа, очередь сохранений, переход на MediaStore |
| API 33 и 34 | Не проверено | Работа без широкого доступа к файлам, возврат из фона |
| API 35 и 36 | Не проверено | Системные панели, клавиатура, жесты, обновление и восстановление |
| ARM64 со страницами 4096 и 16384 | Не проверено | Фактический PAGE_SIZE, открытие, декодирование, экспорт и повтор |
| Устройство с ограниченными кодеками | Не проверено | Доступность режимов, явный выбор альтернативы, причины отказов |
| Официальная сессия Colab | Не проверено | Ручная загрузка JSON и исходников, скачивание и открытие результата |

Для каждого нового испытания запишите QA-ID, дату, commit, вариант, ABI, хеш APK, модель, API, версию WebView, размер страницы, свободную память и место. Укажите синтетический образец и его SHA-256, разрешение, частоту, дорожки, язык, тему, настройки и исполнитель. Сохраните ожидаемое и фактическое поведение, время, размеры, остаточные файлы, обезличенное доказательство и следующее действие. Владельцу не следует удалять установленное приложение ради теста.

## Проверка документов после возобновления

`python scripts/check_progress.py verified/*.apk` подтвердил идентификаторы, статусы и связь отчётов с приложением. На отдельной временной копии проверены отказы при неизвестном номере, недопустимом статусе, повторном ID, расхождении с матрицей и подмене APK. При первой настройке отрицательного теста заменили слово в легенде. После исправления тестового примера заменялась ячейка статуса и все пять некорректных вариантов были отклонены. Ruff, bash -n и actionlint прошли. В workflow путь к APK не передаётся, так как там проверяется новый экземпляр.

Для доработки сверки профилей выполнены `python -m pytest tests/test_frontend_security.py tests/test_formats.py -q` (10 из 10) и `CHROMIUM=/usr/bin/chromium python -m scripts.ui_check` (пройдено). Пропажа AAC и отказ сохранения пары воспроизводятся через контролируемые ответы. Отдельно проверены MIME JPEG, MP3, Ogg и MKV при выборе Colab. Этот тест проверяет JS-контракт и не запускает Java.

## Контрольные прогоны после расширения трекера

В tests/test_tz3.py добавлены семь проверок миграции и отката, очереди, гонок, работы без FFmpeg, размеров потока и отказа невалидных схем. Второй запуск из четырёх тестов проверил подмену результата декодируемым файлом неверного размера, реальный 4K со звуком в двух ориентациях и круг при SAR 16:15. Обе группы пройдены. Изменённая страница из 8ed600d пересобрана и проверена по байтам в assets/private.tar.

Команда `python -m scripts.target_check` выполнила два двухпроходных задания с одинаковым [синтетическим источником](docs/evidence/target-size.json) в локальном worker. AVI с шумом, 800×500, 25 кадров/с, 8 секунд, без звука, 120 015 270 байт. Цель 25 000 000 байт. Быстрый режим дал 20 731 563 байта (−17,07%), сбалансированный — 21 494 725 байт (−14,02%). В обоих случаях проверка H.264 прошла, предупреждение о выходе за ±5% присутствовало. На этом искусственном материале попасть в диапазон не удалось. Дополнительные измерения на двухминутных роликах приведены ниже.

Проверка статистики перед вторым проходом охватывает libx264 и MPEG-4, отсутствие и обрыв .log и повторную попытку. Пройдено 11 связанных проверок. Ещё 5 тестов проверили выбор видеопотока при обложке, временные метки 30000/1001 и VFR, импульсы аудио и политики PQ/HLG. В первом эксперименте FFprobe не обнаружил transfer у двух подготовленных примеров. Признаки записаны в параметры x264, обе метки независимо подтверждены при повторе. Общий результат группы после исправления входов — 5 из 5. Эти синтетические пробы не измеряют субъективное качество HDR.

## Дополнительная приёмка после fda2f81

Исходный код приложения остался на d276a52. В последующем этапе менялись только тестовые сценарии и документация.

### QA-005 и QA-008

- В изолированный локальный Docker-образ включены CPython 3.14.10, библиотеки загрузчика, минимальные зависимости requirements.lock и исходники. FFmpeg и FFprobe в образе отсутствуют. Запуск без сети, с файловой системой только для чтения и временным диском 320 МиБ. При первой попытке непривилегированному пользователю был недоступен каталог /tmp. После задания режима 1777 для tmpfs команда `python -B -m scripts.no_media_check` прошла. PNG 47×53 преобразован в JPEG и декодирован. Локальные профили звука и видео отсутствуют, API сообщает ffmpeg_unavailable.
- Для имитации недоступного PyPI заданы пустой кеш и неработающий локальный прокси в отдельном процессе. Команда аудита из Quality завершилась с кодом 1 при подготовке pip. Повторная проверка `pip-audit --require-hashes --no-deps --disable-pip --timeout 2 -r requirements.lock -f json -o audit.json` завершилась с кодом 1 при запросе сведений о первом пакете. Отчёт не появился ни в одном из случаев. Дополнительная команда применялась только к тесту сбоя. В CI остаётся полный аудит, signed-release зависит от Quality. Проверка самого GitHub runner для QA-008 ещё нужна.

### QA-085 · двухминутные образцы

Один и тот же код `scripts.target_check.measure` использован для локального запуска worker с двумя новыми источниками. Каждый запуск заново кодирует исходник в два прохода. [Измеренные размеры и SHA-256](docs/evidence/target-motion.json) относятся к синтетическим роликам с движением и звуком.

| Кадр, 25 кадров/с | Вход, байт | Быстрый режим, байт | Сбалансированный, байт |
| --- | --- | --- | --- |
| 960×540 | 113 408 709 | 24 334 192 (−2,66%) | 24 327 384 (−2,69%) |
| 1280×720 | 119 760 199 | 24 343 847 (−2,62%) | 24 342 595 (−2,63%) |

Для воспроизведения из корня с FFmpeg 7.1.5 используйте фрагмент ниже. Идентификаторы контейнера MKV могут менять хеш при повторной генерации.

```python
import hashlib
import subprocess
import tempfile
from pathlib import Path
from scripts.target_check import measure

for resolution in ("960x540", "1280x720"):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        source = folder / "motion.mkv"
        args = (
            f"ffmpeg -nostdin -y -v error -f lavfi -i testsrc2=size={resolution}:rate=25:duration=120 "
            "-f lavfi -i sine=frequency=440:sample_rate=48000:duration=120 "
            "-c:v mpeg2video -b:v 7850k -c:a aac -b:a 128k -ac 2"
        )
        subprocess.run([*args.split(), str(source)], check=True)
        with source.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        for preset in ("fastest", "balanced"):
            data = measure(source, folder, source.stat().st_size, digest, preset)
            data.update(resolution=resolution, duration_s=120, audio=True)
            print(data)
```

Все четыре результата в диапазоне 23,75…26,25 МБ. На восьмисекундном шумовом файле предупреждение корректно показано в обоих режимах. Проверка подтверждает сценарий приблизительного размера из §22.5 на ПК. Строгое ограничение сверху в нём не предусмотрено. Нужны пробы с пользовательским видео на Android.

### Интерфейс, управление и очередь

Команда `CHROMIUM=/usr/bin/chromium python -m scripts.ui_transitions` прошла все семь дополнительных сценариев. [Вывод проверок](docs/evidence/extra-checks.txt). Испытание использует временную рабочую папку и реальные задания FFmpeg. Для воспроизводимости в тесте ограничена скорость чтения входа ключом -re. Состояния задач и статистика получены от приложения.

- QA-051, 057 и 058 проверили один рабочий каталог после двойного нажатия, тот же процесс при продолжении, паузу более двух секунд без её добавления в ETA, остановку дочернего процесса и кнопку повтора.
- QA-065 выполнил три задания с правильными PNG, одно с повреждённым изображением и отмену конвертации видео. Сверены счётчики и три файла ZIP.
- QA-101 и 102 охватили перевод вкладок, настроек, описания режима и карточки анализа, а также смену языка во время паузы и после успеха с проверкой процентов и номера задания.
- QA-105 прошёл 16 сочетаний вкладки, языка и темы при 320 px. Первая версия теста сочла выход глифов H1 на 4 px за высоту строки обрезанием. Измерение показало overflow visible у этих заголовков. После уточнения тест сверяет границы текста с обрезающими элементами и соседним блоком, проверяет горизонтальные границы, прокрутку и попадание в активные кнопки. Стиль приложения не менялся. Проверка доступности TalkBack и системных элементов Android остаётся отдельной.

## QA-009 · повторная проверка из ZIP

Проверен архив коммита 4f3d9c1. После этой проверки менялись только отчёты и подтверждения. Отдельная распаковка для тестов прошла pip check, compileall, 112 проверок pytest за 104,01 с без ошибок и пропусков, scripts.ui_check и scripts.ui_transitions в Chromium. Ранее на d276a52 те же 112 тестов заняли 110,34 с. В JUnit сохранён более поздний результат.

В другой новой папке использованы установленные JDK, SDK, NDK, Buildozer, p4a закреплённой версии и исходные архивы зависимостей. Каталоги нативной компиляции build и dists заранее отсутствовали, ccache отключён. В кеше исходников присутствовали libwebp 1.1.0 и 1.6.0. Хеш архива 1.6.0 совпал с рецептом. Версия в установленном libwebp.pc — 1.6.0. Автоматически скомпилированы libwebp.so, libwebpdecoder.so, libwebpdemux.so, libwebpmux.so и libsharpyuv.so.

Дважды выполнены `buildozer -v android debug`, `bash scripts/verify_android.sh debug` и `sha256sum -c SHA256SUMS` из verified с отдельной отметкой начала каждой сборки. Первая сборка вместе с проверкой заняла около 23 минут 22 секунд, вторая — 29 секунд. Оба APK прошли проверку. [Сравнение сборок](docs/evidence/android-builds.json) показывает одинаковые имена и версии 18 дистрибутивов Python, одинаковые SHA-256 всех 135 ELF, включая вложенные модули, и разные хеши APK целиком. Упаковка не доказана как побайтово воспроизводимая. Содержимое UI и notebook обоих APK сопоставлено с исходниками. Аудит 17 пакетов PyPI из чистой сборки снова завершился кодом 1 по KI-01. Сборку и результаты исполнения на устройстве учитывать отдельно.
