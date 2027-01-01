package org.batchconv.bridge;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

import android.app.*;
import android.content.*;
import android.os.*;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={24,28,33,35})
public class ProcessingTest {
    @Test public void permissionIsRequestedOnlyOnceAfterDenial() {
        Application app = RuntimeEnvironment.getApplication();
        String permission = android.Manifest.permission.POST_NOTIFICATIONS;
        shadowOf(app).denyPermissions(permission);
        Activity a = Robolectric.buildActivity(Activity.class).setup().get();
        JobNotifier.requestPermission(a);
        if (Build.VERSION.SDK_INT >= 33) {
            assertArrayEquals(new String[]{permission},shadowOf(a).getLastRequestedPermission().requestedPermissions);
        } else {
            assertNull(shadowOf(a).getLastRequestedPermission());
        }
        Activity b = Robolectric.buildActivity(Activity.class).setup().get();
        JobNotifier.requestPermission(b);
        assertNull(shadowOf(b).getLastRequestedPermission());
    }

    @Test public void completedBeforeServiceStart() {
        JobNotifier notifier = new JobNotifier(RuntimeEnvironment.getApplication());
        notifier.present("tiny","converter","processing",1,false,false,true);
        notifier.hide();
        shadowOf(Looper.getMainLooper()).idle();
        ProcessingService s = Robolectric.buildService(ProcessingService.class).create().get();
        assertEquals(Service.START_NOT_STICKY,s.onStartCommand(null,0,1));
        assertTrue(shadowOf(s).isStoppedBySelf());
        assertNull(shadowOf(s).getLastForegroundNotification());
        s.onDestroy();
    }

    @Test @Config(sdk=35) public void systemTimeoutReleasesCpuAndStopsService() {
        Application app = RuntimeEnvironment.getApplication();
        JobNotifier notifier = new JobNotifier(app);
        notifier.present("timed","encoder","processing",40,true,false,true);
        shadowOf(Looper.getMainLooper()).idle();
        Intent open = shadowOf(app).getNextStartedService();
        ProcessingService s = Robolectric.buildService(ProcessingService.class).create().get();
        s.onStartCommand(open,0,1);
        PowerManager.WakeLock wake = org.robolectric.shadows.ShadowPowerManager.getLatestWakeLock();
        assertTrue(wake.isHeld());
        s.onTimeout(1,8192);
        assertTrue(shadowOf(s).isStoppedBySelf());
        assertFalse(wake.isHeld());
        notifier.present("timed","encoder","processing",42,true,false,true);
        shadowOf(Looper.getMainLooper()).idle();
        assertNull(shadowOf(app).getNextStartedService());
        s.onDestroy();
        // No automatic restart in background. Only a foreground return makes
        // the process eligible again, including the next test in this VM.
        notifier.resumed();
        notifier.present("new","encoder","processing",0,false,false,true);
        shadowOf(Looper.getMainLooper()).idle();
        assertNotNull(shadowOf(app).getNextStartedService());
        notifier.hide();
        shadowOf(Looper.getMainLooper()).idle();
    }

    @Test public void foregroundAndCommands() {
        Application app = RuntimeEnvironment.getApplication();
        JobNotifier notifier = new JobNotifier(app);
        notifier.present("job1","encoder","processing",31,true,false,true);
        shadowOf(Looper.getMainLooper()).idle();
        Intent open = shadowOf(app).getNextStartedService();
        assertNotNull(open);
        ProcessingService s = Robolectric.buildService(ProcessingService.class).create().get();
        assertEquals(Service.START_NOT_STICKY,s.onStartCommand(open,0,1));
        Notification n = shadowOf(s).getLastForegroundNotification();
        PowerManager.WakeLock wake = org.robolectric.shadows.ShadowPowerManager.getLatestWakeLock();
        assertTrue(wake.isHeld());
        assertTrue(shadowOf(n.actions[0].actionIntent).isImmutable());
        assertTrue(shadowOf(n.actions[1].actionIntent).isImmutable());
        if (Build.VERSION.SDK_INT >= 29)
            assertEquals(Build.VERSION.SDK_INT >= 35 ? 8192 : 1,s.getForegroundServiceType());
        assertNotNull(n.contentIntent);
        assertTrue(shadowOf(n.contentIntent).isImmutable());
        Intent launch = shadowOf(n.contentIntent).getSavedIntent();
        assertEquals(app.getPackageName(),launch.getComponent().getPackageName());
        assertTrue((launch.getFlags() & Intent.FLAG_ACTIVITY_SINGLE_TOP) != 0);
        assertEquals("bc_status",app.getResources().getResourceEntryName(n.getSmallIcon().getResId()));
        assertEquals(31,n.extras.getInt(Notification.EXTRA_PROGRESS));
        assertEquals(100,n.extras.getInt(Notification.EXTRA_PROGRESS_MAX));
        assertEquals("Энкодер · 31%",n.extras.getString(Notification.EXTRA_TITLE));
        assertEquals(2,n.actions.length);
        assertEquals("Пауза",n.actions[0].title);
        Intent pause = shadowOf(n.actions[0].actionIntent).getSavedIntent();
        Intent oldCancel = shadowOf(n.actions[1].actionIntent).getSavedIntent();
        assertEquals(ProcessingService.class.getName(),pause.getComponent().getClassName());
        s.onStartCommand(pause,0,2);
        assertEquals("pause", notifier.takeAction("job1"));
        assertNull(notifier.takeAction("job1"));
        notifier.present("job1","encoder","paused",31,false,true,true);
        shadowOf(Looper.getMainLooper()).idle();
        n = shadowOf(s).getLastForegroundNotification();
        assertFalse(wake.isHeld());
        assertEquals("Пуск",n.actions[0].title);
        s.onStartCommand(shadowOf(n.actions[0].actionIntent).getSavedIntent(),0,3);
        assertEquals("resume",notifier.takeAction("job1"));
        app.getSharedPreferences("batchconv",0).edit().putString("lang","en").putString("theme","light").apply();
        notifier.present("job2","converter","processing",-1,false,false,true);
        shadowOf(Looper.getMainLooper()).idle();
        n = shadowOf(s).getLastForegroundNotification();
        assertTrue(wake.isHeld());
        assertEquals("Converter",n.extras.getString(Notification.EXTRA_TITLE));
        assertEquals(0xffdf3949,n.color);
        assertTrue(n.extras.getBoolean(Notification.EXTRA_PROGRESS_INDETERMINATE));
        assertEquals(1,n.actions.length);
        assertEquals("Cancel",n.actions[0].title);
        s.onStartCommand(oldCancel,0,4);
        assertNull(notifier.takeAction("job2"));
        s.onStartCommand(shadowOf(n.actions[0].actionIntent).getSavedIntent(),0,5);
        assertEquals("cancel",notifier.takeAction("job2"));
        notifier.hide();
        shadowOf(Looper.getMainLooper()).idle();
        assertTrue(shadowOf(s).isStoppedBySelf());
        assertTrue(shadowOf(s).isForegroundStopped());
        assertFalse(wake.isHeld());
        s.onDestroy();
    }
}
