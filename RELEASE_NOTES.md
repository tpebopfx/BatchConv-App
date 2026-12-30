# BatchConv 1.4.0 · development build

## Русский

В очереди конвертера, энкодере и истории появилась дробная частота кадров. Для видео с неравномерными интервалами исправлена передача меток в FFmpeg. При замене ролика частота вновь выбирается по источнику.

После выбора файла видны разрешение видео и ожидаемый размер результата. Появились варианты 480p и 360p. В боковом меню находятся GitHub, Telegram и каталог лицензий с поиском. Приветственное окно можно скрыть и вернуть в разделе «О приложении».

Для MP4 энкодер подбирает чётные стороны без увеличения кадра. При выборе 720p видео 1306×734 станет 1280×720, а 1366×734 станет 1280×688. При смене контейнера размеры сохраняются.

В одной очереди можно выбрать разные профили для снимка, аудиофайла и ролика. Энкодер сохраняет выбранное видео между попытками. Исправлены обработка отрицательного поворота и показ увеличения размера. Строгое сохранение и смена контейнера разделены. Доступность режима зависит от фактических кодеков.

Обнаруженные ошибки декодера блокируют выдачу повреждённого результата даже при нулевом коде выхода FFmpeg. Для нехватки памяти и места на диске предусмотрены разные сообщения. На Android документы сохраняются последовательно. Если из пары Colab сохранился только один файл, можно повторить сохранение второго с теми же настройками.

При локальной обработке не требуется аккаунт Google. Для альтернативного запуска пользователь сам переносит блокнот, JSON и исходники в Google Colab. В этой версии отдельный энкодер использует схему v1, очередь конвертера с возможностью добавить выбранное в энкодере видео использует v2. Результаты Colab нужно скачать до завершения сессии.

Это диагностическая версия. [Ограничения](KNOWN_ISSUES.md) и [результаты испытаний](docs/QA.md) обязательны к прочтению перед проверкой APK. Подтверждённого стабильного релиза нет.

## English

The queue, encoder and history now show fractional frame rates. The encoder preserves irregular timestamps more accurately and resets the frame rate to the source setting when you change the input.

The MP4 encoder fits both dimensions to even pixel counts without upscaling. At 720p, a 1306×734 clip becomes 1280×720 and a 1366×734 clip becomes 1280×688. Remuxing preserves the original dimensions.

The encoder now shows the dimensions of the selected video next to the expected output. New 480p and 360p options are available. The side menu includes GitHub, Telegram and searchable offline licenses. You can hide the welcome dialog and turn it back on in About.

Each queue item can have its own output profile. The encoder retains a selected video across attempts. This build fixes negative rotation handling and reports file growth separately from reduction. Strict decoded-data comparison and container remux are separate modes. Actual codecs determine local availability.

Decoder errors now stop a damaged result from being delivered even when FFmpeg exits successfully. Separate messages identify insufficient memory and storage. Android saves documents sequentially. If only one Colab file was saved, you can retry the missing file with the original settings.

Local use requires no Google account. For optional Google Colab processing, manually transfer the notebook, JSON and source files. The individual encoder uses schema v1 and mixed batches use v2. Download the results before the session ends.

This is a diagnostic build. Read the [known issues](KNOWN_ISSUES.md) and [test record](docs/QA.md) before testing the APK. No stable release has been certified.
