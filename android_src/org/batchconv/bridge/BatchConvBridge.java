package org.batchconv.bridge;

import android.app.Activity;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.widget.Toast;

import org.batchconv.bridge.DocumentTransfers.Outcome;
import org.batchconv.bridge.DocumentTransfers.Request;
import org.json.JSONArray;
import org.json.JSONObject;
import org.kivy.android.PythonActivity;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Pattern;

/** Native SAF import and streaming Downloads export bridge for the trusted local WebView. */
public final class BatchConvBridge extends WebChromeClient implements PythonActivity.ActivityResultListener {
    private int pickerCode = -1;
    private static final int MAX_TEXT_EXPORT_BYTES = 256 * 1024;
    private static final String COLAB_NOTEBOOK_URL = "https://colab.research.google.com/#create=true";
    private static final Pattern SAFE_ID = Pattern.compile("^[a-f0-9]{32}$");
    private static final int MAX_IMPORT_FILES = 20;
    private static final long MAX_IMPORT_FILE_BYTES = 500L * 1024L * 1024L;
    private static final long MAX_IMPORT_BATCH_BYTES = 1024L * 1024L * 1024L;
    private static final long MIN_FREE_BYTES = 100L * 1024L * 1024L;

    private final PythonActivity activity;
    private final WebView webView;
    private final String baseUrl;
    private final String token;
    private final File importRoot;
    private ValueCallback<Uri[]> pendingFileCallback;
    private volatile boolean importInProgress;
    private volatile boolean closed;
    private volatile boolean ready;
    private boolean encoderPicker;
    private final DocumentTransfers.SaveQueue exports = new DocumentTransfers.SaveQueue();
    private final ExecutorService exportWorker = Executors.newSingleThreadExecutor();

    @JavascriptInterface public String getPreference(String key) {
        if (closed || !("lang".equals(key) || "theme".equals(key) || "hideWelcome".equals(key))) return "";
        return activity.getSharedPreferences("batchconv",0).getString(key, "");
    }

    @JavascriptInterface public void setPreference(String key, String value) {
        if (!closed && (("lang".equals(key) && ("ru".equals(value) || "en".equals(value)))
            || ("theme".equals(key) && ("light".equals(value) || "dark".equals(value)))
            || ("hideWelcome".equals(key) && ("1".equals(value) || "0".equals(value))))) {
            activity.getSharedPreferences("batchconv",0).edit().putString(key,value).apply();
        }
    }

    @JavascriptInterface public void uiReady() { if (!closed) ready=true; }
    public boolean isReady() { return ready && !closed; }

    public void close() {
        if (closed) return;
        closed = true;
        activity.unregisterActivityResultListener(this);
        finishPickerCallback(null);
        exports.clear();
        exportWorker.shutdown();
    }

    public BatchConvBridge(PythonActivity activity, WebView webView, String baseUrl,
                           String token, String importRootPath) {
        this.activity = activity;
        this.webView = webView;
        this.baseUrl = baseUrl;
        this.token = token;
        this.importRoot = new File(importRootPath);
        if (!this.importRoot.exists() && !this.importRoot.mkdirs()) {
            throw new IllegalStateException("Cannot create private import folder");
        }
        this.activity.registerActivityResultListener(this);
    }

    @JavascriptInterface
    public String getApiBaseUrl() {
        return baseUrl;
    }

    @JavascriptInterface
    public String getApiToken() {
        return closed ? "" : token;
    }

    @Override
    public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> filePathCallback,
                                     FileChooserParams fileChooserParams) {
        if (closed || importInProgress) {
            filePathCallback.onReceiveValue(null);
            showToast("A file import is already in progress.");
            return true;
        }
        if (pendingFileCallback != null) pendingFileCallback.onReceiveValue(null);
        pendingFileCallback = filePathCallback;
        importInProgress = true;
        try {
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            encoderPicker = fileChooserParams != null && fileChooserParams.getMode() != FileChooserParams.MODE_OPEN_MULTIPLE;
            intent.setType(encoderPicker ? "video/*" : "*/*");
            intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, !encoderPicker);
            pickerCode = DocumentTransfers.nextCode();
            activity.startActivityForResult(intent, pickerCode);
            return true;
        } catch (Exception error) {
            finishPickerCallback(null);
            importInProgress = false;
            showToast("Unable to open the file picker.");
            return true;
        }
    }

    @Override
    public void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (closed) return;
        if (requestCode == pickerCode) {
            if (!importInProgress || pendingFileCallback==null) return;
            if (resultCode != Activity.RESULT_OK || data == null) {
                finishPickerCallback(null);
                importInProgress = false;
                return;
            }
            List<Uri> selected = selectedUris(data);
            // The native bridge delivers metadata to JS; the WebView's file chooser
            // callback is completed now instead of remaining open during provider I/O.
            finishPickerCallback(null);
            new Thread(() -> importSelectedUris(selected), "batchconv-saf-import").start();
            return;
        }
        Request request = exports.accept(requestCode);
        if (request == null) return;
        Uri destination = data == null ? null : data.getData();
        if (resultCode == Activity.RESULT_CANCELED) {
            finishSave(request, Outcome.CANCELLED);
        } else if (resultCode != Activity.RESULT_OK || destination == null
                || !"content".equalsIgnoreCase(destination.getScheme())) {
            finishSave(request, Outcome.FAILED);
        } else {
            saveInBackground(request, destination);
        }
    }

    private List<Uri> selectedUris(Intent data) {
        List<Uri> result = new ArrayList<>();
        if (data.getClipData() != null) {
            int count = data.getClipData().getItemCount();
            for (int index = 0; index < count; index++) {
                Uri uri = data.getClipData().getItemAt(index).getUri();
                if (uri != null) result.add(uri);
            }
        } else if (data.getData() != null) {
            result.add(data.getData());
        }
        return result;
    }

    /** Copy provider URIs into app-private storage before passing metadata to JavaScript. */
    private void importSelectedUris(List<Uri> selected) {
        JSONArray imported = new JSONArray();
        long batchBytes = 0;
        int rejected = 0;
        ContentResolver resolver = activity.getContentResolver();
        for (Uri uri : selected) {
            if (closed || imported.length() >= (encoderPicker ? 1 : MAX_IMPORT_FILES)) { rejected++; continue; }

            String id = UUID.randomUUID().toString().replace("-", "");
            File folder = new File(importRoot, id);
            File target = new File(folder, "source.part");
            boolean created = false;
            long copied;
            try {
                if (!"content".equalsIgnoreCase(uri.getScheme())) throw new SecurityException("Only content URIs are accepted");
                String displayName = queryDisplayName(uri);
                long expected = querySize(uri);
                created = folder.mkdirs();
                if (!created) throw new IllegalStateException("Cannot create import folder");
                try (InputStream input = resolver.openInputStream(uri);
                     FileOutputStream output = new FileOutputStream(target, false)) {
                    copied = DocumentTransfers.copy(input, output, expected,
                            Math.min(MAX_IMPORT_FILE_BYTES, MAX_IMPORT_BATCH_BYTES - batchBytes),
                            read -> !closed && folder.getUsableSpace() >= read + MIN_FREE_BYTES);
                }
                if (closed || target.length() != copied || !target.renameTo(new File(folder, "source.bin"))) {
                    throw new IOException("Cannot commit import");
                }
                JSONObject item = new JSONObject();
                item.put("import_id", id);
                item.put("name", displayName);
                item.put("size", copied);
                String mime = resolver.getType(uri);
                item.put("mime", mime == null ? "application/octet-stream" : mime);
                imported.put(item);
                batchBytes += copied;
            } catch (Exception error) {
                rejected++;
                if (created) deleteRecursively(folder);
            }
        }
        final int rejectedCount = rejected;
        activity.runOnUiThread(() -> {
            if (closed) return;
            String script = "window.batchConvOnNativeFilesImported && window.batchConvOnNativeFilesImported(" + imported.toString() + "," + rejectedCount + "," + JSONObject.quote(encoderPicker ? "encoder" : "converter") + ");";
            try {
                webView.evaluateJavascript(script, null);
            } finally {
                importInProgress = false;
            }
            if (rejectedCount > 0) showToast("Some selected files could not be imported.");
        });
    }

    private long querySize(Uri uri) {
        try (Cursor cursor = activity.getContentResolver().query(uri,
                new String[]{OpenableColumns.SIZE}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                int index = cursor.getColumnIndex(OpenableColumns.SIZE);
                if (index >= 0 && !cursor.isNull(index)) {
                    long size = cursor.getLong(index);
                    if (size >= 0) return size;
                }
            }
        } catch (Exception ignored) {
            // Some providers do not implement SIZE. The streaming quota still applies.
        }
        return -1;
    }

    private String queryDisplayName(Uri uri) {
        String name = null;
        try (Cursor cursor = activity.getContentResolver().query(uri,
                new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                int index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (index >= 0) name = cursor.getString(index);
            }
        } catch (Exception ignored) { }
        if (name == null || name.trim().isEmpty()) name = "Imported_File";
        name = name.replace('\\', '_').replace('/', '_').replace('\n', '_').replace('\r', '_');
        return shorten(name);
    }

    private void finishPickerCallback(Uri[] value) {
        ValueCallback<Uri[]> callback = pendingFileCallback;
        pendingFileCallback = null;
        pickerCode = -1;
        if (callback != null) activity.runOnUiThread(() -> callback.onReceiveValue(value));
    }

    private void deleteRecursively(File file) {
        if (file == null || !file.exists()) return;
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) for (File child : children) deleteRecursively(child);
        }
        try { file.delete(); } catch (Exception ignored) { }
    }

    @JavascriptInterface
    public void openColabNotebook() {
        activity.runOnUiThread(() -> {
            try {
                Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(COLAB_NOTEBOOK_URL));
                activity.startActivity(intent);
            } catch (Exception error) {
                showToast("No browser is available to open Google Colab.");
            }
        });
    }

    @JavascriptInterface
    public void saveTextFile(String filename, String mime, String content) {
        if (content == null || content.getBytes(StandardCharsets.UTF_8).length > MAX_TEXT_EXPORT_BYTES) {
            showToast("The exported text file is too large to save.");
            return;
        }
        String safeName = safeFilename(filename == null ? "BatchConv_Manifest.json" : filename);
        String safeMime = ("application/x-ipynb+json".equals(mime))
                ? "application/x-ipynb+json" : "application/json";
        enqueue(textRequest(safeName, safeMime, content, outcome -> {}));
    }

    private Request textRequest(String name, String mime, String content, DocumentTransfers.Completion done) {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
        return new Request(name, mime, output -> {
            output.write(bytes);
            return bytes.length;
        }, done);
    }

    /** Keep each pair independent from other requests already queued for the document picker. */
    private final class Handoff {
        int colabExportsPending;
        boolean manifestSaved;
        boolean notebookSaved;
        boolean cancelled = true;

        void complete(boolean manifest, Outcome outcome) {
            if (manifest) manifestSaved = outcome == Outcome.SAVED;
            else notebookSaved = outcome == Outcome.SAVED;
            cancelled &= outcome == Outcome.CANCELLED;
            if (--colabExportsPending == 0) notifyHandoff(manifestSaved, notebookSaved, cancelled);
        }
    }

    @JavascriptInterface
    public void saveColabHandoff(String manifestContent, String notebookContent) {
        if (manifestContent == null || notebookContent == null) {
            notifyHandoff(false, false, false);
            return;
        }
        enqueueHandoff(manifestContent, notebookContent);
    }

    @JavascriptInterface
    public void retryColabFile(boolean manifest, String content) {
        if (content == null) {
            notifyHandoff(false, false, false);
            return;
        }
        enqueueHandoff(manifest ? content : null, manifest ? null : content);
    }

    private void enqueueHandoff(String manifest, String notebook) {
        for (String text : new String[]{manifest, notebook}) {
            if (text != null && (text.isEmpty() || text.getBytes(StandardCharsets.UTF_8).length > MAX_TEXT_EXPORT_BYTES)) {
                notifyHandoff(false, false, false);
                showToast("The Colab handoff files are too large to save.");
                return;
            }
        }
        Handoff pair = new Handoff();
        pair.colabExportsPending = manifest != null && notebook != null ? 2 : 1;
        if (manifest != null) enqueue(textRequest("BatchConv_Encoder_Manifest.json", "application/json",
                manifest, outcome -> pair.complete(true, outcome)));
        if (notebook != null) enqueue(textRequest("BatchConv_Encoder.ipynb", "application/x-ipynb+json",
                notebook, outcome -> pair.complete(false, outcome)));
    }

    private void notifyHandoff(boolean manifest, boolean notebook, boolean cancelled) {
        activity.runOnUiThread(() -> {
            if (!closed) webView.evaluateJavascript("window.batchConvHandoffSaved && window.batchConvHandoffSaved("
                    + (manifest && notebook) + "," + manifest + "," + notebook + "," + cancelled + ")", null);
        });
    }

    @JavascriptInterface
    public void exportResult(String jobId, String filename, String mime) {
        if (jobId == null || !SAFE_ID.matcher(jobId).matches()) {
            showToast("Invalid conversion result.");
            return;
        }
        exportApiPath("/api/jobs/" + jobId + "/result", filename, mime);
    }

    @JavascriptInterface
    public void exportArchive(String archiveId, String filename) {
        if (archiveId == null || !SAFE_ID.matcher(archiveId).matches()) {
            showToast("Invalid archive.");
            return;
        }
        exportApiPath("/api/archives/" + archiveId + "/result", filename, "application/zip");
    }

    private void exportApiPath(String apiPath, String filename, String mime) {
        String safeName = safeFilename(filename);
        String safeMime = (mime == null || mime.trim().isEmpty()) ? "application/octet-stream" : mime;
        enqueue(new Request(safeName, safeMime, output -> copyFromApi(apiPath, output), outcome -> {}));
    }

    private void enqueue(Request request) {
        activity.runOnUiThread(() -> {
            if (closed) return;
            exports.add(request);
            launchNextExport();
        });
    }

    private void launchNextExport() {
        if (closed) return;
        Request request = exports.next();
        if (request == null) return;
        if (Build.VERSION.SDK_INT >= 29) {
            saveInBackground(exports.accept(request.code), null);
            return;
        }
        try {
            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType(request.mime);
            intent.putExtra(Intent.EXTRA_TITLE, request.filename);
            activity.startActivityForResult(intent, request.code);
        } catch (Exception error) {
            finishSave(request, Outcome.FAILED);
        }
    }

    private void saveInBackground(Request request, Uri destination) {
        exportWorker.execute(() -> {
            Outcome result;
            try {
                if (destination == null) {
                    saveToDownloads(request);
                } else {
                    // Never delete a URI supplied by the user, even if its provider fails.
                    request.writeAndClose(activity.getContentResolver().openOutputStream(destination, "w"));
                }
                result = Outcome.SAVED;
            } catch (Exception error) {
                result = Outcome.FAILED;
            }
            final Outcome outcome = result;
            activity.runOnUiThread(() -> finishSave(request, outcome));
        });
    }

    private void finishSave(Request request, Outcome outcome) {
        if (closed) return;
        try {
            exports.finish(request, outcome);
            if (outcome == Outcome.CANCELLED) showToast("Save cancelled.");
            else if (outcome == Outcome.FAILED) showToast(Build.VERSION.SDK_INT < 29
                    ? "Save failed. Check the destination for a partial file." : "Could not save the converted file.");
            else showToast(Build.VERSION.SDK_INT >= 29 ? "Saved to Downloads/BatchConv." : "File saved.");
        } finally {
            launchNextExport();
        }
    }

    private void saveToDownloads(Request request) throws Exception {
        ContentResolver resolver = activity.getContentResolver();
        ContentValues values = new ContentValues();
        values.put(MediaStore.MediaColumns.DISPLAY_NAME, request.filename);
        values.put(MediaStore.MediaColumns.MIME_TYPE, request.mime);
        values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/BatchConv");
        values.put(MediaStore.MediaColumns.IS_PENDING, 1);
        Uri created = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
        if (created == null) throw new IOException("Downloads provider did not create an item");
        boolean pending = true;
        try {
            long written = request.writeAndClose(resolver.openOutputStream(created, "w"));
            // MediaStore may not refresh its SIZE column until IS_PENDING is cleared.
            try (ParcelFileDescriptor file = resolver.openFileDescriptor(created, "r")) {
                if (file == null) throw new IOException("Missing pending download");
                long size = file.getStatSize();
                if (size >= 0 && size != written) throw new IOException("Incomplete pending download");
            }
            ContentValues published = new ContentValues();
            published.put(MediaStore.MediaColumns.IS_PENDING, 0);
            if (resolver.update(created, published, null, null) != 1) throw new IOException("Publish failed");
            pending = false;
            try (Cursor row = resolver.query(created, new String[]{OpenableColumns.DISPLAY_NAME,
                    OpenableColumns.SIZE, MediaStore.MediaColumns.IS_PENDING}, null, null, null);
                 InputStream input = resolver.openInputStream(created)) {
                if (row == null || !row.moveToFirst() || row.isNull(0) || row.getString(0).trim().isEmpty()
                        || row.isNull(1) || row.getLong(1) != written || row.isNull(2) || row.getInt(2) != 0
                        || input == null || input.read() == -1) throw new IOException("Unreadable export");
            }
        } catch (Exception error) {
            // A file already published may be in use. Never delete it on a failed read-back.
            if (!pending) throw error;
            try {
                if (resolver.delete(created, null, null) != 1) throw new IOException("Cleanup failed");
            } catch (Exception cleanup) {
                error.addSuppressed(cleanup);
                activity.getSharedPreferences("batchconv_pending_downloads", 0).edit()
                        .putLong(created.toString(), System.currentTimeMillis()).apply();
                showToast("Could not remove an incomplete download.");
            }
            throw error;
        }
    }

    private long copyFromApi(String apiPath, OutputStream output) throws Exception {
        if (apiPath == null || !(apiPath.startsWith("/api/jobs/") || apiPath.startsWith("/api/archives/"))
                || apiPath.contains("..") || apiPath.contains("\\")) {
            throw new SecurityException("Invalid local API path");
        }
        HttpURLConnection connection = (HttpURLConnection) new URL(baseUrl + apiPath).openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setRequestMethod("GET");
        connection.setConnectTimeout(10000);
        // Bound idle reads so a stalled provider or interrupted loopback server cannot hang export forever.
        connection.setReadTimeout(120000);
        connection.setRequestProperty("X-App-Token", token);
        connection.setRequestProperty("Origin", baseUrl);
        connection.setRequestProperty("Accept", "application/octet-stream, application/zip, */*");
        try {
            int status = connection.getResponseCode();
            if (status != 200) throw new IllegalStateException("Local result endpoint returned " + status);
            try (InputStream input = connection.getInputStream()) {
                long expected = connection.getContentLengthLong();
                if (expected <= 0) throw new IOException("Missing result size");
                return DocumentTransfers.copy(input, output, expected, expected, read -> true);
            }
        } finally {
            connection.disconnect();
        }
    }

    private String safeFilename(String filename) {
        if (filename == null) return "BatchConv_Result.bin";
        String safe = filename.replace('\\', '_').replace('/', '_').replace('\n', '_').replace('\r', '_');
        safe = safe.replaceAll("[^\\p{L}\\p{N}._() -]", "_").trim();
        if (safe.isEmpty() || safe.equals(".") || safe.equals("..")) return "BatchConv_Result.bin";
        return shorten(safe);
    }

    private String shorten(String name) {
        int dot=name.lastIndexOf('.');
        String suffix=dot>0 && name.length()-dot<=16 ? name.substring(dot) : "";
        String stem=name.substring(0,name.length()-suffix.length());
        if (stem.length()>160) stem=stem.substring(0,160);
        while (stem.getBytes(StandardCharsets.UTF_8).length>164)
            stem=stem.substring(0,stem.offsetByCodePoints(stem.length(),-1));
        if (stem.endsWith("\ud800") || (!stem.isEmpty() && Character.isHighSurrogate(stem.charAt(stem.length()-1))))
            stem=stem.substring(0,stem.length()-1);
        return stem+suffix;
    }

    private void showToast(String message) {
        if (closed) return;
        String text="en".equals(getPreference("lang")) ? message : russian(message);
        activity.runOnUiThread(() -> { if (!closed) Toast.makeText(activity, text, Toast.LENGTH_LONG).show(); });
    }
    private String russian(String message) {
        switch (message) {
            case "A file import is already in progress.": return "Дождись завершения импорта.";
            case "Could not save the converted file.": return "Не удалось сохранить файл.";
            case "File saved.": return "Файл сохранён.";
            case "Invalid archive.": return "Архив недоступен.";
            case "Invalid conversion result.": return "Результат недоступен.";
            case "No browser is available to open Google Colab.": return "Не найден браузер для Colab.";
            case "Save failed. Check the destination for a partial file.": return "Ошибка сохранения. Проверь, не остался ли неполный файл.";
            case "Could not remove an incomplete download.": return "Не удалось удалить неполный файл из загрузок.";
            case "Save cancelled.": return "Сохранение отменено.";
            case "Saved to Downloads/BatchConv.": return "Файл сохранён в Downloads/BatchConv.";
            case "Some selected files could not be imported.": return "Часть файлов не удалось импортировать.";
            case "The Colab handoff files are too large to save.": return "Превышен размер файла.";
            case "The exported text file is too large to save.": return "Превышен размер файла.";
            case "Unable to open the file picker.": return "Не удалось открыть выбор файлов.";
            default: return "Не удалось выполнить действие.";
        }
    }
}
