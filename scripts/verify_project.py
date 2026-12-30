#!/usr/bin/env python3
"""android-lotto-app 산출물 자체 점검 스크립트.

검사 항목
  * www/index.html : 면책 문구 포함, 외부(_platform) 참조 없음, data.js·hero-bg 참조 파일 존재
  * www/data.js    : LOTTO_DATA 구조(45개 번호 통계) 유효
  * capacitor.config.json / package.json : 필수 값
  * .github/workflows/*.yml : YAML 파싱 + 핵심 단계 포함 여부
  * store/ 아이콘·피처 그래픽 규격, privacy-policy.html 필수 문구
  * store_listing.md : 앱 이름 30자 / 간단 설명 80자 / 자세한 설명 4000자 이내

사용법: python3 scripts/verify_project.py   (PyYAML 필요: pip install pyyaml)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISCLAIMER = (
    "본 앱은 동행복권 공식 앱이 아니며, 공개된 당첨 통계를 바탕으로 번호를 생성하는 참고용 도구입니다. "
    "당첨을 보장하지 않습니다."
)

errors: list[str] = []
oks: list[str] = []


def check(cond: bool, ok_msg: str, err_msg: str) -> None:
    if cond:
        oks.append(ok_msg)
    else:
        errors.append(err_msg)


def main() -> int:
    # ---- www/index.html -------------------------------------------------
    html = (ROOT / "www" / "index.html").read_text(encoding="utf-8")
    check(DISCLAIMER in html, "www/index.html: 면책 문구 포함", "www/index.html: 면책 문구 누락")
    check("_platform" not in html, "www/index.html: 외부 _platform 참조 없음", "www/index.html: _platform 참조 남음")
    check('src="data.js"' in html, "www/index.html: data.js 로드", "www/index.html: data.js 로드 누락")
    check("assets/hero-bg.jpg" in html, "www/index.html: 히어로 배경 로컬 참조", "www/index.html: 히어로 배경 참조 누락")
    check((ROOT / "www" / "assets" / "hero-bg.jpg").is_file(), "www/assets/hero-bg.jpg 존재", "www/assets/hero-bg.jpg 없음")
    ext_html = html.replace("http://www.w3.org", "").replace(
        "https://easyhoo0825-sudo.github.io/lotto-picker-android/www/data.js", "").replace(
        "https://easyhoo0825-sudo.github.io/lotto-picker-android/www/shops.js", "")
    check("http://" not in ext_html and "https://" not in ext_html,
          "www/index.html: 외부 URL 은 허용된 Pages data.js·shops.js 둘뿐", "www/index.html: 허용 외 외부 URL 존재")

    # ---- 1.0.1: 인트로 · 상단 안전영역 · 브랜드 -------------------------
    check('viewport-fit=cover' in html, "www/index.html: viewport-fit=cover", "www/index.html: viewport-fit=cover 누락")
    check("--safe-area-inset-top" in html and "var(--safe-top)" in html,
          "www/index.html: 상단 safe-area 패딩(--safe-top)", "www/index.html: 상단 safe-area 패딩 누락")
    check('class="status-backdrop"' in html and "is-native-app" in html,
          "www/index.html: 상태 표시줄 배경(.status-backdrop)", "www/index.html: 상태 표시줄 배경 누락")
    check('id="intro"' in html and "intro-title" in html and "Seven Orbit" in html,
          "www/index.html: 인트로 스플래시 + Seven Orbit 브랜드", "www/index.html: 인트로/브랜드 누락")
    check("data:image/webp;base64," in html, "www/index.html: 골드 스피어 로고 인라인 포함", "www/index.html: 골드 스피어 로고 누락")
    check("<title>Seven Orbit - 로또 번호</title>" in html, "www/index.html: title Seven Orbit - 로또 번호", "www/index.html: title 불일치")

    # ---- 1.0.2: AC값 수정 · 모달 뒤로가기 처리 ---------------------------
    check("return count - (set.length - 1);" in html,
          "www/index.html: AC값 표준 공식(count - (n-1))", "www/index.html: AC값 공식 누락")
    check("sevenOrbitModal" in html and "history.pushState" in html and "popstate" in html,
          "www/index.html: 모달 히스토리(pushState/popstate)", "www/index.html: 모달 히스토리 처리 누락")
    check("window.__sevenOrbitCloseModalIfOpen" in html,
          "www/index.html: 네이티브 뒤로가기 헬퍼", "www/index.html: 네이티브 뒤로가기 헬퍼 누락")
    assets_html = ROOT / "android" / "app" / "src" / "main" / "assets" / "public" / "index.html"
    check(assets_html.is_file() and assets_html.read_text(encoding="utf-8") == html,
          "android assets/public/index.html 이 www/index.html 과 동일", "android assets/public/index.html 이 www/index.html 과 다름")
    gradle = (ROOT / "android" / "app" / "build.gradle").read_text(encoding="utf-8")
    check("versionCode 9" in gradle and 'versionName "1.0.8"' in gradle,
          "build.gradle: versionCode 9 / versionName 1.0.8", "build.gradle: 버전 1.0.8 아님")

    # ---- 1.0.3: 자동 업데이트 · 수동 회차 추가 -------------------------
    check("https://easyhoo0825-sudo.github.io/lotto-picker-android/www/data.js" in html
          and "parseDataJsText" in html and "data.json" not in html,
          "www/index.html: 온라인 자동 업데이트가 www/data.js 를 받아 JSON.parse", "www/index.html: 자동 업데이트 URL(www/data.js) 누락 또는 data.json 참조 남음")
    check("seven_orbit_lotto_data_cache_v1" in html and "seven_orbit_manual_rounds_v1" in html,
          "www/index.html: 자동 업데이트 캐시·수동 회차 저장 키", "www/index.html: 저장 키 누락")
    check("fetch(" in html and "AbortController" in html and "sanitizeOfficial" in html,
          "www/index.html: fetch + 스키마 검증 + 타임아웃", "www/index.html: 자동 업데이트 로직 누락")
    check("computeStatsFromRounds" in html and "manualSet" in html and "+ 회차 직접 추가" in html,
          "www/index.html: 수동 회차 병합·통계 재계산·입력 UI", "www/index.html: 수동 회차 기능 누락")
    check("eval(" not in html and "new Function" not in html,
          "www/index.html: 외부 실행 코드 없음(eval/new Function 미사용)", "www/index.html: eval/new Function 사용")
    data_json_path = ROOT / "data.json"
    if not data_json_path.is_file():
        errors.append("data.json 없음 (scripts/update_data.py --fetch 로 생성)")
    else:
        try:
            dj = json.loads(data_json_path.read_text(encoding="utf-8"))
            check(isinstance(dj.get("rounds"), list) and dj["rounds"][0]["r"] == dj.get("latestRound"),
                  f"data.json: latestRound {dj.get('latestRound')} · rounds {len(dj.get('rounds', []))}회차 정상",
                  "data.json: rounds/latestRound 구조 이상")
            check(isinstance(dj.get("stats"), list) and len(dj["stats"]) == 45,
                  "data.json: 1~45번 통계 45개", "data.json: stats 구조 이상")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"data.json 파싱 실패 — {exc}")

    # ---- 1.0.4: 내 번호 저장함 · 당첨 대조 · 실수령액 계산기 · QR 당첨 확인 ---
    check("lotto_saved_sets" in html and "addSavedSet" in html and "renderSavedList" in html,
          "www/index.html: 내 번호 저장함(lotto_saved_sets)", "www/index.html: 내 번호 저장함 누락")
    check("function judgeNumbers" in html and "최신 회차 기준 자동 대조" in html and "savedRoundInput" in html,
          "www/index.html: 자동 채점(judgeNumbers)·대조 회차 선택", "www/index.html: 당첨 대조 로직 누락")
    check("function calcNetPrize" in html and "PRIZE_TAX_FREE = 2000000" in html
          and "참고용, 실제 세액은 세법·감면에 따라 달라질 수 있음" in html,
          "www/index.html: 실수령액 계산기(200만원 비과세 기준)", "www/index.html: 실수령액 계산기 누락")
    check("function parseLottoQrPayload" in html and 'capture="environment"' in html
          and 'id="qrCameraInput"' in html and "decodeQrFromImage" in html,
          "www/index.html: QR 당첨 확인(사진 입력 + 페이로드 파싱)", "www/index.html: QR 당첨 확인 누락")
    check('src="qr-decoder.js"' in html and (ROOT / "www" / "qr-decoder.js").is_file(),
          "www/index.html: 벤더링한 qr-decoder.js 로드", "www/index.html: qr-decoder.js 로드 누락")
    qr_decoder_path = ROOT / "www" / "qr-decoder.js"
    if qr_decoder_path.is_file():
        qr_decoder = qr_decoder_path.read_text(encoding="utf-8")
        check("jsQR 1.4.0" in qr_decoder and "Apache License" in qr_decoder and "jsQR" in qr_decoder,
              "www/qr-decoder.js: jsQR 1.4.0 + Apache-2.0 라이선스 고지", "www/qr-decoder.js: 라이선스 고지 누락")
    manifest_xml = (ROOT / "android" / "app" / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
    check("android.permission.CAMERA" not in manifest_xml,
          "AndroidManifest.xml: 카메라 권한 미선언(사진 선택만 사용)", "AndroidManifest.xml: CAMERA 권한이 추가됨")

    # ---- 1.0.5: 홈 화면 위젯 · 로또 구매 리마인더 · 온라인 갱신 www/data.js ----
    java_dir = ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "junipapa" / "lottopicker"
    for jf in ("SevenOrbitNativePlugin.java", "SevenOrbitWidgetProvider.java", "ReminderScheduler.java",
               "ReminderReceiver.java", "ReminderBootReceiver.java"):
        check((java_dir / jf).is_file(), f"java: {jf} 존재", f"java: {jf} 누락")
    native_plugin = (java_dir / "SevenOrbitNativePlugin.java").read_text(encoding="utf-8")
    check('name = "SevenOrbitNative"' in native_plugin and "syncWidget" in native_plugin
          and "syncReminders" in native_plugin and "requestNotificationPermission" in native_plugin,
          "SevenOrbitNativePlugin.java: syncWidget/syncReminders/알림 권한 메서드", "SevenOrbitNativePlugin.java: 메서드 누락")
    main_activity_src = (java_dir / "MainActivity.java").read_text(encoding="utf-8")
    check("registerPlugin(SevenOrbitNativePlugin.class)" in main_activity_src,
          "MainActivity.java: registerPlugin(SevenOrbitNativePlugin.class)", "MainActivity.java: 플러그인 등록 누락")
    check("android.permission.POST_NOTIFICATIONS" in manifest_xml
          and "android.permission.RECEIVE_BOOT_COMPLETED" in manifest_xml,
          "AndroidManifest.xml: POST_NOTIFICATIONS + RECEIVE_BOOT_COMPLETED", "AndroidManifest.xml: 알림/부팅 권한 누락")
    check(".SevenOrbitWidgetProvider" in manifest_xml and "android.appwidget.action.APPWIDGET_UPDATE" in manifest_xml,
          "AndroidManifest.xml: 앱위젯 receiver", "AndroidManifest.xml: 앱위젯 receiver 누락")
    check(".ReminderReceiver" in manifest_xml and ".ReminderBootReceiver" in manifest_xml
          and "android.intent.action.BOOT_COMPLETED" in manifest_xml,
          "AndroidManifest.xml: 리마인더 receiver + 부팅 receiver", "AndroidManifest.xml: 리마인더 receiver 누락")
    for rel in ("layout/widget_seven_orbit.xml", "xml/seven_orbit_widget_info.xml",
                "drawable/ball_yellow.xml", "drawable/ic_stat_lotto.xml"):
        check((ROOT / "android" / "app" / "src" / "main" / "res" / rel).is_file(),
              f"res: {rel} 존재", f"res: {rel} 누락")
    check("SevenOrbitNative" in html and "lotto_widget_set_id" in html and "위젯에 표시" in html,
          "www/index.html: 위젯 대표 번호 동기화(syncWidget)", "www/index.html: 위젯 동기화 누락")
    check("lotto_reminders" in html and "이번 주 로또 사세요" in html and "17:20" in html
          and "REMIND_SEED_KEY" in html,
          "www/index.html: 리마인더 설정(lotto_reminders, 기본값 금 17:20)", "www/index.html: 리마인더 설정 누락")
    check("syncReminders" in html and "requestNotificationPermission" in html and "토요일은 저녁 8시" in html,
          "www/index.html: 리마인더 네이티브 연동·토요일 마감 안내", "www/index.html: 리마인더 연동 누락")

    # ---- 1.0.8: 판매점 찾기 · 1등 배출 표시 ----
    check('src="shops.js"' in html and (ROOT / "www" / "shops.js").is_file(),
          "www/index.html: shops.js 로드 + 파일 존재", "www/index.html: shops.js 로드/파일 누락")
    assets_shops = assets_html.parent / "shops.js"
    shops_path = ROOT / "www" / "shops.js"
    check(assets_shops.is_file() and shops_path.is_file()
          and assets_shops.read_bytes() == shops_path.read_bytes(),
          "android assets/public/shops.js 가 www/shops.js 와 동일", "android assets/public/shops.js 가 www/shops.js 와 다름")
    check('id="tab-shop"' in html and 'id="panel-shop"' in html and 'aria-controls="panel-shop"' in html,
          "www/index.html: 판매점 탭(tab-shop) + 패널(panel-shop)", "www/index.html: 판매점 탭/패널 누락")
    check("TAB_ORDER = ['rec', 'stats', 'saved', 'alert', 'shop']" in html,
          "www/index.html: 탭 순서에 판매점 포함(5개 탭)", "www/index.html: 탭 순서에 판매점 누락")
    check("내 위치로 가까운 판매점 찾기" in html and "동 이름·주소" in html and "shopQuery" in html
          and "shopSearchBtn" in html,
          "www/index.html: 위치 찾기·동/주소 검색 두 갈래 입력", "www/index.html: 판매점 찾기 입력 누락")
    check("function sanitizeShops" in html and "function searchShops" in html and "function distanceMeters" in html
          and "function formatShopDistance" in html and "function renderShopResults" in html
          and "function requestShopLocation" in html,
          "www/index.html: 판매점 검증·검색·거리 계산·렌더·위치 요청 함수", "www/index.html: 판매점 로직 함수 누락")
    check("navigator.geolocation.getCurrentPosition" in html and "enableHighAccuracy: false" in html,
          "www/index.html: 위치는 버튼을 눌렀을 때만(대략 위치) 요청", "www/index.html: 위치 요청 로직 누락")
    check("shopLoc = { lat: c.latitude, lng: c.longitude }" in html
          and "seven_orbit_shops_cache_v1" in html
          and "writeStore(SHOPS_CACHE_KEY, JSON.stringify(data))" in html
          and "JSON.stringify(shopLoc" not in html,
          "www/index.html: 위치는 메모리에만 두고 저장하지 않음(캐시는 판매점 목록만)",
          "www/index.html: 위치 저장 또는 판매점 캐시 로직 이상")
    check("1등 배출" in html and "1등 배출만" in html and "1등 배출순" in html and "shop-badge" in html,
          "www/index.html: 1등 배출 배지·1등 배출순 정렬·1등 배출만 필터", "www/index.html: 1등 배출 표시 누락")
    check("1등 배출이 많다고 당첨 확률이 높아지는 것은 아니며" in html and "당첨을 보장하지도 않아요" in html,
          "www/index.html: 1등 배출 참고용 안내 문구", "www/index.html: 1등 배출 안내 문구 누락")
    check("위치는 저장하거나 어디로도 보내지 않아요" in html and "위치 권한이 허용되지 않았어요" in html,
          "www/index.html: 위치 권한 설명·거부 시 검색 안내", "www/index.html: 위치 권한 안내 문구 누락")
    manifest_loc = ("android.permission.ACCESS_COARSE_LOCATION" in manifest_xml
                    and "android.permission.ACCESS_FINE_LOCATION" in manifest_xml)
    check(manifest_loc, "AndroidManifest.xml: ACCESS_COARSE_LOCATION + ACCESS_FINE_LOCATION",
          "AndroidManifest.xml: 위치 권한 누락")
    update_shops_py = ROOT / "scripts" / "update_shops.py"
    check(update_shops_py.is_file(), "scripts/update_shops.py 존재", "scripts/update_shops.py 누락")
    if update_shops_py.is_file():
        usp = update_shops_py.read_text(encoding="utf-8")
        check("--fetch" in usp and "--backfill" in usp and "--refresh-shops" in usp and "--chunk-limit" in usp
              and "selectLtWnShp.do" in usp and "selectLtShp.do" in usp,
              "update_shops.py: 증분(--fetch)·과거 수집(--backfill)·재수집(--refresh-shops)·이어받기(--chunk-limit)",
              "update_shops.py: 필수 옵션/API 누락")
        try:
            compile(usp, str(update_shops_py), "exec")
            oks.append("update_shops.py: 파이썬 문법 통과")
        except SyntaxError as exc:
            errors.append(f"update_shops.py: 문법 오류 — {exc}")
    if shops_path.is_file():
        shops_js = shops_path.read_text(encoding="utf-8")
        sm = re.search(r"window\.LOTTO_SHOPS\s*=\s*(\{.*\})\s*;", shops_js, re.S)
        if not sm:
            errors.append("www/shops.js: window.LOTTO_SHOPS 객체를 찾지 못함")
        else:
            sd = json.loads(sm.group(1))
            sw = sd.get("shops") or []
            ok_rows = all(isinstance(r, list) and len(r) == 7 for r in sw)
            ok_coord = all(isinstance(r[3], (int, float)) and isinstance(r[4], (int, float))
                           and 33 <= r[3] <= 39 and 124 <= r[4] <= 132 for r in sw) if ok_rows and sw else False
            ids = [r[0] for r in sw] if ok_rows else []
            win_shops = sum(1 for r in sw if isinstance(r[5], int) and r[5] > 0) if ok_rows else 0
            max_win = max((r[5] for r in sw), default=0) if ok_rows else 0
            check(ok_rows and ok_coord and len(sw) >= 8000 and len(set(ids)) == len(ids),
                  f"www/shops.js: 판매점 {len(sw):,}곳 · 행 구조/좌표/ID 중복 정상",
                  "www/shops.js: 판매점 행 구조·좌표·ID 이상")
            check(sd.get("winFrom") == 262 and isinstance(sd.get("winTo"), int) and sd["winTo"] >= 1256,
                  f"www/shops.js: 1등 배출 집계 {sd.get('winFrom')}~{sd.get('winTo')}회", "www/shops.js: 1등 배출 회차 범위 이상")
            wr = sd.get("winRounds") or []
            wc = sd.get("winRoundCounts") or []
            check(len(wr) == len(wc) == sd["winTo"] - sd["winFrom"] + 1
                  and wr and wr[0] == 262 and wr[-1] == sd["winTo"],
                  f"www/shops.js: 회차별 배출 기록 {len(wr)}회차 정상", "www/shops.js: winRounds/winRoundCounts 이상")
            check(win_shops >= 1000 and max_win >= 10,
                  f"www/shops.js: 1등 배출 판매점 {win_shops:,}곳 · 최다 {max_win}회", "www/shops.js: 1등 배출 집계 이상")
            check("동행복권" in (sd.get("source") or "") and "당첨 확률" in (sd.get("license") or ""),
                  "www/shops.js: 출처·참고용 안내 문구 포함", "www/shops.js: 출처/라이선스 문구 누락")

    # ---- 1.0.6: 제외수 · 과거 회차 이력/미수령 · 당첨 기록장 · 공유 · 아몰랑 랜덤 · 샀어요 ----
    check("lotto_excluded" in html and "MAX_EXCLUDED = 10" in html and "제외수" in html,
          "www/index.html: 제외수(최대 10개, lotto_excluded)", "www/index.html: 제외수 기능 누락")
    check("아몰랑! 그냥 랜덤으로 받을래" in html and "function drawPureRandom" in html and "randomAgainBtn" in html,
          "www/index.html: 아몰랑 랜덤 버튼", "www/index.html: 아몰랑 랜덤 버튼 누락")
    check("function shareNumbers" in html and "navigator.share" in html and "navigator.clipboard" in html,
          "www/index.html: 번호 공유(Web Share → 클립보드)", "www/index.html: 번호 공유 누락")
    check("function computeSavedHistory" in html and "미수령 당첨금 합계" in html
          and "당첨 기록에 저장" in html and "기한 지남" in html and "지급기한" in html,
          "www/index.html: 과거 회차 이력·미수령 당첨금·기한 표시", "www/index.html: 과거 회차 이력/미수령 누락")
    check("seven_orbit_win_history_v1" in html and "function renderWinHistory" in html
          and "미수령만" in html and "교환완료" in html and "모아 둔 당첨금 합계" in html,
          "www/index.html: 당첨 기록장(미수령·교환완료·미수령 필터)", "www/index.html: 당첨 기록장 누락")
    check("직전 번호 다시 보기" in html and "lotto_last_draw_v1" in html and "lotto_prev_draw_v1" in html
          and "function recordDraw" in html and "prevDrawBtn" in html,
          "www/index.html: 직전 번호 다시 보기(번호 6개+보너스·시각 로컬 저장)",
          "www/index.html: 직전 번호 다시 보기 누락")
    check("lotto_bought_weeks" in html and "이번 주 샀어요" in html and "이번 주 안 산 주" in html,
          "www/index.html: 이번 주 '샀어요' 체크", "www/index.html: '샀어요' 체크 누락")
    reminder_receiver = (java_dir / "ReminderReceiver.java").read_text(encoding="utf-8")
    reminder_scheduler = (java_dir / "ReminderScheduler.java").read_text(encoding="utf-8")
    widget_provider = (java_dir / "SevenOrbitWidgetProvider.java").read_text(encoding="utf-8")
    check("ACTION_BOUGHT" in reminder_receiver and "샀어요" in reminder_receiver and "addAction" in reminder_receiver,
          "ReminderReceiver.java: 알림 '샀어요' 액션", "ReminderReceiver.java: '샀어요' 액션 누락")
    check("KEY_BOUGHT" in reminder_scheduler and "upcomingDrawDay" in reminder_scheduler,
          "ReminderScheduler.java: 샀어요 주차 건너뛰기", "ReminderScheduler.java: 샀어요 주차 처리 누락")
    check("KEY_BOUGHT" in widget_provider and "이번 주 샀어요" in widget_provider,
          "SevenOrbitWidgetProvider.java: 위젯에 '이번 주 샀어요' 표시", "SevenOrbitWidgetProvider.java: 샀어요 위젯 표시 누락")

    # ---- www/data.js ----------------------------------------------------
    data_js = (ROOT / "www" / "data.js").read_text(encoding="utf-8")
    m = re.search(r"window\.LOTTO_DATA\s*=\s*(\{.*\})\s*;", data_js, re.S)
    if not m:
        errors.append("www/data.js: window.LOTTO_DATA 객체를 찾지 못함")
    else:
        data = json.loads(m.group(1))
        nums = [s["no"] for s in data["stats"]]
        check(nums == list(range(1, 46)) and len(data["latestNumbers"]) == 6,
              f"www/data.js: {data['latestRound']}회 기준 1~45번 통계 45개 정상",
              "www/data.js: 통계 구조 이상")
        check(1 <= data["latestBonus"] <= 45 and all(1 <= n <= 45 for n in data["latestNumbers"]),
              "www/data.js: 최신 당첨번호 유효", "www/data.js: 최신 당첨번호 범위 오류")

    # ---- capacitor.config.json / package.json ---------------------------
    cap = json.loads((ROOT / "capacitor.config.json").read_text(encoding="utf-8"))
    check(cap.get("appId") == "com.junipapa.lottopicker", "capacitor.config.json: appId", "capacitor.config.json: appId 불일치")
    check(cap.get("appName") == "Seven Orbit", "capacitor.config.json: appName", "capacitor.config.json: appName 불일치")
    check(cap.get("webDir") == "www", "capacitor.config.json: webDir", "capacitor.config.json: webDir 불일치")

    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    check(pkg.get("version") == "1.0.8", "package.json: version 1.0.8", "package.json: version 불일치")
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    for name in ("@capacitor/core", "@capacitor/cli", "@capacitor/android"):
        check(name in deps, f"package.json: {name} 포함", f"package.json: {name} 누락")
    check("@capacitor-community/admob" not in deps,
          "package.json: AdMob 플러그인 미설치(현재 빌드에 불필요)",
          "package.json: AdMob 플러그인이 설치되어 빌드 조건이 달라짐")

    # ---- workflows ------------------------------------------------------
    try:
        import yaml  # type: ignore
    except Exception:  # noqa: BLE001
        errors.append("PyYAML 미설치 — pip install pyyaml 후 다시 실행")
    else:
        for wf_name in ("build-aab.yml", "update-data.yml"):
            wf = ROOT / ".github" / "workflows" / wf_name
            if not wf.is_file():
                errors.append(f"워크플로 누락: {wf_name}")
                continue
            text = wf.read_text(encoding="utf-8")
            try:
                doc = yaml.safe_load(text)
                check(isinstance(doc, dict) and "jobs" in doc, f".github/workflows/{wf_name}: YAML 유효", f"{wf_name}: YAML 이상")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{wf_name}: YAML 파싱 실패 — {exc}")
                continue
            if wf_name == "build-aab.yml":
                check("ubuntu-latest" in text, "build-aab.yml: ubuntu-latest", "build-aab.yml: ubuntu-latest 누락")
                check("npx cap sync android" in text and "npx cap add android" in text,
                      "build-aab.yml: cap sync/add android", "build-aab.yml: cap sync/add 누락")
                check("bundleRelease" in text and "assembleRelease" in text,
                      "build-aab.yml: bundleRelease + assembleRelease", "build-aab.yml: gradle 태스크 누락")
                for sec in ("KEYSTORE_BASE64", "KEYSTORE_PASSWORD", "KEY_ALIAS", "KEY_PASSWORD"):
                    check(sec in text, f"build-aab.yml: {sec} 처리", f"build-aab.yml: {sec} 누락")
                check("actions/upload-artifact" in text, "build-aab.yml: 아티팩트 업로드", "build-aab.yml: 아티팩트 업로드 누락")
            else:
                check("cron:" in text and "update_data.py --fetch" in text,
                      "update-data.yml: 주간 스케줄 + data.js 갱신", "update-data.yml: 스케줄/갱신 단계 누락")

    # ---- store assets ---------------------------------------------------
    from PIL import Image

    icon = Image.open(ROOT / "store" / "icon_512.png")
    check(icon.size == (512, 512) and icon.mode == "RGB", f"store/icon_512.png: {icon.size} {icon.mode}",
          f"store/icon_512.png 규격 오류: {icon.size} {icon.mode}")
    feat = Image.open(ROOT / "store" / "feature_graphic_1024x500.png")
    check(feat.size == (1024, 500), f"store/feature_graphic_1024x500.png: {feat.size}",
          f"feature_graphic 규격 오류: {feat.size}")
    check((ROOT / "store" / "icon_512.png").stat().st_size < 1024 * 1024, "icon_512.png < 1MB", "icon_512.png 1MB 초과")

    policy = (ROOT / "store" / "privacy-policy.html").read_text(encoding="utf-8")
    for needle in ("개인정보처리방침", "localStorage", "수집하지 않", "com.junipapa.lottopicker", "2026년 12월 19일"):
        check(needle in policy, f"privacy-policy.html: '{needle}' 포함", f"privacy-policy.html: '{needle}' 누락")
    for needle in ("ACCESS_COARSE_LOCATION", "ACCESS_FINE_LOCATION", "내 위치로 가까운 판매점 찾기",
                   "저장하거나 외부로 전송하지 않", "seven_orbit_shops_cache_v1", "동 이름·주소 검색"):
        check(needle in policy, f"privacy-policy.html(1.0.8): '{needle}' 포함", f"privacy-policy.html(1.0.8): '{needle}' 누락")

    # ---- store_listing.md ------------------------------------------------
    listing = (ROOT / "store" / "store_listing.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```\n(.*?)\n```", listing, re.S)
    content_blocks = [b for b in blocks if not b.lstrip().startswith(("{", "#"))]
    check(len(content_blocks) >= 3, "store_listing.md: 설명 블록 3개 확인", "store_listing.md: 설명 블록 부족")
    if len(content_blocks) >= 3:
        short_desc = content_blocks[0].strip()
        alt_short = content_blocks[1].strip()
        full_desc = max(content_blocks, key=len).strip()
        check(len(short_desc) <= 80, f"간단 설명 {len(short_desc)}자 (≤80)", f"간단 설명 {len(short_desc)}자 — 80자 초과")
        check(len(alt_short) <= 80, f"대체 간단 설명 {len(alt_short)}자 (≤80)", f"대체 간단 설명 {len(alt_short)}자 — 80자 초과")
        check(len(full_desc) <= 4000, f"자세한 설명 {len(full_desc)}자 (≤4000)", f"자세한 설명 {len(full_desc)}자 — 4000자 초과")
        check(DISCLAIMER in full_desc, "자세한 설명: 면책 문구 포함", "자세한 설명: 면책 문구 누락")
    name_match = re.search(r"앱 이름 \(최대 30자\) \| \*\*(.+?)\*\*", listing)
    if name_match:
        app_name = name_match.group(1)
        check(len(app_name) <= 30, f"앱 이름 '{app_name}' {len(app_name)}자 (≤30)", f"앱 이름 초과: {len(app_name)}자")
    else:
        errors.append("store_listing.md: 앱 이름을 찾지 못함")

    check("1212회" in listing and "미수령" in listing and "샀어요" in listing and "리마인더" in listing,
          "store_listing.md: 미수령 당첨금·기록장·리마인더·샀어요 홍보 문구", "store_listing.md: 1.0.6 홍보 문구 누락")
    check("1.0.8" in listing, "store_listing.md: 버전 1.0.8 표기", "store_listing.md: 버전 1.0.8 표기 누락")
    check("판매점" in listing and "1등 배출" in listing and "내 위치로 가까운 판매점 찾기" in listing
          and "거리순" in listing,
          "store_listing.md: 판매점 찾기·거리순·1등 배출 홍보 문구", "store_listing.md: 1.0.8 판매점 홍보 문구 누락")
    check("인앱 결제 없음" in listing, "store_listing.md: '무료 · 인앱 결제 없음' 표기", "store_listing.md: 무료 표기 누락")
    shots_dir = ROOT / "store" / "screenshots"
    shot_names = ["01_random.png", "02_saved.png", "03_history.png", "04_winbook.png",
                  "05_qr.png", "06_calc.png", "07_remind.png", "08_bought.png"]
    check(all((shots_dir / n).exists() for n in shot_names),
          "store/screenshots: 스토어 스크린샷 8장", "store/screenshots: 스크린샷 파일 누락")
    check((ROOT / "store" / "feature_graphic_1024x500_v1_0_6.png").exists(),
          "store: 피처 그래픽 v1.0.6 (1024x500)", "store: 피처 그래픽 v1.0.6 누락")
    check(not (ROOT / "store" / "shots-harness").exists() and not (ROOT / "store" / "_shots").exists(),
          "store: 임시 촬영 하네스 제거됨", "store: 임시 촬영 하네스가 남아 있음")

    # ---- Android 네이티브 (edge-to-edge 인셋 + 뒤로가기) ------------------
    main_java = (ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "junipapa" / "lottopicker" / "MainActivity.java").read_text(encoding="utf-8")
    check("setDecorFitsSystemWindows(window, false)" in main_java and "setAppearanceLightStatusBars(false)" in main_java,
          "MainActivity.java: edge-to-edge + 밝은 상태 표시줄 아이콘", "MainActivity.java: 인셋/아이콘 설정 누락")
    check("OnBackPressedCallback" in main_java and "getOnBackPressedDispatcher().addCallback" in main_java
          and "__sevenOrbitCloseModalIfOpen" in main_java,
          "MainActivity.java: 뒤로가기 콜백(모달만 닫기)", "MainActivity.java: 뒤로가기 콜백 누락")
    check(cap.get("plugins", {}).get("SystemBars", {}).get("style") == "DARK",
          "capacitor.config.json: SystemBars DARK", "capacitor.config.json: SystemBars 설정 누락")
    strings = (ROOT / "android" / "app" / "src" / "main" / "res" / "values" / "strings.xml").read_text(encoding="utf-8")
    check('<string name="app_name">Seven Orbit</string>' in strings, "strings.xml: app_name Seven Orbit", "strings.xml: app_name 불일치")
    check((ROOT / "store" / "icon_512_v1_backup.png").is_file(), "store/icon_512_v1_backup.png 백업 존재", "store/icon_512_v1_backup.png 누락")

    # ---- 결과 ------------------------------------------------------------
    for line in oks:
        print(f"  [OK] {line}")
    for line in errors:
        print(f"  [FAIL] {line}")
    print(f"\n통과 {len(oks)} / 실패 {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
