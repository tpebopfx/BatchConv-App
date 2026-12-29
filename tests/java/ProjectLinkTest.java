package org.batchconv.bridge;

public final class ProjectLinkTest {
    public static void main(String[] args) {
        for (ProjectLink link : new ProjectLink[]{ProjectLink.GITHUB, ProjectLink.TELEGRAM}) {
            assert ProjectLink.fromNavigation(link.url, true, false) == link;
            assert ProjectLink.fromNavigation(link.url, false, false) == null;
            assert ProjectLink.fromNavigation(link.url, true, true) == null;
            for (String changed : new String[]{
                    link.url + "/", link.url + "#extra", link.url + "?query", link.url + "/bad",
                    link.url.replace("https:", "http:"), link.url.replace("://", "://user@"),
                    link.url.replace("://", "://other.example/"), link.url.replace("://", "://www."),
                    link.url.replace(".com/", ".com:8443/").replace(".me/", ".me:8443/")}) {
                assert ProjectLink.fromNavigation(changed, true, false) == null;
            }
        }
        for (String bad : new String[]{null, "", "file:///test", "about:blank", "intent://test",
                "https://t.me/", "https://github.com/", ProjectLink.COLAB.url}) {
            assert ProjectLink.fromNavigation(bad, true, false) == null;
        }
        System.out.println("PASS JVM: exact project links, explicit gestures, no redirects or direct Colab");
    }
}
