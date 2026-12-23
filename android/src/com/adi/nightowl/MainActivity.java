package com.adi.nightowl;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.res.Configuration;
import android.os.Bundle;
import android.speech.RecognizerIntent;
import android.speech.tts.TextToSpeech;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.net.Uri;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import java.util.ArrayList;
import java.util.Locale;
import org.json.JSONObject;

/** Shows the bundled dashboard and gives it voice input, read-aloud, sharing and dark mode. No internet permission. */
public class MainActivity extends Activity {
    private static final int VOICE = 1, FILE = 2;
    private ValueCallback<Uri[]> picked;
    private WebView web;
    private TextToSpeech tts;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(0xFF15113A);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.addJavascriptInterface(new Bridge(), "Native");
        final String tab = getIntent().getStringExtra("tab");
        web.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView v, String url) { if (tab != null) js("openTab", tab); }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (picked != null) picked.onReceiveValue(null);
                picked = cb;
                // Phones label CSV files differently, so allow every type; app.js checks the columns.
                Intent i = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                try { startActivityForResult(i, FILE); } catch (ActivityNotFoundException e) { picked = null; toast("No file app found on this phone."); return false; }
                return true;
            }
        });
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
    }

    private void js(String fn, String arg) { web.evaluateJavascript(fn + "(" + JSONObject.quote(arg) + ")", null); }

    private boolean dark() {
        return (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
    }

    /** Called from app.js. These run on a background thread, so UI work is posted. */
    private class Bridge {
        @JavascriptInterface public boolean isDark() { return dark(); }

        @JavascriptInterface public void setDark(final boolean on) {
            runOnUiThread(() -> {
                getWindow().setNavigationBarColor(on ? 0xFF1B1830 : 0xFFFFFFFF);
                View d = getWindow().getDecorView();
                int light = View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR, f = d.getSystemUiVisibility();
                d.setSystemUiVisibility(on ? f & ~light : f | light);
            });
        }

        @JavascriptInterface public void share(final String text) {
            runOnUiThread(() -> startActivity(Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), "Share")));
        }

        @JavascriptInterface public void listen() {
            runOnUiThread(() -> {
                Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en-IN").putExtra(RecognizerIntent.EXTRA_PROMPT, "Ask about the orders");
                try { startActivityForResult(i, VOICE); } catch (ActivityNotFoundException e) { toast("This phone has no voice typing. Type your question instead."); }
            });
        }

        @JavascriptInterface public void speak(final String text) {
            runOnUiThread(() -> {
                if (tts != null) { tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "a"); return; }
                tts = new TextToSpeech(MainActivity.this, status -> {
                    if (status != TextToSpeech.SUCCESS) { toast("Read aloud isn't available on this phone."); tts = null; return; }
                    tts.setLanguage(new Locale("en", "IN"));
                    tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "a");
                });
            });
        }
    }

    private void toast(String t) { Toast.makeText(this, t, Toast.LENGTH_LONG).show(); }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (code == FILE && picked != null) {
            picked.onReceiveValue(result == RESULT_OK && data != null && data.getData() != null ? new Uri[] { data.getData() } : null);
            picked = null;
            return;
        }
        if (code != VOICE || result != RESULT_OK || data == null) return;
        ArrayList<String> said = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
        if (said != null && !said.isEmpty()) js("heard", said.get(0));
    }

    @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); js("themeChanged", ""); }

    @Override protected void onPause() { if (tts != null) tts.stop(); super.onPause(); }

    @Override protected void onDestroy() { if (tts != null) tts.shutdown(); super.onDestroy(); }

    @Override public void onBackPressed() {
        web.evaluateJavascript("window.goBack ? goBack() : false", handled -> { if (!"true".equals(handled)) finish(); });
    }
}
