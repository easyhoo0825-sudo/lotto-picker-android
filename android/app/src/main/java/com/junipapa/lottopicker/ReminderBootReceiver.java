package com.junipapa.lottopicker;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * 재부팅·앱 업데이트 뒤에는 AlarmManager 알람이 사라지므로
 * SharedPreferences 에 저장해 둔 리마인더와 토요일 당첨 결과 알림을 다시 예약한다.
 */
public class ReminderBootReceiver extends BroadcastReceiver {

    @Override
    public void onReceive(Context context, Intent intent) {
        try {
            ReminderScheduler.rescheduleAll(context);
        } catch (Exception e) {
            // 예약 실패는 조용히 넘어간다 (다음 앱 실행 때도 다시 예약을 시도한다).
        }
        try {
            ResultAlertScheduler.rescheduleAll(context);
        } catch (Exception e) {
            // 위와 같다.
        }
    }
}
