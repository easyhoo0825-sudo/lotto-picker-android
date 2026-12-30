package com.junipapa.lottopicker;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.Calendar;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/**
 * 로또 구매 리마인더 예약 관리.
 *
 * 웹(localStorage)의 리마인더 목록을 플러그인(SevenOrbitNativePlugin.syncReminders)이
 * JSON 문자열로 넘겨 주면 SharedPreferences(seven_orbit_reminders)에 저장하고,
 * 켜져 있는 리마인더의 요일마다 AlarmManager 알람을 하나씩 잡는다.
 * 알림이 울리거나(ReminderReceiver) 재부팅되면(ReminderBootReceiver) rescheduleAll 로 다시 잡는다.
 *
 * 리마인더 JSON 형식: [{ "id": "...", "name": "이번 주 로또 사세요", "days": [5], "time": "17:20", "enabled": true }]
 * days 는 JavaScript Date.getDay 와 같은 0=일요일 … 6=토요일.
 */
public class ReminderScheduler {

    public static final String PREFS = "seven_orbit_reminders";
    public static final String KEY_JSON = "reminders_json";
    public static final String KEY_KEYS = "scheduled_keys";
    public static final String KEY_BOUGHT = "bought_week"; // 이번 주에 이미 샀어요 표시(추첨 토요일 날짜 yyyy-MM-dd)
    public static final String ACTION_REMIND = "com.junipapa.lottopicker.action.LOTTO_REMINDER";

    /** 이번 주 추첨일(다가오는 토요일 20:35 이전이면 오늘, 지난 뒤면 다음 주)의 날짜 yyyy-MM-dd. */
    public static String upcomingDrawDay() {
        Calendar now = Calendar.getInstance();
        int dow = now.get(Calendar.DAY_OF_WEEK); // 1=일 … 7=토
        int daysToSat = (Calendar.SATURDAY - dow + 7) % 7;
        Calendar sat = (Calendar) now.clone();
        sat.add(Calendar.DAY_OF_MONTH, daysToSat);
        sat.set(Calendar.HOUR_OF_DAY, 20);
        sat.set(Calendar.MINUTE, 35);
        sat.set(Calendar.SECOND, 0);
        sat.set(Calendar.MILLISECOND, 0);
        if (!sat.after(now)) {
            sat.add(Calendar.DAY_OF_MONTH, 7);
        }
        return String.format(Locale.US, "%04d-%02d-%02d",
                sat.get(Calendar.YEAR), sat.get(Calendar.MONTH) + 1, sat.get(Calendar.DAY_OF_MONTH));
    }

    /** yyyy-MM-dd 다음 날 00:00 의 밀리초 (그 날까지는 이번 주로 본다). */
    private static long startOfNextDayMillis(String ymd) {
        if (ymd == null) return 0;
        String[] p = ymd.split("-");
        if (p.length != 3) return 0;
        try {
            Calendar c = Calendar.getInstance();
            c.set(Integer.parseInt(p[0]), Integer.parseInt(p[1]) - 1, Integer.parseInt(p[2]) + 1, 0, 0, 0);
            c.set(Calendar.MILLISECOND, 0);
            return c.getTimeInMillis();
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    public static void saveAndSchedule(Context context, String remindersJson) {
        SharedPreferences sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        sp.edit().putString(KEY_JSON, remindersJson == null ? "[]" : remindersJson).apply();
        rescheduleAll(context);
    }

    public static String loadJson(Context context) {
        SharedPreferences sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        return sp.getString(KEY_JSON, "[]");
    }

    /** Android 12+ 에서는 정확한 알람(AlarmManager.setExact...) 권한이 있어야 초 단위로 맞는다. */
    public static boolean canScheduleExact(Context context) {
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return false;
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) return true;
        return am.canScheduleExactAlarms();
    }

    /** 저장된 목록을 읽어 모든 알람을 다시 잡는다. (기존 알람은 먼저 취소) */
    public static void rescheduleAll(Context context) {
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        SharedPreferences sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);

        // 이전에 잡아 둔 알람 취소
        Set<String> oldKeys = sp.getStringSet(KEY_KEYS, new HashSet<String>());
        if (oldKeys != null) {
            for (String key : oldKeys) {
                int rc;
                try {
                    rc = Integer.parseInt(key);
                } catch (NumberFormatException e) {
                    continue;
                }
                PendingIntent old = PendingIntent.getBroadcast(
                        context,
                        rc,
                        new Intent(context, ReminderReceiver.class).setAction(ACTION_REMIND),
                        PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE);
                if (old != null) {
                    am.cancel(old);
                    old.cancel();
                }
            }
        }

        Set<String> newKeys = new HashSet<String>();
        boolean exact = canScheduleExact(context);
        long now = System.currentTimeMillis();

        // 이번 주를 이미 “샀어요”로 표시했으면 이번 주 남은 알림은 모두 끄고 다음 주부터 다시 울린다.
        String boughtWeek = sp.getString(KEY_BOUGHT, "");
        long boughtCutoff = 0;
        if (boughtWeek != null && boughtWeek.equals(upcomingDrawDay())) {
            boughtCutoff = startOfNextDayMillis(boughtWeek);
        }

        JSONArray arr;
        try {
            arr = new JSONArray(sp.getString(KEY_JSON, "[]"));
        } catch (Exception e) {
            arr = new JSONArray();
        }

        for (int i = 0; i < arr.length(); i++) {
            JSONObject r = arr.optJSONObject(i);
            if (r == null) continue;
            if (!r.optBoolean("enabled", true)) continue;
            String id = r.optString("id", "");
            String name = r.optString("name", "");
            String time = r.optString("time", "");
            int[] hm = parseTime(time);
            if (id.isEmpty() || hm == null) continue;
            JSONArray days = r.optJSONArray("days");
            if (days == null) continue;

            for (int d = 0; d < days.length(); d++) {
                int jsDay = days.optInt(d, -1); // 0=일 … 6=토
                if (jsDay < 0 || jsDay > 6) continue;
                int calDay = jsDay + 1;         // Calendar.DAY_OF_WEEK: 1=일 … 7=토
                int requestCode = makeRequestCode(id, jsDay);
                Intent intent = new Intent(context, ReminderReceiver.class)
                        .setAction(ACTION_REMIND)
                        .putExtra("id", id)
                        .putExtra("name", name)
                        .putExtra("time", time)
                        .putExtra("day", jsDay);
                PendingIntent pi = PendingIntent.getBroadcast(
                        context,
                        requestCode,
                        intent,
                        PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
                long triggerAt = nextTrigger(calDay, hm[0], hm[1], now);
                if (boughtCutoff > 0 && triggerAt < boughtCutoff) continue; // 이번 주는 샀어요 → 남은 알림 끄기
                if (exact) {
                    // 정확한 알람: 잠들어 있어도 그 시각에 울린다 (다음 회차는 수신기가 다시 잡는다)
                    am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAt, pi);
                } else {
                    // 정확한 알람 권한이 없으면 일반 알람으로 예약 (몇 분 늦게 울릴 수 있음)
                    am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAt, pi);
                }
                newKeys.add(String.valueOf(requestCode));
            }
        }
        sp.edit().putStringSet(KEY_KEYS, newKeys).apply();
    }

    /** now 이후에 오는 가장 가까운 (요일, 시:분) 시각 */
    public static long nextTrigger(int calDay, int hour, int minute, long now) {
        Calendar c = Calendar.getInstance();
        c.setTimeInMillis(now);
        c.set(Calendar.HOUR_OF_DAY, hour);
        c.set(Calendar.MINUTE, minute);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
        int today = c.get(Calendar.DAY_OF_WEEK);
        int diff = (calDay - today + 7) % 7;
        if (diff == 0 && c.getTimeInMillis() <= now) diff = 7;
        c.add(Calendar.DAY_OF_MONTH, diff);
        return c.getTimeInMillis();
    }

    private static int[] parseTime(String time) {
        if (time == null) return null;
        String[] p = time.split(":");
        if (p.length != 2) return null;
        try {
            int h = Integer.parseInt(p[0].trim());
            int m = Integer.parseInt(p[1].trim());
            if (h < 0 || h > 23 || m < 0 || m > 59) return null;
            return new int[] { h, m };
        } catch (NumberFormatException e) {
            return null;
        }
    }

    /** (리마인더 id, 요일)마다 다른 요청 코드를 만든다. PendingIntent 는 요청 코드 + action 으로 구분된다. */
    public static int makeRequestCode(String id, int day) {
        int h = id.hashCode();
        return ((h * 31 + day) & 0x0FFFFFFF) + 1000;
    }
}
