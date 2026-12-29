package org.batchconv.bridge;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import android.widget.Toast;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Restricts WebView navigation to the app's loopback origin. */
public final class BatchConvWebViewClient extends WebViewClient {
    private final String localOrigin;
    private volatile boolean failed;
    public boolean hasFailed() { return failed; }

    @Override public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail) {
        failed=true;
        return true;
    }

    @Override public void onReceivedError(WebView view, WebResourceRequest request, android.webkit.WebResourceError error) {
        if (request.isForMainFrame()) failed=true;
    }

    @Override public android.webkit.WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
        Uri uri=request.getUrl();
        if (localOrigin.equals(uri.getScheme()+"://"+uri.getAuthority())) return null;
        return new android.webkit.WebResourceResponse("text/plain","UTF-8",new java.io.ByteArrayInputStream(new byte[0]));
    }

    public BatchConvWebViewClient(String localOrigin) {
        this.localOrigin = localOrigin;
    }

    /** Keep fixed UI controls clear of system bars under Android 15/16 edge-to-edge. */
    @SuppressWarnings("deprecation")
    public static void installSystemBarInsets(WebView webView) {
        if (Build.VERSION.SDK_INT < 35) return;
        webView.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(view.getPaddingLeft(), insets.getSystemWindowInsetTop(),
                    view.getPaddingRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        webView.requestApplyInsets();
    }

    @Override
    public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
        return !request.isForMainFrame() || handleUrl(request.getUrl().toString(),
                request.hasGesture(), request.isRedirect());
    }

    @SuppressWarnings("deprecation")
    @Override
    public boolean shouldOverrideUrlLoading(WebView view, String url) {
        // A legacy callback cannot establish that the user selected a link.
        return handleUrl(url, false, false);
    }

    private boolean handleUrl(String value, boolean gesture, boolean redirect) {
        try {
            Uri uri = Uri.parse(value);
            String origin = uri.getScheme() + "://" + uri.getAuthority();
            if (localOrigin.equals(origin)) return !"/".equals(uri.getPath());

            ProjectLink destination = ProjectLink.fromNavigation(value, gesture, redirect);
            if (destination != null) openExternal(org.kivy.android.PythonActivity.mActivity, destination);
        } catch (Exception ignored) {
        }
        return true;
    }

    static void openExternal(Activity activity, ProjectLink link) {
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return;
        try {
            activity.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(link.url)));
        } catch (ActivityNotFoundException | SecurityException unavailable) {
            offerCopy(activity, link.url);
        }
    }

    private static void offerCopy(Activity activity, String url) {
        SharedPreferences prefs = activity.getSharedPreferences("batchconv", Context.MODE_PRIVATE);
        boolean en = "en".equals(prefs.getString("lang", "ru"));
        boolean light = "light".equals(prefs.getString("theme", "dark"));
        int theme = light ? android.R.style.Theme_Material_Light_Dialog_Alert
                          : android.R.style.Theme_Material_Dialog_Alert;
        AlertDialog dialog = new AlertDialog.Builder(activity, theme)
            .setTitle(en ? "Cannot open link" : "Не удалось открыть ссылку")
            .setMessage(url)
            .setPositiveButton(en ? "Copy address" : "Скопировать адрес", (d, which) -> {
                ClipboardManager clipboard = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
                try {
                    if (clipboard == null) throw new IllegalStateException();
                    clipboard.setPrimaryClip(ClipData.newPlainText("BatchConv", url));
                    if (Build.VERSION.SDK_INT < 33) {
                        Toast.makeText(activity, en ? "Address copied" : "Адрес скопирован", Toast.LENGTH_SHORT).show();
                    }
                } catch (SecurityException | IllegalStateException error) {
                    Toast.makeText(activity, en ? "Cannot copy address" : "Не удалось скопировать адрес",
                        Toast.LENGTH_SHORT).show();
                }
            })
            .setNegativeButton(en ? "Close" : "Закрыть", null)
            .show();
        int accent = light ? 0xffdf3949 : 0xffff7880;
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setTextColor(accent);
        dialog.getButton(AlertDialog.BUTTON_NEGATIVE).setTextColor(accent);
    }
}
