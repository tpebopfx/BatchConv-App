package org.batchconv.bridge;

import android.app.Activity;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;
import org.kivy.android.PythonActivity;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.ArrayDeque;
import java.util.List;
import java.util.Queue;
import java.util.UUID;
import java.util.regex.Pattern;

/** Native SAF import and streaming Downloads export bridge for the trusted local WebView. */
public final class BatchConvBridge extends WebChromeClient implements PythonActivity.ActivityResultListener {
    private static final int REQUEST_PICK_FILES = 51001;
    private static final int REQUEST_CREATE_DOCUMENT = 51002;
    private static final int REQUEST_CREATE_TEXT_DOCUMENT = 51003;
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
    private final Queue<PendingExport> exports = new ArrayDeque<>();

    @JavascriptInterface public String getPreference(String key) {
        if (closed || !("lang".equals(key) || "theme".equals(key))) return "";
        return activity.getSharedPreferences("batchconv",0).getString(key, "");
    }

    @JavascriptInterface public void setPreference(String key, String value) {
        if (!closed && (("lang".equals(key) && ("ru".equals(value) || "en".equals(value)))
            || ("theme".equals(key) && ("light".equals(value) || "dark".equals(value))))) {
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
        textExportQueue.clear();
        pendingExport=null;
        pendingTextExport=null;
    }

    private PendingExport pendingExport;
    private PendingTextExport pendingTextExport;
    private final Queue<PendingTextExport> textExportQueue = new ArrayDeque<>();
    private boolean textExportPickerOpen;
    private boolean openColabAfterTextExports;
    private int colabExportsPending;
    private boolean colabExportsSuccessful;

    private static final class PendingTextExport {
        final String filename;
        final String mime;
        final String content;
        PendingTextExport(String filename, String mime, String content) {
            this.filename = filename;
            this.mime = mime;
            this.content = content;
        }
    }

    private static final class PendingExport {
        final String apiPath;
        final String filename;
        final String mime;
        PendingExport(String apiPath, String filename, String mime) {
            this.apiPath = apiPath;
            this.filename = filename;
            this.mime = mime;
        }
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
            activity.startActivityForResult(intent, REQUEST_PICK_FILES);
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
        if (requestCode == REQUEST_PICK_FILES) {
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
        if (requestCode == REQUEST_CREATE_TEXT_DOCUMENT) {
            PendingTextExport export = pendingTextExport;
            pendingTextExport = null;
            textExportPickerOpen = false;
            if (export != null) {
                if (resultCode != Activity.RESULT_OK || data == null || data.getData() == null) {
                    showToast("Text file save cancelled.");
                    completeColabTextExport(false);
                } else {
                    Uri destination = data.getData();
                    new Thread(() -> {
                        boolean saved = writeTextToUri(export, destination);
                        if (openColabAfterTextExports) {
                            activity.runOnUiThread(() -> completeColabTextExport(saved));
                        }
                    }, "batchconv-save-text").start();
                }
            }
            launchNextTextExportPicker();
            return;
        }
        if (requestCode == REQUEST_CREATE_DOCUMENT) {
            PendingExport export = pendingExport;
            pendingExport = null;
            launchExport();
            if (export == null) return;
            if (resultCode != Activity.RESULT_OK || data == null || data.getData() == null) {
                showToast("Save cancelled.");
                return;
            }
            final Uri destination = data.getData();
            new Thread(() -> copyApiResultToUri(export.apiPath, destination), "batchconv-save-document").start();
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
            long copied = 0;
            try {
                if (!"content".equalsIgnoreCase(uri.getScheme())) throw new SecurityException("Only content URIs are accepted");
                String displayName=queryDisplayName(uri);
                if (!folder.mkdirs()) throw new IllegalStateException("Cannot create import folder");
                try (InputStream input = resolver.openInputStream(uri);
                     FileOutputStream output = new FileOutputStream(target, false)) {
                    if (input == null) throw new IllegalStateException("Provider returned no stream");
                    byte[] buffer = new byte[64 * 1024];
                    int read;
                    while ((read = input.read(buffer)) != -1) {
                        copied += read;
                        if (copied > MAX_IMPORT_FILE_BYTES || batchBytes + copied > MAX_IMPORT_BATCH_BYTES) {
                            throw new IllegalArgumentException("Import size limit exceeded");
                        }
                        if (target.getParentFile().getUsableSpace() < read + MIN_FREE_BYTES) {
                            throw new IllegalStateException("Insufficient private storage");
                        }
                        output.write(buffer, 0, read);
                    }
                    output.flush();
                }
                if (closed || copied <= 0 || !target.renameTo(new File(folder, "source.bin"))) throw new IllegalArgumentException("Empty file");
                batchBytes += copied;
                JSONObject item = new JSONObject();
                item.put("import_id", id);
                item.put("name", displayName);
                item.put("size", copied);
                item.put("mime", resolver.getType(uri) == null ? "application/octet-stream" : resolver.getType(uri));
                imported.put(item);
            } catch (Exception error) {
                rejected++;
                deleteRecursively(folder);
            }
        }
        final int rejectedCount = rejected;
        activity.runOnUiThread(() -> {
            if (closed) return;
            String script = "window.batchConvOnNativeFilesImported && window.batchConvOnNativeFilesImported(" + imported.toString() + "," + rejectedCount + "," + JSONObject.quote(encoderPicker ? "encoder" : "converter") + ");";
            webView.evaluateJavascript(script, null);
            importInProgress = false;
            if (rejectedCount > 0) showToast("Some selected files could not be imported.");
        });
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
        PendingTextExport export = new PendingTextExport(safeName, safeMime, content);
        if (Build.VERSION.SDK_INT >= 29) {
            new Thread(() -> writeTextToDownloads(export), "batchconv-save-text-downloads").start();
        } else {
            activity.runOnUiThread(() -> {
                textExportQueue.add(export);
                launchNextTextExportPicker();
            });
        }
    }

    /** Serialize ACTION_CREATE_DOCUMENT dialogs on older Android versions. */
    private void launchNextTextExportPicker() {
        if (textExportPickerOpen || pendingTextExport != null) return;
        PendingTextExport next = textExportQueue.poll();
        if (next == null) return;
        textExportPickerOpen = true;
        pendingTextExport = next;
        try {
            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType(next.mime);
            intent.putExtra(Intent.EXTRA_TITLE, next.filename);
            activity.startActivityForResult(intent, REQUEST_CREATE_TEXT_DOCUMENT);
        } catch (Exception error) {
            pendingTextExport = null;
            textExportPickerOpen = false;
            showToast("Unable to open the save dialog.");
            if (openColabAfterTextExports) completeColabTextExport(false);
            launchNextTextExportPicker();
        }
    }

    private boolean writeTextToDownloads(PendingTextExport export) {
        Uri outputUri = null;
        try {
            ContentResolver resolver = activity.getContentResolver();
            ContentValues values = new ContentValues();
            values.put(MediaStore.MediaColumns.DISPLAY_NAME, export.filename);
            values.put(MediaStore.MediaColumns.MIME_TYPE, export.mime);
            values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/BatchConv");
            values.put(MediaStore.MediaColumns.IS_PENDING, 1);
            outputUri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
            if (outputUri == null) throw new IllegalStateException("Downloads provider did not create an item");
            try (OutputStream output = resolver.openOutputStream(outputUri, "w")) {
                if (output == null) throw new IllegalStateException("Cannot open exported text output stream");
                output.write(export.content.getBytes(StandardCharsets.UTF_8));
                output.flush();
            }
            ContentValues published = new ContentValues();
            published.put(MediaStore.MediaColumns.IS_PENDING, 0);
            if (resolver.update(outputUri, published, null, null)!=1) throw new java.io.IOException("Publish failed");
            showToast("File saved to Downloads/BatchConv.");
            return true;
        } catch (Exception error) {
            if (outputUri != null) {
                try { activity.getContentResolver().delete(outputUri, null, null); } catch (Exception ignored) { }
            }
            showToast("Could not save the exported text file.");
            return false;
        }
    }

    @JavascriptInterface
    public void saveColabHandoff(String manifestContent, String notebookContent) {
        if (manifestContent == null || notebookContent == null
                || manifestContent.getBytes(StandardCharsets.UTF_8).length > MAX_TEXT_EXPORT_BYTES
                || notebookContent.getBytes(StandardCharsets.UTF_8).length > MAX_TEXT_EXPORT_BYTES) {
            notifyHandoff(false);
            showToast("The Colab handoff files are too large to save.");
            return;
        }
        PendingTextExport manifest = new PendingTextExport(
                "BatchConv_Encoder_Manifest.json", "application/json", manifestContent);
        PendingTextExport notebook = new PendingTextExport(
                "BatchConv_Encoder.ipynb", "application/x-ipynb+json", notebookContent);
        if (Build.VERSION.SDK_INT >= 29) {
            new Thread(() -> {
                boolean manifestSaved = writeTextToDownloads(manifest);
                boolean notebookSaved = writeTextToDownloads(notebook);
                notifyHandoff(manifestSaved && notebookSaved);
            }, "batchconv-save-colab-handoff").start();
        } else {
            activity.runOnUiThread(() -> {
                openColabAfterTextExports = true;
                colabExportsPending = 2;
                colabExportsSuccessful = true;
                textExportQueue.add(manifest);
                textExportQueue.add(notebook);
                launchNextTextExportPicker();
            });
        }
    }

    private void notifyHandoff(boolean success) {
        activity.runOnUiThread(() -> {
            if (!closed) webView.evaluateJavascript("window.batchConvHandoffSaved && window.batchConvHandoffSaved("+success+")",null);
        });
    }

    private void completeColabTextExport(boolean success) {
        if (!openColabAfterTextExports || colabExportsPending <= 0) return;
        colabExportsSuccessful = colabExportsSuccessful && success;
        colabExportsPending--;
        if (colabExportsPending == 0) {
            openColabAfterTextExports = false;
            notifyHandoff(colabExportsSuccessful);
        }
    }

    private boolean writeTextToUri(PendingTextExport export, Uri destination) {
        try (OutputStream output = activity.getContentResolver().openOutputStream(destination, "w")) {
            if (output == null) throw new IllegalStateException("Cannot open selected text-file destination");
            output.write(export.content.getBytes(StandardCharsets.UTF_8));
            output.flush();
            showToast("File saved.");
            return true;
        } catch (Exception error) {
            showToast("Could not save the exported text file.");
            return false;
        }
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
        if (Build.VERSION.SDK_INT >= 29) {
            new Thread(() -> exportToDownloads(apiPath, safeName, safeMime), "batchconv-save-downloads").start();
        } else {
            activity.runOnUiThread(() -> {
                exports.add(new PendingExport(apiPath,safeName,safeMime));
                launchExport();
            });
        }
    }

    private void launchExport() {
        if (closed || pendingExport!=null || exports.isEmpty()) return;
        pendingExport=exports.poll();
        try {
            Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType(pendingExport.mime);
            intent.putExtra(Intent.EXTRA_TITLE,pendingExport.filename);
            activity.startActivityForResult(intent,REQUEST_CREATE_DOCUMENT);
        } catch (Exception error) {
            pendingExport=null;
            showToast("Unable to open the save dialog.");
            launchExport();
        }
    }

    private void exportToDownloads(String apiPath, String filename, String mime) {
        Uri outputUri = null;
        try {
            ContentResolver resolver = activity.getContentResolver();
            ContentValues values = new ContentValues();
            values.put(MediaStore.MediaColumns.DISPLAY_NAME, filename);
            values.put(MediaStore.MediaColumns.MIME_TYPE, mime);
            values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/BatchConv");
            values.put(MediaStore.MediaColumns.IS_PENDING, 1);
            outputUri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
            if (outputUri == null) throw new IllegalStateException("Downloads provider did not create an item");
            try (OutputStream output = resolver.openOutputStream(outputUri, "w")) {
                if (output == null) throw new IllegalStateException("Cannot open Downloads output stream");
                copyFromApi(apiPath, output);
            }
            ContentValues published = new ContentValues();
            published.put(MediaStore.MediaColumns.IS_PENDING, 0);
            if (resolver.update(outputUri, published, null, null)!=1) throw new java.io.IOException("Publish failed");
            showToast("Saved to Downloads/BatchConv.");
        } catch (Exception error) {
            if (outputUri != null) {
                try { activity.getContentResolver().delete(outputUri, null, null); } catch (Exception ignored) { }
            }
            showToast("Could not save the converted file.");
        }
    }

    private void copyApiResultToUri(String apiPath, Uri destination) {
        try (OutputStream output = activity.getContentResolver().openOutputStream(destination, "w")) {
            if (output == null) throw new IllegalStateException("Cannot open selected destination");
            copyFromApi(apiPath, output);
            showToast("File saved.");
        } catch (Exception error) {
            showToast("Could not save the converted file.");
        }
    }

    private void copyFromApi(String apiPath, OutputStream output) throws Exception {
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
                byte[] buffer = new byte[64 * 1024];
                int read;
                long expected=connection.getContentLengthLong(), actual=0;
                while ((read = input.read(buffer)) != -1) {
                    output.write(buffer, 0, read);
                    actual+=read;
                }
                if(actual<=0 || actual!=expected) throw new java.io.IOException("Incomplete export");
                output.flush();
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
            case "Could not save the exported text file.": return "Не удалось сохранить файл.";
            case "File saved to Downloads/BatchConv.": return "Файл сохранён в Downloads/BatchConv.";
            case "File saved.": return "Файл сохранён.";
            case "Invalid archive.": return "Архив недоступен.";
            case "Invalid conversion result.": return "Результат недоступен.";
            case "No browser is available to open Google Colab.": return "Не найден браузер для Colab.";
            case "Save cancelled.": return "Сохранение отменено.";
            case "Saved to Downloads/BatchConv.": return "Файл сохранён в Downloads/BatchConv.";
            case "Some selected files could not be imported.": return "Часть файлов не удалось импортировать.";
            case "Text file save cancelled.": return "Сохранение отменено.";
            case "The Colab handoff files are too large to save.": return "Превышен размер файла.";
            case "The exported text file is too large to save.": return "Превышен размер файла.";
            case "Unable to open the file picker.": return "Не удалось открыть выбор файлов.";
            case "Unable to open the save dialog.": return "Не удалось открыть окно сохранения.";
            default: return "Не удалось выполнить действие.";
        }
    }
}
