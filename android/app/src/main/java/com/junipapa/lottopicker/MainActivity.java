package com.junipapa.lottopicker;

import android.content.res.Configuration;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.WebView;

import androidx.activity.OnBackPressedCallback;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsControllerCompat;

import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeActivity;

/**
 * 「Seven Orbit」 Android 래퍼 Activity.
 *
 * Android 15(API 35) 이상 + targetSdk 36 은 edge-to-edge 가 강제되어 WebView 가 상태 표시줄 /
 * 내비게이션 바 뒤로 그려진다. Capacitor 8 에 내장된 SystemBars 플러그인(capacitor.config.json 의
 * plugins.SystemBars)이 시스템 바 인셋을 WebView 패딩/CSS 변수(--safe-area-inset-*)로 전달하고,
 * 웹 페이지(index.html)는 그 값을 사용해 .wrap 상단 패딩과 상태 표시줄 배경(.status-backdrop)을
 * 그린다.
 *
 * 여기서는 그 플러그인이 동작할 수 있도록 edge-to-edge 를 명시적으로 켜고, 상태 표시줄 아이콘을
 * 항상 밝게(다크 배경 위 흰 아이콘) 두며, 시스템 바 뒤로 비치는 기본 배경을 #0F1115 로 맞춘다.
 * (SystemBars 가 decor view 에 자체 OnApplyWindowInsetsListener 를 설치하므로, 여기서 별도의
 *  WindowInsets 리스너를 중복 등록하지 않는다.)
 */
public class MainActivity extends BridgeActivity {

    private static final int APP_BACKGROUND = Color.parseColor("#0F1115");

    /**
     * 하드웨어/제스처 뒤로가기 처리.
     *
     * 페이지(index.html)는 모달(생성 기준·역대 당첨자·개발 의도·홈 화면에 추가)을 열 때
     * 히스토리 엔트리를 하나 쌓아 두고, window.__sevenOrbitCloseModalIfOpen() 으로 열린 모달을
     * 닫으면서 그 엔트리를 되돌린다.
     *  - 모달이 열려 있으면(JS 가 true 반환): 이 콜백이 뒤로가기를 소비해 모달만 닫고 앱은 유지.
     *  - 열린 모달이 없으면(false): 콜백을 잠시 끄고 기본 뒤로가기로 넘겨 앱을 정상 종료.
     */
    private boolean backHandling = false;

    private final OnBackPressedCallback backCallback = new OnBackPressedCallback(true) {
        @Override
        public void handleOnBackPressed() {
            if (backHandling) return;
            WebView webView = currentWebView();
            if (webView == null) {
                dispatchDefaultBack();
                return;
            }
            backHandling = true;
            webView.evaluateJavascript(
                    "(function(){try{return window.__sevenOrbitCloseModalIfOpen ? window.__sevenOrbitCloseModalIfOpen() === true : false;}catch(e){return false;}})()",
                    value -> {
                        backHandling = false;
                        if (!"true".equals(value)) {
                            dispatchDefaultBack();
                        }
                    });
        }
    };

    private WebView currentWebView() {
        Bridge bridge = getBridge();
        return bridge != null ? bridge.getWebView() : null;
    }

    /** 이 콜백을 끄고 기본 뒤로가기(액티비티 종료)로 넘긴다. 앱이 계속 살아 있으면 다시 켠다. */
    private void dispatchDefaultBack() {
        backCallback.setEnabled(false);
        getOnBackPressedDispatcher().onBackPressed();
        backCallback.setEnabled(true);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        // Java 로 직접 만든 Capacitor 플러그인(위젯·리마인더 다리)을 등록한다.
        // BridgeActivity.load() 가 super.onCreate 에서 불리므로 그 전에 등록해야 한다.
        registerPlugin(SevenOrbitNativePlugin.class);
        super.onCreate(savedInstanceState);

        // 뒤로가기(버튼/제스처)를 OnBackPressedDispatcher 로 받아, 모달이 열려 있으면 모달만 닫는다.
        // (androidx.activity 1.11.0 은 targetSdk 36 의 predictive back 과도 호환된다)
        getOnBackPressedDispatcher().addCallback(this, backCallback);

        Window window = getWindow();

        // Android 15/16 edge-to-edge 환경과 동일하게 모든 버전에서 시스템 바 뒤까지 그린다.
        // (SystemBars 플러그인이 인셋을 처리하는 전제 조건)
        WindowCompat.setDecorFitsSystemWindows(window, false);

        WindowInsetsControllerCompat controller =
                WindowCompat.getInsetsController(window, window.getDecorView());
        // 상태 표시줄은 항상 #0F1115 다크 배경 + 밝은 아이콘 (isAppearanceLightStatusBars = false)
        controller.setAppearanceLightStatusBars(false);
        // 내비게이션 바(제스처 바)는 현재 테마에 맞춰 아이콘 명도를 정한다.
        boolean darkTheme = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        controller.setAppearanceLightNavigationBars(!darkTheme);

        // 시스템 바 뒤로 비치는 창 배경을 앱 다크(#0F1115)로 고정한다.
        window.getDecorView().setBackgroundColor(APP_BACKGROUND);
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.VANILLA_ICE_CREAM) {
            window.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
            window.setStatusBarColor(APP_BACKGROUND);
            window.setNavigationBarColor(APP_BACKGROUND);
        }

        // 디스플레이 컷아웃(펀치홀) 영역까지 WebView 를 확장한다.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            WindowManager.LayoutParams lp = window.getAttributes();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                lp.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS;
            } else {
                lp.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            }
            window.setAttributes(lp);
        }
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        Window window = getWindow();
        WindowInsetsControllerCompat controller =
                WindowCompat.getInsetsController(window, window.getDecorView());
        controller.setAppearanceLightStatusBars(false);
        boolean darkTheme = (newConfig.uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        controller.setAppearanceLightNavigationBars(!darkTheme);
    }
}
