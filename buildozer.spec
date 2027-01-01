[app]
title = BatchConv
package.name = batchconv
package.domain = org.batchconv
source.dir = .
source.include_exts = py,png,jpg,jpeg,webp,svg,html,css,js,json,ipynb,xml,txt
source.exclude_dirs = .git,.github,__pycache__,.pytest_cache,.ruff_cache,.buildozer,build,dist,tests,scripts,recipes,docs,reports,verified,.venv,venv,output,uploads,downloads,imports,TempUploads,Converted,logs,archives,results,work
version = 1.4.0
orientation = portrait
fullscreen = 0

# GPL diagnostic build, see LICENSES before distribution.
p4a.local_recipes = ./recipes
p4a.hook = ./scripts/android_gradle.py
android.skip_update = True
# CI sets APP_ANDROID_ANT_PATH to the verified system package. Leave empty for Buildozer defaults.
android.ant_path =
requirements = python3,kivy,flask,pillow,libwebp,pyjnius,ffmpeg

# Current Android baseline for new Play submissions. The effective targetSdk
# must still be verified from the generated APK manifest in CI.
android.api = 36
android.release_artifact = apk
android.minapi = 24
android.ndk = 28c
android.archs = arm64-v8a
android.permissions = INTERNET,POST_NOTIFICATIONS,FOREGROUND_SERVICE,FOREGROUND_SERVICE_DATA_SYNC,FOREGROUND_SERVICE_MEDIA_PROCESSING,WAKE_LOCK
p4a.extra_args = --extra-manifest-application-xml='<service android:name="org.batchconv.bridge.ProcessingService" android:exported="false" android:stopWithTask="true" android:foregroundServiceType="dataSync|mediaProcessing" />'
android.allow_backup = False
android.accept_sdk_license = True
android.add_src = android_src
android.add_resources = android_res
android.extra_manifest_application_arguments = android/manifest_application_arguments.xml
android.enable_androidx = True

# Pin the p4a source tree used for this build. Its current recommendation is NDK 28c.
p4a.branch = develop
p4a.commit = bb42398b3eb7cf4d8c156b0612d98dd46e76e43b

icon.filename = ui/assets/icon.png
presplash.filename = ui/assets/icon.png
android.presplash_color = #0b0b0f

[buildozer]
log_level = 2
warn_on_root = 1
