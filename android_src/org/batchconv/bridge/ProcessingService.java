package org.batchconv.bridge;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.util.Log;

/** Same process as PythonActivity. The worker and its commands stay in JobManager. */
public final class ProcessingService extends Service {
    private static final String CHANNEL = "batchconv.processing";
    private static final int ID = 3051;
    // Lifecycle and rendering run on the main looper. Only takeAction crosses threads.
    private static ProcessingService running;
    private static JobNotice current;
    private static boolean starting, blocked;
    private static String pendingJob, pendingAction;
    private PowerManager.WakeLock wake;
    private Boolean channelEnglish;

    static void allowStart() {
        blocked = false;
    }

    static void update(Context context, String job, String module, String status, int percent,
                       boolean pause, boolean resume, boolean cancel, boolean english, boolean light) {
        if (blocked) return;
        JobNotice old = current;
        current = new JobNotice(old, job, module, status, percent, pause, resume, cancel, english, light);
        if (running != null) {
            running.show(!current.sameDisplay(old));
        } else if (!starting) {
            starting = true;
            Intent intent = new Intent(context, ProcessingService.class);
            try {
                if (Build.VERSION.SDK_INT >= 26) context.startForegroundService(intent);
                else context.startService(intent);
            } catch (RuntimeException denied) {
                // Android may have revoked foreground eligibility during admission.
                starting = false;
                blocked = true;
                Log.w("BatchConv", "Android declined foreground processing");
            }
        }
    }

    static void clear(Context context) {
        current = null;
        synchronized (ProcessingService.class) {
            pendingJob = pendingAction = null;
        }
        if (running != null) running.finish();
        else if (starting) {
            starting = false;
            context.stopService(new Intent(context, ProcessingService.class));
        }
    }

    static synchronized String takeAction(String job) {
        String action = job.equals(pendingJob) ? pendingAction : null;
        pendingJob = pendingAction = null;
        return action;
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        starting = false;
        if (current == null || blocked) {
            stopSelf(startId);
            return START_NOT_STICKY;
        }
        running = this;
        String command = current.command(intent == null ? null : intent.getAction());
        if (command != null) {
            synchronized (ProcessingService.class) {
                if (!current.job.equals(pendingJob) || !"cancel".equals(pendingAction)) {
                    pendingJob = current.job;
                    pendingAction = command;
                }
            }
        }
        show(true);
        return START_NOT_STICKY;
    }

    @Override public IBinder onBind(Intent intent) { return null; }

    private void show(boolean changed) {
        try {
            if (changed) {
                Notification notice = buildNotice(current);
                if (Build.VERSION.SDK_INT >= 35) {
                    startForeground(ID, notice, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROCESSING);
                } else if (Build.VERSION.SDK_INT >= 29) {
                    startForeground(ID, notice, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
                } else {
                    startForeground(ID, notice);
                }
            }
            if ("processing".equals(current.status)) {
                if (wake == null) {
                    wake = getSystemService(PowerManager.class).newWakeLock(
                            PowerManager.PARTIAL_WAKE_LOCK, "BatchConv:processing");
                    wake.setReferenceCounted(false);
                }
                if (!wake.isHeld()) wake.acquire(10 * 60 * 1000L);
            } else {
                releaseWake();
            }
        } catch (RuntimeException failure) {
            Log.w("BatchConv", "Foreground notification unavailable");
            blocked = true;
            finish();
        }
    }

    private Notification buildNotice(JobNotice n) {
        Notification.Builder builder;
        if (Build.VERSION.SDK_INT >= 26) {
            if (channelEnglish == null || channelEnglish != n.english) {
                NotificationChannel channel = new NotificationChannel(CHANNEL,
                        n.english ? "File processing" : "Обработка файлов", NotificationManager.IMPORTANCE_LOW);
                channel.setShowBadge(false);
                getSystemService(NotificationManager.class).createNotificationChannel(channel);
                channelEnglish = n.english;
            }
            builder = new Notification.Builder(this, CHANNEL);
        } else {
            builder = new Notification.Builder(this).setPriority(Notification.PRIORITY_LOW);
        }
        if (Build.VERSION.SDK_INT >= 31)
            builder.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        int icon = getResources().getIdentifier("bc_status", "drawable", getPackageName());
        builder.setSmallIcon(icon != 0 ? icon : android.R.drawable.stat_sys_upload)
                .setContentTitle(n.title()).setContentText(n.detail())
                .setColor(n.light ? 0xffdf3949 : 0xfff04d59)
                .setCategory(Notification.CATEGORY_PROGRESS)
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false)
                .setProgress(100, Math.max(0, n.percent), n.percent < 0);
        Intent launch = getPackageManager().getLaunchIntentForPackage(getPackageName());
        if (launch != null) {
            launch.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            builder.setContentIntent(PendingIntent.getActivity(this, 0, launch, PendingIntent.FLAG_IMMUTABLE));
        }
        if (n.pause) add(builder, n, "pause", android.R.drawable.ic_media_pause);
        if (n.resume) add(builder, n, "resume", android.R.drawable.ic_media_play);
        if (n.cancel) add(builder, n, "cancel", android.R.drawable.ic_menu_close_clear_cancel);
        return builder.build();
    }

    private void add(Notification.Builder builder, JobNotice n, String action, int icon) {
        Intent command = new Intent(this, ProcessingService.class).setAction(n.action(action));
        PendingIntent button = PendingIntent.getService(this, 0, command, PendingIntent.FLAG_IMMUTABLE);
        builder.addAction(new Notification.Action.Builder(icon, n.label(action), button).build());
    }

    private void releaseWake() {
        if (wake != null && wake.isHeld()) wake.release();
    }

    private void finish() {
        running = null;
        releaseWake();
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    @Override public void onTimeout(int startId, int type) {
        blocked = true;
        finish();
    }

    @Override public void onDestroy() {
        if (running == this) running = null;
        releaseWake();
        super.onDestroy();
    }
}
