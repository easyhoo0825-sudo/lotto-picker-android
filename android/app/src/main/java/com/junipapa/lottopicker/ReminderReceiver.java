package com.junipapa.lottopicker;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

/**
 * 리마인더 알람이 울리면 알림을 띄우고, 다음 회차(다음 주 같은 요일 등) 알람을 다시 잡는다.
 * 알림을 누르면 앱이 열린다.
 */
public class ReminderReceiver extends BroadcastReceiver {

    public static final String CHANNEL_ID = "seven_orbit_reminder";

    @Override
    public void onReceive(Context context, Intent intent) {
        String id = intent.getStringExtra("id");
        String name = intent.getStringExtra("name");
        String time = intent.getStringExtra("time");
        if (id == null) id = "reminder";

        NotificationManager nm = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            ensureChannel(nm);

            Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
            PendingIntent contentIntent = null;
            if (launch != null) {
                launch.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                contentIntent = PendingIntent.getActivity(
                        context,
                        7000 + (id.hashCode() & 0x0FFF),
                        launch,
                        PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            }

            String title = (name != null && !name.isEmpty()) ? name : "이번 주 로또 사세요";
            String text = "로또 구매 리마인더" + (time != null && !time.isEmpty() ? " · " + time : "")
                    + " — 잊지 말고 로또 한 장 사 보세요!";

            Notification.Builder builder;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                builder = new Notification.Builder(context, CHANNEL_ID);
            } else {
                builder = new Notification.Builder(context);
            }
            builder.setSmallIcon(R.drawable.ic_stat_lotto)
                    .setContentTitle(title)
                    .setContentText(text)
                    .setStyle(new Notification.BigTextStyle().bigText(text))
                    .setAutoCancel(true);
            if (contentIntent != null) builder.setContentIntent(contentIntent);

            try {
                nm.notify(8000 + (id.hashCode() & 0x0FFF), builder.build());
            } catch (SecurityException e) {
                // Android 13+ 에서 알림 권한(POST_NOTIFICATIONS)이 없으면 알림을 띄울 수 없다.
            }
        }

        // 한 번 울린 알람은 끝나므로 다음 회차를 다시 잡아 둔다.
        try {
            ReminderScheduler.rescheduleAll(context);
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
