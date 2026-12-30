package com.junipapa.lottopicker;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

/**
 * 리마인더 알람이 울리면 알림을 띄우고, 다음 회차(다음 주 같은 요일 등) 알람을 다시 잡는다.
 * 알림의 “샀어요” 액션을 누르면 이번 주를 구매 완료로 표시하고 이번 주 남은 알림을 끈다.
 * 알림을 누르면 앱이 열린다.
 */
public class ReminderReceiver extends BroadcastReceiver {

    public static final String CHANNEL_ID = "seven_orbit_reminder";
    public static final String ACTION_BOUGHT = "com.junipapa.lottopicker.action.LOTTO_BOUGHT";

    @Override
    public void onReceive(Context context, Intent intent) {
        String action = intent != null ? intent.getAction() : null;

        // 알림의 “샀어요” 버튼: 이번 주(추첨 토요일 기준)를 구매 완료로 저장
        if (ACTION_BOUGHT.equals(action)) {
            Context ctx = context.getApplicationContext();
            SharedPreferences sp = ctx.getSharedPreferences(ReminderScheduler.PREFS, Context.MODE_PRIVATE);
            sp.edit().putString(ReminderScheduler.KEY_BOUGHT, ReminderScheduler.upcomingDrawDay()).apply();
            int nid = intent.getIntExtra("notifId", 0);
            NotificationManager m = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
            if (m != null && nid != 0) m.cancel(nid);
            try {
                ReminderScheduler.rescheduleAll(ctx);
            } catch (Exception e) {}
            return;
        }

        Context app = context.getApplicationContext();
        SharedPreferences remSp = app.getSharedPreferences(ReminderScheduler.PREFS, Context.MODE_PRIVATE);

        // 이미 이번 주를 “샀어요”로 표시했으면 알림을 띄우지 않고 다음 주 예약만 다시 잡는다.
        String boughtWeek = remSp.getString(ReminderScheduler.KEY_BOUGHT, "");
        if (ReminderScheduler.upcomingDrawDay().equals(boughtWeek)) {
            try {
                ReminderScheduler.rescheduleAll(app);
            } catch (Exception e) {}
            return;
        }

        String id = intent.getStringExtra("id");
        String name = intent.getStringExtra("name");
        String time = intent.getStringExtra("time");
        if (id == null) id = "reminder";

        NotificationManager nm = (NotificationManager) app.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            ensureChannel(nm);

            Intent launch = app.getPackageManager().getLaunchIntentForPackage(app.getPackageName());
            PendingIntent contentIntent = null;
            if (launch != null) {
                launch.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                contentIntent = PendingIntent.getActivity(
                        app,
                        7000 + (id.hashCode() & 0x0FFF),
                        launch,
                        PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            }

            String title = (name != null && !name.isEmpty()) ? name : "이번 주 로또 사세요";
            String text = "로또 구매 리마인더" + (time != null && !time.isEmpty() ? " · " + time : "")
                    + " — 잊지 말고 로또 한 장 사 보세요!";

            Notification.Builder builder;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                builder = new Notification.Builder(app, CHANNEL_ID);
            } else {
                builder = new Notification.Builder(app);
            }
            int notifId = 8000 + (id.hashCode() & 0x0FFF);
            builder.setSmallIcon(R.drawable.ic_stat_lotto)
                    .setContentTitle(title)
                    .setContentText(text)
                    .setStyle(new Notification.BigTextStyle().bigText(text))
                    .setAutoCancel(true);
            if (contentIntent != null) builder.setContentIntent(contentIntent);

            // “샀어요” 액션: 그 주는 산 것으로 표시
            Intent boughtIntent = new Intent(app, ReminderReceiver.class)
                    .setAction(ACTION_BOUGHT)
                    .putExtra("notifId", notifId);
            PendingIntent boughtPi = PendingIntent.getBroadcast(
                    app,
                    9000 + (id.hashCode() & 0x0FFF),
                    boughtIntent,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            builder.addAction(R.drawable.ic_stat_lotto, "샀어요", boughtPi);

            try {
                nm.notify(notifId, builder.build());
            } catch (SecurityException e) {
                // Android 13+ 에서 알림 권한(POST_NOTIFICATIONS)이 없으면 알림을 띄울 수 없다.
            }
        }

        // 한 번 울린 알람은 끝나므로 다음 회차를 다시 잡아 둔다.
        try {
            ReminderScheduler.rescheduleAll(app);
        } catch (Exception e) {
            // 예약 실패해도 알림 자체는 이미 띄웠으므로 조용히 넘어간다.
        }
    }

    private void ensureChannel(NotificationManager nm) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel channel = new NotificationChannel(
                    CHANNEL_ID, "로또 구매 리마인더", NotificationManager.IMPORTANCE_HIGH);
            channel.setDescription("설정한 요일과 시각에 로또 구매를 알려 줍니다.");
            nm.createNotificationChannel(channel);
        }
    }
}
