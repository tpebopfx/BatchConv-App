package org.batchconv.bridge;

import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.view.WindowInsets;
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
        return !request.isForMainFrame() || handleUrl(request.getUrl().toString(), request.hasGesture() && !request.isRedirect());
    }

    @SuppressWarnings("deprecation")
    @Override
    public boolean shouldOverrideUrlLoading(WebView view, String url) {
        // A legacy callback cannot establish that the user selected a link.
        return handleUrl(url, false);
    }

    private boolean handleUrl(String value, boolean userSelected) {
        try {
            Uri uri = Uri.parse(value);
            String origin = uri.getScheme() + "://" + uri.getAuthority();
            if (localOrigin.equals(origin)) return !"/".equals(uri.getPath());

            if (userSelected && ("https://t.me/tpebopfx_live".equals(value)
                    || "https://github.com/tpebopfx/BatchConv-App".equals(value))) {
                Intent intent = new Intent(Intent.ACTION_VIEW, uri);
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                // External URLs are opened outside the privileged WebView origin.
                org.kivy.android.PythonActivity.mActivity.startActivity(intent);
            }
        } catch (Exception ignored) {
        }
        return true;
    }
}
