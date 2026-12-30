package com.junipapa.lottopicker;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Random;

/**
 * 토요일 당첨 결과 알림 계산·표시 (v1.0.9).
 *
 * 인터넷(당첨번호 데이터)에서 최신 회차를 받아, 웹이 넘겨 준 알림 대상(① QR로 저장한 용지 — 그 회차,
 * ② 「내 번호」 저장함 — 최신 회차)과 대조하고, 당첨 등수·당첨금·축하 문구를 계산해 알림을 띄운다.
 *
 *  - 계산은 모두 기기 안에서 한다. 네트워크로는 공개 당첨번호 데이터(www/data.js, 대체 data.json)만 받고,
 *    저장한 번호나 결과를 어디로도 보내지 않는다.
 *  - 문구 템플릿은 웹(index.html 의 RESULT_ALERT_TEMPLATES / RESULT_ALERT_ITEMS)이
 *    syncResultAlert 로 넘겨 준 것을 쓴다. 아래 DEFAULT_* 는 혹시 못 받았을 때의 최소 대비책이다.
 *  - 알림이 뜰 때마다 문구 틀과 물건을 무작위로 고르고, 바로 전에 고른 것과 같으면 다시 뽑는다.
 *  - 4등 50,000원·5등 5,000원 고정, 1~3등은 그 회차 데이터의 1인당 당첨금(p·p2·p3)을 그대로 쓴다.
 *  - "최근 평균"은 최근 AVG_ROUNDS(10)회의 1·2·3등 1인당 당첨금 평균(금액 0인 회차는 제외).
 */
public class ResultAlertEngine {

    public static final String DATA_URL = "https://easyhoo0825-sudo.github.io/lotto-picker-android/data.json";
    public static final String DATA_JS_URL = "https://easyhoo0825-sudo.github.io/lotto-picker-android/www/data.js";    public static final String CHANNEL_ID = "seven_orbit_result_alert";
    public static final int NOTIF_ID = 8501;
    public static final int AVG_ROUNDS = 10;
    public static final int CONNECT_TIMEOUT_MS = 5000;
    public static final int READ_TIMEOUT_MS = 6000;
    public static final int MAX_BODY_BYTES = 2 * 1024 * 1024;

    public static final long PRIZE_4 = 50000L;
    public static final long PRIZE_5 = 5000L;

    // 결과 상태
    public static final String ST_DISABLED = "disabled";
    public static final String ST_NOTIFY = "notify";
    public static final String ST_NO_TARGETS = "no_targets";
    public static final String ST_UP_TO_DATE = "up_to_date";     // 이번 주 새 회차가 아직 안 올라옴 → retry 대상
    public static final String ST_FETCH_FAILED = "fetch_failed"; // 네트워크·형식 실패 → retry 대상
    public static final String ST_NO_PERMISSION = "no_permission";
    public static final String ST_ERROR = "error";

    /** 알림 대상 하나: { name, nums[6], round(0=최신 회차 기준) } */
    static class Target {
        String name;
        int[] nums;
        int round;
    }

    /** 계산된 결과 하나: 등수·당첨금·문구 */
    static class Result {
        String name;
        int rank;        // 0=낙첨, 1~5등
        int matched;
        boolean bonusHit;
        long amount;
        String title;
        String body;
    }

    // ---------------------------------------------------------------------
    // 진입점: 알람(ResultAlertReceiver)에서도, 앱을 열 때(runResultCheck)도 이 함수를 부른다.
    // ---------------------------------------------------------------------
    public static String runCheck(Context context, boolean fromAlarm) {
        if (!ResultAlertScheduler.isEnabled(context)) return ST_DISABLED;
        JSONObject cfg = ResultAlertScheduler.loadConfig(context);
        if (cfg == null) return ST_DISABLED;   // 아직 웹이 한 번도 설정을 넘기지 않음

        JSONObject data = fetchData();
        if (data == null) return ST_FETCH_FAILED;
        JSONObject latest = validateLatest(data);
        if (latest == null) return ST_FETCH_FAILED;
        int round = latest.optInt("r", 0);
        if (round <= 0) return ST_FETCH_FAILED;

        int last = ResultAlertScheduler.getLastNotifiedRound(context);
        if (round <= last) return ST_UP_TO_DATE;

        List<Target> targets = collectTargets(cfg.optJSONArray("targets"), round);
        if (targets.isEmpty()) {
            // 그 회차에 저장된 번호가 없으면 알림 없음 — 이 회차는 처리한 것으로 표시
            ResultAlertScheduler.markNotified(context, round);
            return ST_NO_TARGETS;
        }
        if (!canNotify(context)) return ST_NO_PERMISSION;

        SharedPreferences sp = ResultAlertScheduler.prefs(context);
        JSONObject messages = cfg.optJSONObject("messages");
        List<Result> results = evaluate(targets, latest, data, messages, sp, new Random());
        String[] text = buildNotificationText(round, results);
        boolean posted = postNotification(context, text[0], text[1], text[2]);
        if (!posted) return ST_NO_PERMISSION;
        ResultAlertScheduler.markNotified(context, round);
        return ST_NOTIFY;
    }

    // ---------------------------------------------------------------------
    // 데이터 받기·검증
    // ---------------------------------------------------------------------
    /**
     * 주간 워크플로(update-data.yml)가 매주 토요일 22:30 KST 에 확실히 갱신하는 www/data.js 를 먼저 받고,
     * 실패하면 GitHub Pages 루트의 data.json 을 대체로 시도한다. 둘 다 같은 내용의 당첨번호 데이터다.
     */
    static JSONObject fetchData() {
        JSONObject d = fetchJson(DATA_JS_URL, true);
        if (d != null) return d;
        return fetchJson(DATA_URL, false);
    }

    static JSONObject fetchJson(String urlStr, boolean allowJsWrapper) {
        HttpURLConnection conn = null;
        InputStream in = null;
        try {
            URL url = new URL(urlStr);
            conn = (HttpURLConnection) url.openConnection();
            conn.setConnectTimeout(CONNECT_TIMEOUT_MS);
            conn.setReadTimeout(READ_TIMEOUT_MS);
            conn.setRequestMethod("GET");
            conn.setUseCaches(false);
            conn.setRequestProperty("Accept", "application/json, text/javascript, */*");
            conn.setRequestProperty("Cache-Control", "no-cache");
            if (conn.getResponseCode() != 200) return null;
            in = conn.getInputStream();
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            int total = 0;
            while ((n = in.read(buf)) != -1) {
                total += n;
                if (total > MAX_BODY_BYTES) return null;
                bos.write(buf, 0, n);
            }
            String text = new String(bos.toByteArray(), "UTF-8").trim();
            if (text.startsWith("{")) {
                try {
                    return new JSONObject(text);
                } catch (Exception e) {
                    return null;
                }
            }
            if (!allowJsWrapper) return null;
            int marker = text.indexOf("window.LOTTO_DATA");
            if (marker == -1) return null;
            int eq = text.indexOf('=', marker);
            int start = text.indexOf('{', eq);
            int end = text.lastIndexOf('}');
            if (eq == -1 || start == -1 || end <= start) return null;
            try {
                return new JSONObject(text.substring(start, end + 1));
            } catch (Exception e) {
                return null;
            }
        } catch (Throwable t) {
            return null;
        } finally {
            if (in != null) {
                try { in.close(); } catch (Throwable t) {}
            }
            if (conn != null) {
                try { conn.disconnect(); } catch (Throwable t) {}
            }
        }
    }

    /** data.json 의 최신 회차 레코드를 검증해 돌려준다. 형식이 어긋나면 null. */
    static JSONObject validateLatest(JSONObject data) {
        if (data == null) return null;
        int lr = data.optInt("latestRound", 0);
        if (lr < 1) return null;
        JSONArray rounds = data.optJSONArray("rounds");
        if (rounds == null || rounds.length() == 0) return null;
        JSONObject top = rounds.optJSONObject(0);
        if (top == null || top.optInt("r", 0) != lr) return null;
        JSONArray nums = top.optJSONArray("n");
        if (nums == null || nums.length() != 6) return null;
        boolean[] seen = new boolean[46];
        for (int i = 0; i < 6; i++) {
            int v = nums.optInt(i, 0);
            if (v < 1 || v > 45 || seen[v]) return null;
            seen[v] = true;
        }
        int bonus = top.optInt("b", 0);
        if (bonus < 1 || bonus > 45 || seen[bonus]) return null;
        return top;
    }

    static List<Target> collectTargets(JSONArray arr, int round) {
        List<Target> out = new ArrayList<Target>();
        if (arr == null) return out;
        for (int i = 0; i < arr.length(); i++) {
            JSONObject o = arr.optJSONObject(i);
            if (o == null) continue;
            int tr = o.optInt("round", 0);
            if (tr != 0 && tr != round) continue;   // 다른 회차 전용(QR 용지)은 건너뛴다
            JSONArray na = o.optJSONArray("nums");
            if (na == null || na.length() != 6) continue;
            int[] nums = new int[6];
            boolean[] seen = new boolean[46];
            boolean ok = true;
            for (int k = 0; k < 6; k++) {
                int v = na.optInt(k, 0);
                if (v < 1 || v > 45 || seen[v]) { ok = false; break; }
                seen[v] = true;
                nums[k] = v;
            }
            if (!ok) continue;
            Target t = new Target();
            String name = o.optString("name", "").trim();
            t.name = name.isEmpty() ? "저장한 번호" : name;
            t.nums = nums;
            t.round = tr;
            out.add(t);
        }
        return out;
    }

    // ---------------------------------------------------------------------
    // 등수·당첨금 계산 (순수 로직)
    // ---------------------------------------------------------------------
    /** 6개=1등, 5개+보너스=2등, 5개=3등, 4개=4등, 3개=5등, 그 외=낙첨(0). */
    static int judgeRank(int[] pick, int[] winNums, int bonus, int[] outMatched) {
        int matched = 0;
        boolean bonusHit = false;
        for (int i = 0; i < pick.length; i++) {
            int v = pick[i];
            for (int j = 0; j < winNums.length; j++) {
                if (winNums[j] == v) { matched++; break; }
            }
            if (v == bonus) bonusHit = true;
        }
        if (outMatched != null && outMatched.length > 0) outMatched[0] = matched;
        if (matched == 6) return 1;
        if (matched == 5 && bonusHit) return 2;
        if (matched == 5) return 3;
        if (matched == 4) return 4;
        if (matched == 3) return 5;
        return 0;
    }

    static long prizeFor(int rank, JSONObject rec) {
        if (rec == null) return 0;
        if (rank == 1) return rec.optLong("p", 0);
        if (rank == 2) return rec.optLong("p2", 0);
        if (rank == 3) return rec.optLong("p3", 0);
        if (rank == 4) return PRIZE_4;
        if (rank == 5) return PRIZE_5;
        return 0;
    }

    /** 최근 AVG_ROUNDS 회의 1·2·3등 1인당 당첨금 평균(금액 0인 회차는 제외). index 0=1등, 1=2등, 2=3등. */
    static long[] averagePrizes(JSONArray rounds) {
        long[] sums = new long[3];
        int[] cnts = new int[3];
        if (rounds != null) {
            int n = Math.min(rounds.length(), AVG_ROUNDS);
            for (int i = 0; i < n; i++) {
                JSONObject rec = rounds.optJSONObject(i);
                if (rec == null) continue;
                long[] vals = { rec.optLong("p", 0), rec.optLong("p2", 0), rec.optLong("p3", 0) };
                for (int k = 0; k < 3; k++) {
                    if (vals[k] > 0) { sums[k] += vals[k]; cnts[k]++; }
                }
            }
        }
        long[] out = new long[3];
        for (int k = 0; k < 3; k++) out[k] = cnts[k] > 0 ? Math.round((double) sums[k] / cnts[k]) : 0;
        return out;
    }

    /* ---------------------------- 알림 문구 ---------------------------- */

    static final String DEFAULT_PRIZE_SENTENCE_TAIL = "";
    /** 웹에서 문구를 못 받았을 때를 위한 최소 대비책 (실제 문구는 index.html 한 곳에서 관리) */
    static final String[] DEFAULT_TITLES = {
            "아쉽네요, 다음 주에 또 노려 봐요.",          // 0 낙첨
            "대박! 1등 당첨!",                              // 1등
            "대박! 2등 당첨!",                              // 2등
            "3등 당첨! 축하해요!",                          // 3등
            "축하해요! 4등 5만 원 당첨!",                   // 4등
            "축하해요! 5등 5천 원 당첨!"                    // 5등
    };
    static final String[][] DEFAULT_TEMPLATES = {
            {},
            { "이번 회차 {prize}, 최근 평균 {avg}… 혹시 저 한 끼만 사 주시면 안 될까요? 부럽습니다!" },
            { "이번 회차 {prize}, 최근 평균 {avg}이야. 이 정도면 {item} 하나는 거뜬하겠네요. 부럽습니다!" },
            { "이번 회차 {prize}, 최근 평균 {avg}이야. 이 정도면 {item} 하나 살 수 있겠네요." },
            { "5만 원이면 {item} 하나 살 수 있겠네. 부럽습니다!" },
            { "다음 주에도 한 번 더 기분 좋은 상상해 보세요" }
    };
    static final String[][] DEFAULT_ITEMS = {
            {},
            {},
            { "자동차 한 대" },
            { "최신형 스마트폰" },
            { "무선 이어폰" },
            {}
    };

    static List<Result> evaluate(List<Target> targets, JSONObject latest, JSONObject data,
                                 JSONObject messages, SharedPreferences sp, Random rnd) {
        JSONArray winArr = latest.optJSONArray("n");
        int[] winNums = new int[6];
        for (int i = 0; i < 6; i++) winNums[i] = winArr.optInt(i, 0);
        int bonus = latest.optInt("b", 0);
        long[] avg = averagePrizes(data.optJSONArray("rounds"));
        List<Result> out = new ArrayList<Result>();
        for (int i = 0; i < targets.size(); i++) {
            Target t = targets.get(i);
            int[] matched = new int[1];
            int rank = judgeRank(t.nums, winNums, bonus, matched);
            long amount = prizeFor(rank, latest);
            Result r = new Result();
            r.name = t.name;
            r.rank = rank;
            r.matched = matched[0];
            r.amount = amount;
            long avgVal = (rank >= 1 && rank <= 3) ? avg[rank - 1] : 0;
            String[] msg = composeMessage(rank, amount, avgVal, messages, sp, rnd);
            r.title = msg[0];
            r.body = msg[1];
            out.add(r);
        }
        // 당첨이 먼저, 등수가 높은(숫자가 작은) 순서로
        Collections.sort(out, new Comparator<Result>() {
            @Override
            public int compare(Result a, Result b) {
                int ka = (a.rank == 0) ? 99 : a.rank;
                int kb = (b.rank == 0) ? 99 : b.rank;
                return ka - kb;
            }
        });
        return out;
    }

    static String[] composeMessage(int rank, long amount, long avg,
                                   JSONObject messages, SharedPreferences sp, Random rnd) {
        String key = String.valueOf(rank);
        String title = null;
        JSONArray tpls = null;
        if (messages != null) {
            JSONObject byRank = messages.optJSONObject("byRank");
            JSONObject def = byRank != null ? byRank.optJSONObject(key) : null;
            if (def != null) {
                title = def.optString("title", null);
                tpls = def.optJSONArray("templates");
            }
        }
        if (title == null || title.isEmpty()) title = DEFAULT_TITLES[rank >= 0 && rank <= 5 ? rank : 0];
        String body = "";
        if (tpls == null || tpls.length() == 0) {
            String[] fallback = DEFAULT_TEMPLATES[rank >= 0 && rank <= 5 ? rank : 0];
            if (fallback.length > 0) {
                tpls = new JSONArray();
                for (int i = 0; i < fallback.length; i++) tpls.put(fallback[i]);
            }
        }
        if (tpls != null && tpls.length() > 0) {
            int prevIdx = sp.getInt("prev_tpl_" + rank, -1);
            int ti = pickIndex(rnd, tpls.length(), prevIdx);
            String text = tpls.optString(ti, "");
            sp.edit().putInt("prev_tpl_" + rank, ti).apply();

            if (text.contains("{item}")) {
                String item = "기분 좋은 선물";
                JSONArray items = null;
                if (messages != null) {
                    JSONObject itemsObj = messages.optJSONObject("items");
                    if (itemsObj != null) items = itemsObj.optJSONArray(key);
                }
                if (items == null || items.length() == 0) {
                    String[] fb = DEFAULT_ITEMS[rank >= 0 && rank <= 5 ? rank : 0];
                    if (fb.length > 0) {
                        items = new JSONArray();
                        for (int i = 0; i < fb.length; i++) items.put(fb[i]);
                    }
                }
                if (items != null && items.length() > 0) {
                    int prevItem = sp.getInt("prev_item_" + rank, -1);
                    int ii = pickIndex(rnd, items.length(), prevItem);
                    item = items.optString(ii, item);
                    sp.edit().putInt("prev_item_" + rank, ii).apply();
                }
                text = text.replace("{item}", item);
            }
            if (avg > 0) text = text.replace("{avg}", formatWonApprox(avg));
            else text = text.replace(", 최근 평균 {avg}", "");
            text = text.replace("{prize}", amount > 0 ? formatWonApprox(amount) : "회차별 변동 금액");
            body = text;
        }
        return new String[] { title, body };
    }

    /** 0..n-1 중 하나를 고른다. n>1 이면 직전에 고른 값(prev)과 같지 않게 다시 뽑는다. */
    static int pickIndex(Random rnd, int n, int prev) {
        if (n <= 1) return 0;
        for (int i = 0; i < 12; i++) {
            int k = rnd.nextInt(n);
            if (k != prev) return k;
        }
        return (prev + 1) % n;
    }

    static String comma(long v) {
        return String.format(Locale.KOREA, "%,d", v);
    }

    /** 금액을 '약 123만 원'처럼 만 원 단위로 반올림해 읽기 좋게 (1,234,567 → 약 123만 원). */
    static String formatWonApprox(long v) {
        if (v <= 0) return "0원";
        long man = (v + 5000L) / 10000L;
        if (man <= 0) return "약 " + comma(v) + " 원";
        long eok = man / 10000L;
        long rest = man % 10000L;
        StringBuilder sb = new StringBuilder("약 ");
        if (eok > 0) {
            sb.append(comma(eok)).append("억");
            if (rest > 0) sb.append(' ');
        }
        if (rest > 0) sb.append(comma(rest)).append("만");
        sb.append(" 원");
        return sb.toString();
    }

    /** 알림 제목·짧은 본문·긴 본문(BigText) 만들기. */
    static String[] buildNotificationText(int round, List<Result> sorted) {
        Result best = sorted.get(0);
        String title;
        String text;
        String bigText;
        if (sorted.size() == 1) {
            title = best.title;
            String line2 = "제" + round + "회" + (best.name == null || best.name.isEmpty() ? "" : " · " + best.name);
            if (best.body == null || best.body.isEmpty()) {
                text = line2;
                bigText = line2;
            } else {
                text = best.body;
                bigText = best.body + "\n" + line2;
            }
        } else {
            StringBuilder big = new StringBuilder();
            for (int i = 0; i < sorted.size(); i++) {
                Result r = sorted.get(i);
                String full = (r.body == null || r.body.isEmpty()) ? r.title : r.title + " " + r.body;
                if (i > 0) big.append('\n');
                big.append("• ").append(r.name == null || r.name.isEmpty() ? "저장한 번호" : r.name)
                        .append(": ").append(full);
            }
            title = "제" + round + "회 · " + best.title;
            bigText = big.toString();
            int nl = bigText.indexOf('\n');
            String first = nl == -1 ? bigText : bigText.substring(0, nl);
            text = first + (sorted.size() > 2 ? " 외 " + (sorted.size() - 1) + "개" : "");
        }
        return new String[] { title, text, bigText };
    }

    // ---------------------------------------------------------------------
    // 알림 표시
    // ---------------------------------------------------------------------
    static boolean canNotify(Context ctx) {
        if (Build.VERSION.SDK_INT >= 33) {
            return ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED;
        }
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        return nm == null || nm.areNotificationsEnabled();
    }

    private static void ensureChannel(NotificationManager nm) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel ch = new NotificationChannel(
                    CHANNEL_ID, "토요일 당첨 결과 알림", NotificationManager.IMPORTANCE_HIGH);
            ch.setDescription("저장해 둔 번호의 토요일 로또 당첨 결과를 알려 줍니다.");
            nm.createNotificationChannel(ch);
        }
    }

    static boolean postNotification(Context ctx, String title, String text, String bigText) {
        try {
            NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm == null) return false;
            ensureChannel(nm);
            Intent launch = ctx.getPackageManager().getLaunchIntentForPackage(ctx.getPackageName());
            PendingIntent contentIntent = null;
            if (launch != null) {
                launch.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                contentIntent = PendingIntent.getActivity(
                        ctx, 8601, launch, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            }
            Notification.Builder b;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                b = new Notification.Builder(ctx, CHANNEL_ID);
            } else {
                b = new Notification.Builder(ctx);
            }
            b.setSmallIcon(R.drawable.ic_stat_lotto)
                    .setContentTitle(title)
                    .setContentText(text)
                    .setStyle(new Notification.BigTextStyle().bigText(bigText))
                    .setAutoCancel(true)
                    .setShowWhen(true);
            if (contentIntent != null) b.setContentIntent(contentIntent);
            nm.notify(NOTIF_ID, b.build());
            return true;
        } catch (SecurityException e) {
            return false;   // 알림 권한 없음
        } catch (Throwable t) {
            return false;
        }
    }
}
