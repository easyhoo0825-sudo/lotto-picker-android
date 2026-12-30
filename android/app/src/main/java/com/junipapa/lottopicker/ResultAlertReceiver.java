package com.junipapa.lottopicker;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * 토요일 당첨 결과 알림 알람 수신기 (v1.0.9).
 *
 * AlarmManager 로 토요일 밤(primary, 22:45)에 깨어나 ResultAlertEngine.runCheck 를 백그라운드 스레드로
 * 실행한다(네트워크 요청은 메인 스레드에서 못 하므로 goAsync 사용).
 *  - primary 에서 아직 새 회차가 안 올라왔거나 데이터를 못 받았으면 50분 뒤 retry 알람을 한 번 더 잡는다.
 *  - 결과가 있으면 알림을 띄우고, 어떤 경우든 다음 주 토요일 primary 알람을 다시 잡는다.
 *  - retry 알람은 결과를 처리하든 못 하든 다시 retry 를 잡지 않는다(다음은 다음 주 또는 앱을 열 때).
 */
public class ResultAlertReceiver extends BroadcastReceiver {

    @Override
    public void onReceive(Context context, Intent intent) {
        final Context app = context.getApplicationContext();
        final String action = intent != null ? intent.getAction() : null;
        if (action != null && !ResultAlertScheduler.ACTION_RESULT_ALERT.equals(action)) return;
        final boolean isRetry = intent != null && "retry".equals(intent.getStringExtra("kind"));

        final PendingResult pending = goAsync();
        new Thread(new Runnable() {
            @Override
            public void run() {
                String status;
                try {
                    status = ResultAlertEngine.runCheck(app, !isRetry);
                } catch (Throwable t) {
                    status = ResultAlertEngine.ST_ERROR;
                }
                try {
                    // 다음 주 토요일 알람을 다시 잡는다(rescheduleAll 은 기존 primary·retry 를 먼저 취소).
                    ResultAlertScheduler.rescheduleAll(app);
                    boolean needRetry = ResultAlertEngine.ST_UP_TO_DATE.equals(status)
                            || ResultAlertEngine.ST_FETCH_FAILED.equals(status)
                            || ResultAlertEngine.ST_ERROR.equals(status);
                    if (!isRetry && needRetry && ResultAlertScheduler.isEnabled(app)) {
                        ResultAlertScheduler.scheduleRetry(app,
                                System.currentTimeMillis() + ResultAlertScheduler.RETRY_DELAY_MS);
                    }
                } catch (Throwable t) {
                    // 예약 실패는 조용히 넘어간다 (앱을 열 때 rescheduleAll 을 다시 시도한다)
                }
                try {
                    pending.finish();
                } catch (Throwable t) {
                }
            }
        }).start();
    }
}
