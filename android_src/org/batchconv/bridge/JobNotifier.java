package org.batchconv.bridge;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;

/** Called from the Python monitor thread, independent of the WebView lifecycle. */
public final class JobNotifier {
    private final Context context;
    private final Handler main = new Handler(Looper.getMainLooper());
    private static volatile String cancelledJob = "";

    public JobNotifier(Context context) {
        this.context = context.getApplicationContext();
    }

    public void present(String job, String module, String status, int percent,
                        boolean pause, boolean resume, boolean cancel) {
        main.post(() -> {
            SharedPreferences prefs = context.getSharedPreferences("batchconv", 0);
            ProcessingService.update(context, job, module, status, percent, pause, resume, cancel,
                    "en".equals(prefs.getString("lang", "ru")),
                    "light".equals(prefs.getString("theme", "dark")));
        });
    }

    public String takeAction(String job) {
        return ProcessingService.takeAction(job);
    }

    public void resumed() {
        main.post(ProcessingService::allowStart);
    }

    public void hide() {
        main.post(() -> ProcessingService.clear(context));
    }

    public void cancelSeries(String job) {
        cancelledJob = job;
    }

    static String cancelledJob() {
        return cancelledJob;
    }

    static void requestPermission(Activity activity) {
        if (activity.isFinishing() || activity.isDestroyed()) return;
        ProcessingService.allowStart();
        if (Build.VERSION.SDK_INT < 33 || activity.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                == PackageManager.PERMISSION_GRANTED) return;
        SharedPreferences prefs = activity.getSharedPreferences("batchconv", 0);
        if (prefs.getBoolean("notificationAsked", false)) return;
        try {
            activity.requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 6315);
            prefs.edit().putBoolean("notificationAsked", true).apply();
        } catch (RuntimeException ignored) {
            // A denied or unavailable prompt must not stop local processing.
        }
    }
}
