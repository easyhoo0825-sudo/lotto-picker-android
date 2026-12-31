# Seven Orbit - 로또 번호 — Google Play Android 빌드 프로젝트

「로또 번호 추천기」 미니앱(`mini-apps/lotto-picker`)을 **Capacitor Android 프로젝트**로 감싸서
GitHub Actions 에서 서명된 `.aab`(Google Play 업로드용)와 `.apk`(테스트 설치용)를 클라우드 빌드하고,
스토어 등록에 필요한 에셋을 함께 모아 둔 폴더입니다.

- 패키지명: `com.junipapa.lottopicker`
- 앱 이름: `Seven Orbit` (스토어 등록명 `Seven Orbit - 로또 번호`)
- 버전: `1.0.10` (versionCode `11`) — 1.0.10에서 하단 「업데이트 내역」 화면(버전별 날짜·바뀐 점, 현재 버전 표시 · `www/release-notes.js`)과 Play Console 용 버전별 릴리스 노트(`store/release-notes/`)를 추가하고, 「판매점」 카드마다 **「지도에서 보기」**(네이버 지도 공개 검색 링크) · **「전화로 확인」**(`tel:` 링크, 전화번호 있는 3,595곳만) 버튼 추가, `shops.js` 판매점 행에 전화번호(8번째 칸) 추가 / 1.0.9: 「알림」 탭에 **토요일 당첨 결과 알림** 추가(저장해 둔 번호·QR로 찍어 저장한 용지의 당첨 등수·당첨금·축하 문구를 토요일 밤에 알려 줌 · 2·3등 변동 당첨금과 최근 10회 평균, 금액대 랜덤 멘트) / QR 게임별 자동·반자동·수동 선택(선택 사항) / v1.0.8 입력·계산 이중 점검에서 나온 버그 수정(수동 회차 건너뛰기 방지·공식 데이터 무결성 검증 강화·필터 변경 시 직전 번호 스냅샷·저장 번호 이력 캐시 무효화·판매점 검색 정규화·초성 검색) / GPS 없는 기기도 설치되도록 위치 기능 선택 사양화 / 1.0.8: 「판매점」 탭 (내 위치 기준 거리순 · 동 이름·주소 검색 · 1등 배출 표시) / 1.0.7: 직전 번호 다시 보기 / 1.0.6: 제외수·과거 회차 이력/미수령 당첨금·당첨 기록장·번호 공유·아몰랑 랜덤 버튼·리마인더 “샀어요” 체크 (1.0.5: 홈 화면 위젯·구매 리마인더·온라인 갱신 www/data.js 전환 / 1.0.4: 저장함·당첨 대조·실수령액 계산기·QR / 1.0.3: 자동 업데이트 + 수동 회차)
- 앱 아이콘/스플래시/히어로 배경: `scripts/make_assets.py` 로 재생성 가능

> 본 앱은 동행복권 공식 앱이 아니며, 공개된 당첨 통계를 바탕으로 번호를 생성하는 참고용 도구입니다. 당첨을 보장하지 않습니다.

---

## 1. 툴체인 버전과 Play 정책 (중요)

| 항목 | 이 프로젝트 | 비고 |
| --- | --- | --- |
| Capacitor | **8.7.1** (`@capacitor/core`, `cli`, `android`) | |
| Node.js | **22** (최소 22, `engines.node >=22`) | Capacitor 8 필수 조건 |
| JDK | **21** (Temurin) | Capacitor 8 / AGP 8.13 필수 조건 |
| Android SDK | compileSdk / targetSdk **36** (Android 16), minSdk 24 | |
| Gradle / AGP | 8.14.3 / 8.13.0 | Capacitor 8 템플릿 기본값 |

**왜 요청받은 "Node 20 + Java 17"이 아닌가?**
Google Play 는 **2026-08-31 부터 새 앱과 업데이트에 targetSdkVersion 36(Android 16) 이상**을 요구합니다
([Play 정책](https://support.google.com/googleplay/android-developer/answer/11926878)).
Node 20 + Java 17 조합은 Capacitor 6(targetSdk 34)에 해당하는데, Capacitor 6 `.aab` 는 Play Console 업로드 자체가 거부됩니다.
그래서 Play 에 실제로 제출 가능한 **Capacitor 8(targetSdk 36) + Node 22 + JDK 21** 조합으로 구성했습니다.
(구버전 툴체인으로 빌드만 확인하고 싶다면 `package.json` 을 `6.2.4` 로, 워크플로의 node/java 를 20/17 로, `android/variables.gradle` 을 34 로 되돌리면 되지만 Play 업로드는 불가능합니다.)

---

## 2. 폴더 구조

```
android-lotto-app/
├── www/                              # Capacitor WebView 에 들어가는 앱 본체
│   ├── index.html                    # 앱 화면 (추천 조합 · 통계 · 내 번호/당첨 대조/계산기/QR, 자동 업데이트·수동 회차 포함)
│   ├── qr-decoder.js                 # QR 디코더 — jsQR 1.4.0 벤더링(Apache-2.0, 라이선스 전문 주석 포함)
│   ├── data.js                       # 1~1256회 기준 1~45번 통계 (오프라인 내장 데이터, 주간 자동 갱신 대상)
│   ├── shops.js                      # 전국 복권판매점 9,008곳 + 1등 배출 횟수 + 전화번호(3,595곳) (동행복권 공개 목록, scripts/update_shops.py 생성)
│   ├── release-notes.js              # 버전별 업데이트 내역(최신순 · 날짜는 git 커밋 날짜) — 앱 「업데이트 내역」 화면용
│   └── assets/hero-bg.jpg            # 상단 히어로 배경 (기존 _platform 이미지 대체)
├── data.json                         # GitHub Pages 루트 순수 JSON (www/data.js 와 같은 내용의 대체 데이터 — 주간 워크플로는 www/data.js 만 커밋함)
├── package.json / package-lock.json  # @capacitor/{core,cli,android} 8.7.1
├── capacitor.config.json             # appId com.junipapa.lottopicker / appName Seven Orbit / webDir www
├── android/                          # `npx cap add android` 로 생성한 네이티브 프로젝트 (커밋 대상)
│   ├── variables.gradle              # minSdk 24 / compileSdk 36 / targetSdk 36
│   ├── app/build.gradle              # 릴리스 서명(keystore.properties 있으면 release, 없으면 debug), versionName 1.0.10
│   └── app/src/main/java/com/junipapa/lottopicker/
│       ├── MainActivity.java         # 플러그인 등록(registerPlugin), 인셋·뒤로가기
│       ├── SevenOrbitNativePlugin.java   # Java 로 직접 만든 Capacitor 플러그인(위젯·리마인더·토요일 결과 알림 다리)
│       ├── SevenOrbitWidgetProvider.java # 홈 화면 위젯(저장 대표 번호 표시)
│       ├── ReminderScheduler/ReminderReceiver/ReminderBootReceiver.java  # 구매 리마인더 알림 (부트 리시버는 결과 알림도 재예약)
│       └── ResultAlertScheduler/ResultAlertReceiver/ResultAlertEngine.java  # 토요일 당첨 결과 알림 (AlarmManager + data.json 대조·알림)
├── scripts/
│   ├── update_data.py                # 공식 API → www/data.js + data.json 주간 갱신 (--fetch)
│   ├── update_shops.py               # 동행복권 공개 판매점 목록·회차별 1등 배출 → www/shops.js (--fetch 주간 증분)
│   ├── make_assets.py                # 아이콘·피처그래픽·히어로 배경·런처아이콘·스플래시 생성
│   └── verify_project.py             # 산출물 자체 점검 (문구·규격·YAML·글자수)
├── .github/workflows/
│   ├── build-aab.yml                 # Node 22 + JDK 21 + Android SDK 36 → bundleRelease + assembleRelease → 아티팩트 업로드
│   └── update-data.yml               # 매주 토요일 22:30 KST www/data.js 자동 갱신 + 커밋 + 빌드 트리거(data.json 도 함께 커밋하려면 워크플로 권한으로 패치 적용)
├── store/                            # 스토어 등록 에셋
│   ├── privacy-policy.html           # 개인정보처리방침 (GitHub Pages 바로 호스팅 가능)
│   ├── icon_512.png                  # 512×512 앱 아이콘
│   ├── feature_graphic_1024x500.png  # 1024×500 피처 그래픽
│   ├── icon_1024_master.png          # 1024×1024 원본
│   ├── release-notes/                # Play Console 「새로운 기능」 버전별 릴리스 노트(v1.0.3~v1.0.10, 각 500자 이하) + 작성 규칙 README
│   └── store_listing.md              # 앱 이름·설명·카테고리·등급/데이터 보안 답변 가이드
└── docs/ADMOB.md                     # 나중에 AdMob 붙일 때 따라 할 가이드 (현재는 미연동)
```

`android/app/src/main/assets/public/`(복사된 웹 자산), `android/capacitor-cordova-android-plugins/` 등은
`cap sync` 로 매번 다시 만들어지며 `.gitignore` 처리되어 있습니다.

---

## 3. 로컬에서 빌드하기

준비물: Node 22+, JDK 21, Android SDK Platform 36 + Build-Tools 36.0.0 (Android Studio Otter 이상 권장)

```bash
npm ci
npx cap sync android                     # www 변경분을 android/ 로 복사

cd android
./gradlew bundleRelease assembleRelease  # 또는 프로젝트 루트에서 npm run build:aab / npm run build:apk
```

산출물:

- `android/app/build/outputs/bundle/release/app-release.aab`
- `android/app/build/outputs/apk/release/app-release.apk`

로컬에 `android/keystore.properties` 가 없으면 **디버그 키로 서명**됩니다(테스트 설치용, Play 업로드 불가).
릴리스 서명은 아래 4번처럼 Secrets(또는 로컬 `android/keystore.properties`)로 넣습니다.

> **로컬 메모리 부족 시**: RAM 4GB 이하 환경에서 `Gradle build daemon disappeared` / `insufficient memory` 로 실패하면
> `./gradlew bundleRelease assembleRelease --no-daemon --max-workers=1 -Dorg.gradle.jvmargs="-Xmx1024m -XX:MaxMetaspaceSize=512m"` 로 실행하세요.
> (GitHub Actions 의 `ubuntu-latest` 는 RAM 이 넉넉해 기본 설정으로 빌드됩니다.)

### 검증 기록 (2026-12-19, 이 환경에서 실제 실행)

- `www/index.html`: Node `--check` 문법 통과, HTML 태그 밸런스 OK, jsdom 스모크 테스트에서 1255회 기준 당첨번호 7개·추천 3섹션×5조합·통계 45행·필터 토글(localStorage 저장)·탭 전환·다시 뽑기 모두 정상, JS 오류 0
- `scripts/update_data.py --fetch`: 동행복권 API 호출 성공(1255회, 2026-12-19), 기존 `data.js` 와 동일 내용 확인
- 워크플로 2종: PyYAML 파싱 OK
- **Android 실제 빌드**(JDK 21.0.13 + Android SDK Platform 36 / Build-Tools 36.0.0): `./gradlew bundleRelease assembleRelease` 성공
  → `app-release.aab` 3.4MB / `app-release.apk` 3.6MB, `package=com.junipapa.lottopicker`, `versionName=1.0.0`, `targetSdkVersion=36`, 앱 라벨 `로또 번호 추천기`
  → 키스토어 미설정 시 Android Debug 인증서 서명(테스트용), 테스트 키스토어(`keystore.properties`) 설정 시 해당 인증서로 AAB·APK 모두 서명됨을 확인
  → APK 내부 `assets/public/index.html` 에 면책 문구, `data.js`, `assets/hero-bg.jpg` 포함 확인
- `scripts/verify_project.py`: 40개 검사 전부 통과

---

## 4. GitHub Actions 빌드 & 서명 Secrets

### 4-1. 저장소 푸시

```bash
cd android-lotto-app
git init -b main
git add .
git commit -m "feat: lotto picker Android build project for Google Play"
git remote add origin https://github.com/<github-id>/<repo>.git
git push -u origin main
```

`main`(또는 `master`)에 푸시하거나 Actions 탭에서 수동 실행하면 `Build Android AAB / APK` 워크플로가 돕니다.

### 4-2. 업로드 키스토어 만들기 (한 번만)

```bash
keytool -genkeypair -v -keystore upload-keystore.jks -alias upload \
  -keyalg RSA -keysize 2048 -validity 10000
# 질문에 비밀번호/이름 등을 입력 (비밀번호는 따로 안전하게 보관)

# base64 문자열로 변환
base64 -w0 upload-keystore.jks > keystore.b64      # macOS: base64 -i upload-keystore.jks -o keystore.b64
```

> `.jks` 와 비밀번호는 절대 저장소에 커밋하지 마세요. Play Console → **설정 → 앱 서명**에서 Play App Signing 을 쓰면 이 키는 "업로드 키"가 됩니다.
> 업로드 키를 잃어버리면 Play Console 에서 재설정을 요청할 수 있지만 시간이 걸리니 백업해 두세요.

### 4-3. GitHub Secrets 등록

저장소 → **Settings → Secrets and variables → Actions → New repository secret**

| Secret 이름 | 값 |
| --- | --- |
| `KEYSTORE_BASE64` | `keystore.b64` 파일 내용 전체 |
| `KEYSTORE_PASSWORD` | 키스토어 비밀번호 |
| `KEY_ALIAS` | `upload` (키 별칭) |
| `KEY_PASSWORD` | 키 비밀번호 (보통 키스토어와 동일) |

워크플로는 4개 Secret 이 모두 있을 때만 릴리스 키스토어로 서명합니다.
하나라도 없으면 `::warning::` 을 남기고 **디버그 키 서명 테스트용** `.aab/.apk` 를 만들어 아티팩트 이름에 `TEST-ONLY-debug-signed` 를 붙입니다.

### 4-4. 빌드 결과

- Actions 실행 → **Artifacts** 에서 `lotto-picker-signed-buildN` 다운로드 → 안에 `lotto-picker-signed.aab` / `lotto-picker-signed.apk`
- Job Summary 에 서명 여부와 `data.js` 기준 회차가 표시됩니다.
- Play Console 에 업로드할 때마다 `android/app/build.gradle` 의 `versionCode` 를 1씩 올려야 합니다(첫 업로드는 1).

---

## 5. 매주 토요일 당첨 통계 자동 갱신

- 워크플로: `.github/workflows/update-data.yml`
- 스케줄: `cron: '30 13 * * 6'` = **매주 토요일 22:30 KST** (추첨 20:35 KST 이후 공식 결과 발표 시점)
- 동작: `python3 scripts/update_data.py --fetch` → 동행복권 공식 API
  (`https://www.dhlottery.co.kr/lt645/selectPstLt645Info.do?srchLtEpsd=all`)에서 전체 회차를 받아 `www/data.js` 와 `data.json` 재생성
  → 바뀐 경우에만 `chore(data): update lotto stats YYYY-MM-DD` 커밋·푸시 → `build-aab.yml` 을 `workflow_dispatch` 로 실행.
- `rounds` 각 항목: `r`=회차, `d`=추첨일, `w`=1등 당첨자 수, `p`=1등 1인당 당첨금, `p2`=2등 1인당, `p3`=3등 1인당, `n`=당첨번호 6개, `b`=보너스 (4등 50,000원·5등 5,000원은 고정). `p2`·`p3` 는 1.0.9 토요일 결과 알림의 2·3등 당첨금과 1~3등 최근 10회 평균에 쓰인다.
- 앱 시작 시 자동 업데이트(웹)와 **토요일 당첨 결과 알림(네이티브)** 모두 주간 워크플로가 매주 갱신하는 `www/data.js` 를 받는다(알림 엔진은 실패 시 GitHub Pages 루트 `data.json` 을 대체로 시도).
  ※ `update-data.yml` 은 이 저장소 토큰(GitHub App)에 `workflows` 권한이 없어 수정·푸시할 수 없다. `data.json` 도 매주 커밋되게 하려면 `lotto-qa/update-data-workflow-datajson.patch` 를 워크플로 권한이 있는 쪽(지호 님)에서 적용하면 된다(알림은 그 패치 없이도 `www/data.js` 로 동작).
- 수동 실행: Actions 탭 → **Weekly Lotto Data Update** → Run workflow. 로컬에서는 `python3 scripts/update_data.py --fetch`.
- 참고: GitHub 토큰으로 만든 push 는 다른 워크플로를 자동 트리거하지 않아, dispatch 를 명시해 두었습니다(`actions: write` 권한 사용).
  브랜치 보호 규칙으로 GitHub Actions 봇의 push 가 막혀 있으면 이 워크플로가 실패하니, `main` 에 봇 커밋을 허용하거나 PR 기반으로 바꾸세요.

### 5-1-2. 토요일 당첨 결과 알림 (v1.0.9)

- 대상: ① QR로 찍어 「내 번호」 저장함에 저장한 용지(그 용지의 회차 기준) ② 「내 번호」 저장함에 일반 저장한 번호(최신 회차 기준). 그 회차에 저장된 번호가 없으면 알림 없음.
- 시각·재시도: 매주 토요일 **22:45**(기기 로컬 시간, KST) 1차 알람 → 네이티브가 `https://easyhoo0825-sudo.github.io/lotto-picker-android/www/data.js`(실패 시 `data.json`)를 짧은 타임아웃(연결 5초·읽기 6초)으로 받아 새 회차 확인. 아직 안 올라왔거나 실패하면 **50분 뒤(23:35) 한 번 더**, 그래도 없으면 다음 주 토요일에 다시 시도하고, 그 사이 앱을 열면 `runResultCheck` 로 그 회차 결과를 바로 알려 준다.
  (주간 데이터 워크플로가 22:30 KST 라 1차 시각을 그 뒤로 잡아 대부분 한 번에 성공)
- 알림 내용: 등수 + 그 회차 당첨금(1~3등 변동, 4등 50,000원·5등 5,000원 고정) + 1~3등은 최근 10회 평균 수령 금액 + 금액대 랜덤 멘트·물건. 여러 번호면 한 줄씩 요약(당첨 먼저, 높은 등수 순).
- 문구는 `www/index.html` 의 `RESULT_ALERT_TEMPLATES`·`RESULT_ALERT_ITEMS` 한 곳에서 관리하고, `syncResultAlert` 로 네이티브에 넘긴다(네이티브의 `DEFAULT_*` 는 최소 대비책).
- 설정: 「알림」 탭 `토요일 당첨 결과 알림` 스위치(기본 켜짐, `lotto_result_alert`). 알림 권한이 없으면 권한 안내를 보여 준다.
- 개인정보: 번호·결과 계산은 기기 안에서만 하고, 네트워크로는 공개 당첨번호 데이터만 받는다. 이 알림만 인터넷 연결이 필요하며, 오프라인이면 다음에 앱을 열 때 알려 준다.

### 5-2-1. 업데이트 내역 화면 · 버전별 릴리스 노트 (v1.0.10)

- 앱 하단 메뉴(`foot-menu`)의 **「업데이트 내역」** 버튼 → 모달(`buildUpdatesModal`). 현재 버전(`지금 버전 v1.0.10 · 2026.12.31`)과 버전별 날짜·바뀐 점을 **최신 버전이 맨 위**로 보여 준다. 하단 면책 문구 아래 `Seven Orbit v1.0.10` 도 표시한다.
- 데이터: `www/release-notes.js` (`window.LOTTO_RELEASES = { current, currentCode, versions: [...] }`, 오프라인 내장). 각 버전 `version`·`code`·`date`(git 커밋 날짜, KST)·`title`·`items`.
  - 날짜는 git 커밋에서 확인되는 것만 적는다(v1.0.3 6134f6e ~ v1.0.10 2026-12-31). 날짜를 확인하지 못한 버전은 `date` 를 비운다.
  - `items` 는 사용자에게 보이는 짧은 문장. 사용자 제보로 고친 항목은 `제보해 주신 ○○ 오류 수정` 형식(v1.0.3: 1256회 미반영 오류).
- Play Console 「새로운 기능」 입력란에 붙여넣을 버전별 문구: `store/release-notes/v1.0.3.md` ~ `v1.0.10.md` (각 500자 이하, 첫 줄 `Seven Orbit - 로또 번호 vX.Y.Z (YYYY.MM.DD) 업데이트`). 작성 규칙·상태 표는 `store/release-notes/README.md`.
  - 2026-12-31 15:48 기준 Play Alpha 라이브는 **v1.0.8(versionCode 9)**, v1.0.9는 건너뜀, **v1.0.10은 업로드 대기**. v1.0.4~v1.0.7은 업로드 기록을 확인하지 못해 `⚠️` 로 표시.
- 새 버전을 낼 때: `www/release-notes.js` 맨 위에 새 버전 추가(`current`·`currentCode` 갱신) → `store/release-notes/vX.Y.Z.md` 추가 → `store/store_listing.md` 해당 버전 섹션 갱신 → `python3 scripts/verify_project.py`.

### 5-2. 판매점 목록 · 1등 배출 횟수 갱신 (`scripts/update_shops.py`)

앱의 「판매점」 탭이 쓰는 `www/shops.js` 를 만드는 스크립트입니다. `update-data.yml` 처럼 워크플로에
넣을 수 없는 저장소 토큰 권한(`workflows`)이라, **예약 실행이 토요일 밤에 이 스크립트만 돌리고
`www/shops.js` 만 커밋**하는 방식으로 운영합니다. (지호 쪽 워크플로에 합칠 패치는
`lotto-qa/update-data-shops.patch` 참고 — 기존 `update-data.yml` 의 `update_data.py --fetch` 다음에
`update_shops.py --fetch` 한 줄과 커밋 경로에 `www/shops.js` 를 추가하는 내용입니다.)

- 데이터 출처: 동행복권 공식 홈페이지 「복권 판매점 찾기」(전국 온라인복권 판매점 9,008곳 — 상호·도로명주소·좌표·동)
  과 「당첨 판매점 조회」(262회~최신 회차 1등 배출 판매점 — 판매점 ID·상호·주소·좌표). 두 목록 모두 판매점 ID(`ltShpId`)가
  같아서 이름·주소 추측 없이 정확히 매칭됩니다. 현재 판매점 목록에 없는 ID(폐점·이전)와 「인터넷 복권판매사이트」(온라인 판매,
  ID 51100000)는 집계에서 제외합니다.
- `www/shops.js` 형식: `window.LOTTO_SHOPS = { updated, source, license, winFrom, winTo, winRounds, winRoundCounts, shops: [[ID, 상호, 도로명주소, 위도, 경도, 1등배출횟수, 동, 전화번호], ...] }`
  (전화번호는 8번째 칸 — 동행복권 판매점 목록의 `shpTelno`, 없으면 빈 문자열. `054-000-0000` 같은 자리표시 번호는 `clean_tel` 로 버림. 7칸짜리 예전 데이터도 앱이 그대로 읽는다)
- 갱신 명령 (모두 캐시 `.cache/lotto-shops/` 를 써서 재개 가능·멱등):
  ```bash
  # 매주 토요일 추첨 후 — 새 회차(winTo 다음 ~ data.json latestRound)만 받아 반영, 이미 반영한 회차는 자동 건너뜀
  python3 scripts/update_shops.py --fetch
  python3 scripts/update_shops.py --fetch --round 1257        # 대상 회차 직접 지정
  # 최초 과거 회차 수집(262회~) — 요청이 많아 --chunk-limit 으로 나눠서
  python3 scripts/update_shops.py --backfill --from 262 --to 1256 --chunk-limit 250
  python3 scripts/update_shops.py --backfill --from 262 --to 1256 --chunk-limit 250   # 이어서
  # 판매점 기본 목록 재수집(폐점·신규 반영, 몇 달에 한 번) — 901쪽(10건/쪽)
  python3 scripts/update_shops.py --refresh-shops --chunk-limit 250
  # 캐시로 www/shops.js 만 다시 만들기 / 진행 상황 보기
  python3 scripts/update_shops.py --build
  python3 scripts/update_shops.py --status
  # 기존 www/shops.js 에 캐시된 전화번호(8번째 칸)만 채워 넣기 — 네트워크 없음, 배출 횟수·집계는 그대로
  python3 scripts/update_shops.py --fill-phones
  ```
- 출력: `www/shops.js` 하나만 다시 씁니다(같은 내용이면 파일이 바뀌지 않게 원자적으로 덮어씀).
- **동행복권 요청 예절·차단 주의**: 요청은 한 번에 하나씩 `--delay`(기본 0.9초) + `--jitter`(기본 0~0.4초 무작위) 간격으로 보냅니다.
  2026-12-30 최초 수집 때 약 600요청을 0.3초 간격으로 보내다가 동행복권이 IP를 일시 차단(홈페이지까지 TCP 타임아웃)했으니,
  `--delay 1.0 --jitter 0.6` 이상으로 천천히 `--chunk-limit` 으로 나눠 실행하세요. 403·429·연결 타임아웃이 나오면
  스크립트가 스스로 멈추니(같은 IP를 계속 두드리지 않음) 한참 뒤에 이어서 실행하면 됩니다. `--fetch` 주간 1회(1~2요청)는 안전합니다.
- 앱은 `www/shops.js` 를 APK 에 내장하고, 「판매점」 탭을 처음 열 때 GitHub Pages 의 같은 파일을 받아 더 새 것이면
  localStorage(`seven_orbit_shops_cache_v1`)에 캐시합니다.
- 위치 권한(ACCESS_COARSE_LOCATION·ACCESS_FINE_LOCATION)은 「내 위치로 가까운 판매점 찾기」 버튼을 눌렀을 때만 요청하고,
  좌표는 메모리에서 거리 계산에만 씁니다(저장·전송 없음). 권한을 거부해도 동 이름·주소 검색으로 동일하게 찾을 수 있습니다.
- 1.0.10: 판매점 카드마다 **「지도에서 보기」**(`https://map.naver.com/p/search/{상호+주소}`, 키·비용 없는 공개 검색 주소)와 **「전화로 확인」**(`tel:{번호}`, 번호가 있는 판매점만) 버튼을 붙였다.
  Capacitor 의 WebView 는 앱 출처가 아닌 주소(`https://map.naver.com/...`, `tel:...`)를 WebView 안에 띄우지 않고 `Intent.ACTION_VIEW` 로 기기의 지도·전화 앱(또는 기본 브라우저)에 넘긴다(`Bridge.launchIntent`).
  Pickle 미리보기(웹)에서는 화면을 벗어나지 않도록 클릭을 막고 안내 토스트만 띄운다.
  영업 중/종료 표시는 무료로 안정적으로 받을 수 없어 하지 않고(지도·공개데이터에 영업시간이 거의 없음), 목록 위 안내 한 줄("지도 앱에서 영업시간을 확인할 수 있어요")과 하단의 영업 여부 미보증 문구로 대신한다.
- 1.0.9 부터 매니페스트에 `android.hardware.location.gps`·`android.hardware.location.network`·`android.hardware.location` 을 `required="false"` 로 선언해,
  GPS 가 없는 기기·태블릿도 Play 스토어 지원 목록에서 빠지지 않습니다(위치 기능은 버튼을 눌렀을 때만 쓰고, 없으면 안내).

---

## 6. 스토어 등록 에셋 (`store/`)

| 파일 | 용도 | 규격 |
| --- | --- | --- |
| `privacy-policy.html` | 개인정보처리방침 | 단일 HTML, GitHub Pages 호스팅 |
| `icon_512.png` | Play 앱 아이콘 | 512×512 PNG, RGB |
| `feature_graphic_1024x500.png` | Play 피처 그래픽 | 1024×500 PNG |
| `store_listing.md` | 앱 이름·간단/자세한 설명·카테고리·콘텐츠 등급·데이터 보안 답변 가이드 | |

- 개인정보처리방침 URL 예시: `https://<github-id>.github.io/<repo>/store/privacy-policy.html`
  (저장소 Settings → Pages → Branch `main` / `/ (root)` 지정 후 위 주소를 Play Console 에 입력)
- 휴대전화 스크린샷 후보(v1.0.10, 6장 · 1080×1920 · 차별점 순): `store/screenshots/01_qr_check.png` → `06_updates.png` — 실제 `www/index.html` 을 헤드리스 Chromium(Playwright, 432×720 CSS @2.5배)으로 렌더링해 캡처하고 위쪽 120px 에 한 줄 캡션만 합성했다. 이전 v1.0.6 스크린샷 8장은 `store/screenshots/archive-v1.0.6/` 에 보존.
- 이미지 재생성: `python3 scripts/make_assets.py` (Pillow + numpy, 한글 폰트 경로는 스크립트 상단 `FONT_CANDIDATES`).

---

## 7. AdMob (나중에)

현재는 플러그인·App ID 없이 빌드됩니다. 광고를 붙일 시점에 [`docs/ADMOB.md`](docs/ADMOB.md) 를 따라 하세요.
핵심: 실제 ID 가 준비되기 전에는 **Google 공식 테스트 ID** 로만 테스트하고, 연동 후 Play Console 의 광고 포함 여부·데이터 보안·개인정보처리방침을 함께 갱신합니다.

---

## 8. 자체 점검

```bash
python3 scripts/verify_project.py     # PyYAML 필요(pip install pyyaml) — 문구/규격/YAML/글자수 검사
python3 scripts/update_data.py --fetch  # data.js 갱신(네트워크)
python3 scripts/update_shops.py --fetch  # shops.js 주간 증분 갱신(네트워크)
python3 scripts/make_assets.py          # 이미지 재생성
npx cap sync android                    # www → android 복사
```

---

## 9. 다음 단계 체크리스트

1. [ ] 이 폴더를 GitHub 저장소에 푸시 (`git init` ~ `git push`)
2. [ ] `keytool` 로 업로드 키스토어 생성 → `KEYSTORE_BASE64` 등 Secrets 4개 등록
3. [ ] Actions 에서 **Build Android AAB / APK** 실행 → `lotto-picker-signed.aab` 다운로드 확인
4. [ ] GitHub Pages 활성화 → 개인정보처리방침 URL 확인
5. [ ] Play Console 개발자 계정(등록비 $25, 1회) → 앱 만들기 → 스토어 등록정보/등급/데이터 보안 입력 (`store/store_listing.md`)
6. [x] 휴대전화 스크린샷 후보 6장(`store/screenshots/01_qr_check.png` → `06_updates.png`, 1080×1920) → Play Console 휴대전화 스크린샷에 01 → 06 순서로 업로드
7. [ ] 비공개 테스트 요건 충족 후 프로덕션 출시 신청 (광고 미포함 버전)
