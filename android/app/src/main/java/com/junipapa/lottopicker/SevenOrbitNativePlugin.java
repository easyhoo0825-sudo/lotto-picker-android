package com.junipapa.lottopicker;

import android.Manifest;
import android.app.NotificationManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;

/**
 * Seven Orbit 웹뷰 ↔ 네이티브 다리.
 *
 * npm 플러그인 패키지를 새로 추가하지 않고 Java 로만 만든 Capacitor 플러그인이다.
 * MainActivity.onCreate 에서 super.onCreate 전에 registerPlugin(SevenOrbitNativePlugin.class) 로
 * 등록하면 Capacitor 가 웹뷰에 window.Capacitor.Plugins.SevenOrbitNative 를 자동으로 넣어 준다.
 *
 *  - syncWidget(name, numbers)        : 홈 화면 위젯에 보여 줄 대표 번호 저장 + 위젯 갱신
 *  - syncReminders(reminders)         : 리마인더 목록(JSON 문자열) 저장 + AlarmManager 재예약
 *  - getStatus()                      : 알림 권한 / 정확한 알람 가능 여부
 *  - requestNotificationPermission()  : Android 13+ 알림 권한 요청
 *  - syncResultAlert(config)          : 토요일 당첨 결과 알림 설정·대상 번호·문구 저장 + 토요일 알람 재예약 (v1.0.9)
 *  - runResultCheck()                 : 지금 바로 데이터를 받아 새 회차 결과 알림을 확인 (앱을 열 때 — 토요일에 놓친 결과 보충)
 */
@CapacitorPlugin(
        name = "SevenOrbitNative",
        permissions = {
                @Permission(alias = "notifications", strings = { Manifest.permission.POST_NOTIFICATIONS })
        })
public class SevenOrbitNativePlugin extends Plugin {

    @PluginMethod
    public void syncWidget(PluginCall call) {
        String name = call.getString("name", "");
        String numbers = call.getString("numbers", "");
        String boughtWeek = call.getString("boughtWeek", "");
        Context ctx = getContext();
        SharedPreferences sp = ctx.getSharedPreferences(SevenOrbitWidgetProvider.PREFS, Context.MODE_PRIVATE);
        sp.edit()
                .putString(SevenOrbitWidgetProvider.KEY_NAME, name == null ? "" : name)
                .putString(SevenOrbitWidgetProvider.KEY_NUMBERS, numbers == null ? "" : numbers)
                .putString(SevenOrbitWidgetProvider.KEY_BOUGHT, boughtWeek == null ? "" : boughtWeek)
                .apply();
        int count = SevenOrbitWidgetProvider.updateAllWidgets(ctx);
        JSObject ret = new JSObject();
        ret.put("widgets", count);
        call.resolve(ret);
    }

    @PluginMethod
    public void syncReminders(PluginCall call) {
        String reminders = call.getString("reminders", "[]");
        if (reminders == null || reminders.trim().isEmpty()) reminders = "[]";
        String boughtWeek = call.getString("boughtWeek", "");
        Context ctx = getContext();
        SharedPreferences sp = ctx.getSharedPreferences(ReminderScheduler.PREFS, Context.MODE_PRIVATE);
        sp.edit().putString(ReminderScheduler.KEY_BOUGHT, boughtWeek == null ? "" : boughtWeek).apply();
        ReminderScheduler.saveAndSchedule(ctx, reminders);
        JSObject ret = new JSObject();
        ret.put("ok", true);
        ret.put("exactAlarm", ReminderScheduler.canScheduleExact(ctx));
        call.resolve(ret);
    }

    @PluginMethod
    public void syncResultAlert(PluginCall call) {
        String config = call.getString("config", "{}");
        if (config == null || config.trim().isEmpty()) config = "{}";
        int currentLatestRound = 0;
        try {
            currentLatestRound = new org.json.JSONObject(config).optInt("currentLatestRound", 0);
        } catch (Exception e) {
            currentLatestRound = 0;
        }
        Context ctx = getContext();
        ResultAlertScheduler.saveConfig(ctx, config, currentLatestRound);
        JSObject ret = new JSObject();
        ret.put("ok", true);
        ret.put("enabled", ResultAlertScheduler.isEnabled(ctx));
        ret.put("lastNotifiedRound", ResultAlertScheduler.getLastNotifiedRound(ctx));
        call.resolve(ret);
    }

    /**
     * 지금 바로 최신 당첨번호를 받아 결과 알림을 확인한다. 네트워크 요청이라 백그라운드 스레드에서 돌리고,
     * 결과는 UI 스레드에서 돌려준다. 앱을 열 때(토요일에 알림을 놓쳤을 때 보충) 웹이 부른다.
     */
    @PluginMethod
    public void runResultCheck(PluginCall call) {
        final Context ctx = getContext();
        final PluginCall theCall = call;
        new Thread(new Runnable() {
            @Override
            public void run() {
                String status;
                int round;
                try {
                    status = ResultAlertEngine.runCheck(ctx, false);
                    round = ResultAlertScheduler.getLastNotifiedRound(ctx);
                } catch (Throwable t) {
                    status = ResultAlertEngine.ST_ERROR;
                    round = ResultAlertScheduler.getLastNotifiedRound(ctx);
                }
                final JSObject ret = new JSObject();
                ret.put("status", status);
                ret.put("lastNotifiedRound", round);
                if (getActivity() != null) {
                    getActivity().runOnUiThread(new Runnable() {
                        @Override
                        public void run() {
                            theCall.resolve(ret);
                        }
                    });
                } else {
                    theCall.resolve(ret);
                }
            }
        }).start();
    }

    @PluginMethod
    public void getStatus(PluginCall call) {
        Context ctx = getContext();
        JSObject ret = new JSObject();
        ret.put("notifications", hasNotificationPermission(ctx));
        ret.put("exactAlarm", ReminderScheduler.canScheduleExact(ctx));
        ret.put("boughtWeek", ctx.getSharedPreferences(ReminderScheduler.PREFS, Context.MODE_PRIVATE)
                .getString(ReminderScheduler.KEY_BOUGHT, ""));
        call.resolve(ret);
    }

    @PluginMethod
    public void requestNotificationPermission(PluginCall call) {
        Context ctx = getContext();
        if (Build.VERSION.SDK_INT < 33 || hasNotificationPermission(ctx)) {
            // Android 12 이하에서는 알림 권한이 자동 허용된다. (알림 차단은 기기 설정에서 바꾼다)
            JSObject ret = new JSObject();
            ret.put("granted", hasNotificationPermission(ctx));
            call.resolve(ret);
            return;
        }
        requestPermissionForAlias("notifications", call, "notificationPermissionCallback");
    }

    @PermissionCallback
    private void notificationPermissionCallback(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("granted", hasNotificationPermission(getContext()));
        if (call != null) call.resolve(ret);
    }

    private boolean hasNotificationPermission(Context ctx) {
        if (Build.VERSION.SDK_INT >= 33) {
            return ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED;
        }
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        return nm == null || nm.areNotificationsEnabled();
    }
}
