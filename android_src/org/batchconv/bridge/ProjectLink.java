package org.batchconv.bridge;

/** The only external destinations. Never pass the incoming WebView URL or a session token to an intent. */
enum ProjectLink {
    GITHUB("https://github.com/tpebopfx/BatchConv-App"),
    TELEGRAM("https://t.me/tpebopfx_live"),
    COLAB("https://colab.research.google.com/#create=true");

    final String url;

    ProjectLink(String url) { this.url = url; }

    static ProjectLink fromNavigation(String value, boolean hasGesture, boolean redirect) {
        if (!hasGesture || redirect) return null;
        // Colab requires the dedicated confirmation and bridge call.
        if (GITHUB.url.equals(value)) return GITHUB;
        if (TELEGRAM.url.equals(value)) return TELEGRAM;
        return null;
    }
}
