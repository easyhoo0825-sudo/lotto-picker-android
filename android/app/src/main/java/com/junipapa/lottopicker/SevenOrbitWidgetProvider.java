package com.junipapa.lottopicker;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.view.View;
import android.widget.RemoteViews;

/**
 * 홈 화면 위젯 — 「내 번호 저장함」에서 고른 대표 번호 하나를 보여 준다.
 *
 * 웹뷰(localStorage)는 네이티브가 직접 읽을 수 없으므로, 저장 번호가 바뀔 때마다
 * SevenOrbitNativePlugin.syncWidget 이 SharedPreferences(seven_orbit_widget)에
 * name / numbers("6,13,22,28,35,41") 를 써 두고 이 위젯을 갱신한다.
 * 위젯을 누르면 앱이 열린다.
 *
 * RemoteViews 가 지원하는 뷰(LinearLayout·TextView)만 사용한다.
 */
public class SevenOrbitWidgetProvider extends AppWidgetProvider {

    public static final String PREFS = "seven_orbit_widget";
    public static final String KEY_NAME = "name";
    public static final String KEY_NUMBERS = "numbers"; // "6,13,22,28,35,41" 또는 ""
    public static final String KEY_BOUGHT = "bought_week"; // 이번 주 이미 샀어요(추첨 토요일 날짜 yyyy-MM-dd)

    // 1~10 노랑 / 11~20 파랑 / 21~30 빨강 / 31~40 회색 / 41~45 초록 (앱의 공 색과 같은 계열)
    private static final int[] BALL_BG = {
            R.drawable.ball_yellow,
            R.drawable.ball_blue,
            R.drawable.ball_red,
            R.drawable.ball_gray,
            R.drawable.ball_green
    };
    private static final int[] BALL_IDS = {
            R.id.widget_ball_1,
            R.id.widget_ball_2,
            R.id.widget_ball_3,
            R.id.widget_ball_4,
            R.id.widget_ball_5,
            R.id.widget_ball_6
    };

    @Override
    public void onUpdate(Context context, AppWidgetManager appWidgetManager, int[] appWidgetIds) {
        RemoteViews views = buildViews(context);
        for (int appWidgetId : appWidgetIds) {
            appWidgetManager.updateAppWidget(appWidgetId, views);
        }
    }

    /** 저장된 대표 번호를 읽어 위젯 화면(RemoteViews)을 만든다. */
    public static RemoteViews buildViews(Context context) {
        RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_seven_orbit);

        SharedPreferences sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String name = sp.getString(KEY_NAME, "");
        String numbers = sp.getString(KEY_NUMBERS, "");
        String boughtWeek = sp.getString(KEY_BOUGHT, "");
        boolean boughtThisWeek = boughtWeek != null && !boughtWeek.isEmpty()
                && boughtWeek.equals(ReminderScheduler.upcomingDrawDay());

        String[] parts = (numbers == null || numbers.isEmpty()) ? new String[0] : numbers.split(",");
        boolean hasData = parts.length == 6;

        if (name != null && !name.isEmpty()) {
            views.setTextViewText(R.id.widget_name, name);
        } else {
            views.setTextViewText(R.id.widget_name, hasData ? "내 번호" : "저장한 번호가 없어요");
        }
        views.setTextViewText(R.id.widget_hint, boughtThisWeek
                ? "이번 주 샀어요 ✓"
                : (hasData ? "탭하면 앱이 열려요" : "앱에서 번호를 저장해 보세요"));

        for (int i = 0; i < BALL_IDS.length; i++) {
            int ballId = BALL_IDS[i];
            int n = 0;
            if (hasData) {
                try {
                    n = Integer.parseInt(parts[i].trim());
                } catch (NumberFormatException e) {
                    n = 0;
                }
            }
            if (n >= 1 && n <= 45) {
                views.setViewVisibility(ballId, View.VISIBLE);
                views.setTextViewText(ballId, String.valueOf(n));
                views.setInt(ballId, "setBackgroundResource", ballBackground(n));
            } else {
                views.setViewVisibility(ballId, View.GONE);
            }
        }

        // 위젯을 누르면 앱을 연다.
        Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
        if (launch != null) {
            launch.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            PendingIntent pi = PendingIntent.getActivity(
                    context, 0, launch, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            views.setOnClickPendingIntent(R.id.widget_root, pi);
        }
        return views;
    }

    private static int ballBackground(int n) {
        if (n <= 10) return BALL_BG[0];
        if (n <= 20) return BALL_BG[1];
        if (n <= 30) return BALL_BG[2];
        if (n <= 40) return BALL_BG[3];
        return BALL_BG[4];
    }

    /** 홈 화면에 놓인 모든 위젯을 다시 그린다. (저장 번호가 바뀌었을 때 플러그인이 호출) */
    public static int updateAllWidgets(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        if (manager == null) return 0;
        ComponentName component = new ComponentName(context, SevenOrbitWidgetProvider.class);
        int[] ids = manager.getAppWidgetIds(component);
        if (ids == null || ids.length == 0) return 0;
        RemoteViews views = buildViews(context);
        for (int id : ids) {
            manager.updateAppWidget(id, views);
        }
        return ids.length;
    }
}
