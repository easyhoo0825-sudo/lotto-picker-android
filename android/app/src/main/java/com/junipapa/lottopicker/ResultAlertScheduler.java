package com.junipapa.lottopicker;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

import org.json.JSONObject;

import java.util.Calendar;

/**
 * 토요일 당첨 결과 알림 예약 관리 (v1.0.9).
 *
 * 웹(localStorage)이 저장한 설정·알림 대상 번호·문구를 플러그인(SevenOrbitNativePlugin.syncResultAlert)이
 * JSON 문자열로 넘겨 주면 SharedPreferences(seven_orbit_result_alert)에 저장하고,
 * 매주 토요일 밤(PRIMARY_HOUR:PRIMARY_MINUTE)에 AlarmManager 알람을 잡는다.
 *
 *  - primary 알람: 토요일 22:45(KST). 그 시각에 당첨번호 데이터(data.json)를 받아
 *    새 회차가 있으면 결과 알림을 띄우고, 아직 없으면 50분 뒤 retry 알람을 한 번 더 잡는다.
 *  - retry 알람: primary + 50분. 그래도 새 회차가 없으면 다음 주 토요일까지 기다린다
 *    (그 사이 앱을 열면 웹이 runResultCheck 를 불러 그 회차 결과를 바로 알려 준다).
 *  - 재부팅·앱 업데이트 뒤에도 ReminderBootReceiver 가 rescheduleAll 을 불러 다시 잡는다.
 *
 * 설정은 꺼져 있어도 "기본 켜짐"으로 본다(웹 설정 lotto_result_alert 기본값과 같음).
 */
public class ResultAlertScheduler {

    public static final String PREFS = "seven_orbit_result_alert";
    public static final String KEY_CONFIG = "config_json";
    public static final String KEY_ENABLED = "enabled";
    public static final String KEY_LAST_ROUND = "last_notified_round";
    public static final String ACTION_RESULT_ALERT = "com.junipapa.lottopicker.action.RESULT_ALERT";

    public static final int REQ_PRIMARY = 8110;
    public static final int REQ_RETRY = 8111;

    /** primary 알림 시각(기기 로컬 시간, 토요일). 주간 데이터 워크플로(22:30 KST) 반영 뒤라 확실하게 받는다. */
    public static final int PRIMARY_HOUR = 22;
    public static final int PRIMARY_MINUTE = 45;
    /** 데이터가 아직 없을 때 한 번 더 확인하는 간격 */
    public static final long RETRY_DELAY_MS = 50L * 60L * 1000L;

    public static SharedPreferences prefs(Context context) {
        return context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    public static boolean isEnabled(Context context) {
        return prefs(context).getBoolean(KEY_ENABLED, true);
    }

    public static JSONObject loadConfig(Context context) {
        String raw = prefs(context).getString(KEY_CONFIG, "");
        if (raw == null || raw.isEmpty()) return null;
        try {
            return new JSONObject(raw);
        } catch (Exception e) {
            return null;
        }
    }

    /**
     * 웹에서 넘어온 설정을 저장하고 알람을 다시 잡는다.
     * last_notified_round 는 처음 동기화할 때, 그리고 꺼져 있다가 다시 켤 때 최신 회차로 맞춰
     * 기능을 켜기 전의 지난 회차 결과가 뒤늦게 울리지 않게 한다.
     */
    public static void saveConfig(Context context, String json, int currentLatestRound) {
        JSONObject cfg;
        try {
            cfg = new JSONObject(json == null || json.trim().isEmpty() ? "{}" : json);
        } catch (Exception e) {
            cfg = new JSONObject();
        }
        boolean enabled = cfg.optBoolean("enabled", true);
        SharedPreferences sp = prefs(context);
        boolean wasEnabled = sp.getBoolean(KEY_ENABLED, true);
        int last = sp.getInt(KEY_LAST_ROUND, 0);
        boolean firstSync = (last <= 0);
        if (currentLatestRound > 0 && (firstSync || (enabled && !wasEnabled))) {
            last = currentLatestRound;
        }
        sp.edit()
                .putString(KEY_CONFIG, cfg.toString())
                .putBoolean(KEY_ENABLED, enabled)
                .putInt(KEY_LAST_ROUND, last)
                .apply();
        rescheduleAll(context);
    }

    public static int getLastNotifiedRound(Context context) {
        return prefs(context).getInt(KEY_LAST_ROUND, 0);
    }

    public static void markNotified(Context context, int round) {
        prefs(context).edit().putInt(KEY_LAST_ROUND, round).apply();
    }

    /** Android 12+ 에서는 정확한 알람 권한이 있어야 분 단위로 맞는다. 없으면 일반 알람으로 잡는다. */
    public static boolean canScheduleExact(Context context) {
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return false;
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) return true;
        return am.canScheduleExactAlarms();
    }

    /** 다음 토요일 primary 시각(now 이후). 오늘이 토요일이고 아직 22:45 전이면 오늘, 지났으면 다음 주. */
    public static long nextPrimaryTrigger(long now) {
        Calendar c = Calendar.getInstance();
        c.setTimeInMillis(now);
        c.set(Calendar.HOUR_OF_DAY, PRIMARY_HOUR);
        c.set(Calendar.MINUTE, PRIMARY_MINUTE);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
        int dow = c.get(Calendar.DAY_OF_WEEK); // 1=일 … 7=토
        int diff = (Calendar.SATURDAY - dow + 7) % 7;
        c.add(Calendar.DAY_OF_MONTH, diff);
        if (c.getTimeInMillis() <= now) {
            c.add(Calendar.DAY_OF_MONTH, 7);
        }
        return c.getTimeInMillis();
    }

    /** 저장된 설정에 맞춰 알람을 다시 잡는다. 꺼져 있으면 모두 취소. */
    public static void rescheduleAll(Context context) {
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        cancel(context, REQ_PRIMARY);
        cancel(context, REQ_RETRY);
        if (!isEnabled(context)) return;
        long now = System.currentTimeMillis();
        schedule(context, REQ_PRIMARY, "primary", nextPrimaryTrigger(now));
    }

    /** primary 알람이 데이터를 못 받았을 때 한 번만 쓰는 retry 알람. */
    public static void scheduleRetry(Context context, long triggerAt) {
        if (triggerAt <= System.currentTimeMillis()) triggerAt = System.currentTimeMillis() + 60L * 1000L;
        schedule(context, REQ_RETRY, "retry", triggerAt);
    }

    private static void schedule(Context context, int requestCode, String kind, long triggerAt) {
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        Intent intent = new Intent(context, ResultAlertReceiver.class)
                .setAction(ACTION_RESULT_ALERT)
                .putExtra("kind", kind);
        PendingIntent pi = PendingIntent.getBroadcast(
                context,
                requestCode,
                intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        if (canScheduleExact(context)) {
            am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAt, pi);
        } else {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAt, pi);
        }
    }

    private static void cancel(Context context, int requestCode) {
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        PendingIntent pi = PendingIntent.getBroadcast(
                context,
                requestCode,
                new Intent(context, ResultAlertReceiver.class).setAction(ACTION_RESULT_ALERT),
                PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE);
        if (pi != null) {
            am.cancel(pi);
            pi.cancel();
        }
    }
}
