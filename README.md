# Seven Orbit - 로또 번호 — Google Play Android 빌드 프로젝트

「로또 번호 추천기」 미니앱(`mini-apps/lotto-picker`)을 **Capacitor Android 프로젝트**로 감싸서
GitHub Actions 에서 서명된 `.aab`(Google Play 업로드용)와 `.apk`(테스트 설치용)를 클라우드 빌드하고,
스토어 등록에 필요한 에셋을 함께 모아 둔 폴더입니다.

- 패키지명: `com.junipapa.lottopicker`
- 앱 이름: `Seven Orbit` (스토어 등록명 `Seven Orbit - 로또 번호`)
- 버전: `1.0.7` (versionCode `8`) — 1.0.7에서 추천 화면에 「직전 번호 다시 보기」 추가(직전 번호 6개+보너스·뽑은 시각 로컬 저장) / 1.0.6: 제외수·과거 회차 이력/미수령 당첨금·당첨 기록장·번호 공유·아몰랑 랜덤 버튼·리마인더 “샀어요” 체크 추가 (1.0.5: 홈 화면 위젯·구매 리마인더·온라인 갱신 www/data.js 전환 / 1.0.4: 저장함·당첨 대조·실수령액 계산기·QR / 1.0.3: 자동 업데이트 + 수동 회차)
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
│   └── assets/hero-bg.jpg            # 상단 히어로 배경 (기존 _platform 이미지 대체)
├── data.json                         # GitHub Pages 가 서빙하는 순수 JSON (앱이 시작 시 fetch 하는 자동 업데이트 데이터)
├── package.json / package-lock.json  # @capacitor/{core,cli,android} 8.7.1
├── capacitor.config.json             # appId com.junipapa.lottopicker / appName Seven Orbit / webDir www
├── android/                          # `npx cap add android` 로 생성한 네이티브 프로젝트 (커밋 대상)
│   ├── variables.gradle              # minSdk 24 / compileSdk 36 / targetSdk 36
│   ├── app/build.gradle              # 릴리스 서명(keystore.properties 있으면 release, 없으면 debug), versionName 1.0.5
│   └── app/src/main/java/com/junipapa/lottopicker/
│       ├── MainActivity.java         # 플러그인 등록(registerPlugin), 인셋·뒤로가기
│       ├── SevenOrbitNativePlugin.java   # Java 로 직접 만든 Capacitor 플러그인(위젯·리마인더 다리)
│       ├── SevenOrbitWidgetProvider.java # 홈 화면 위젯(저장 대표 번호 표시)
│       └── ReminderScheduler/ReminderReceiver/ReminderBootReceiver.java  # 구매 리마인더 알림
├── scripts/
│   ├── update_data.py                # 공식 API → www/data.js + data.json 주간 갱신 (--fetch)
│   ├── make_assets.py                # 아이콘·피처그래픽·히어로 배경·런처아이콘·스플래시 생성
│   └── verify_project.py             # 산출물 자체 점검 (문구·규격·YAML·글자수)
├── .github/workflows/
│   ├── build-aab.yml                 # Node 22 + JDK 21 + Android SDK 36 → bundleRelease + assembleRelease → 아티팩트 업로드
│   └── update-data.yml               # 매주 토요일 22:30 KST data.js + data.json 자동 갱신 + 커밋 + 빌드 트리거
├── store/                            # 스토어 등록 에셋
│   ├── privacy-policy.html           # 개인정보처리방침 (GitHub Pages 바로 호스팅 가능)
│   ├── icon_512.png                  # 512×512 앱 아이콘
│   ├── feature_graphic_1024x500.png  # 1024×500 피처 그래픽
│   ├── icon_1024_master.png          # 1024×1024 원본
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
  (`https://www.dhlottery.co.kr/lt645/selectPstLt645Info.do?srchLtEpsd=all`)에서 전체 회차를 받아 `www/data.js` 재생성
  → 바뀐 경우에만 `chore(data): update lotto stats YYYY-MM-DD` 커밋·푸시 → `build-aab.yml` 을 `workflow_dispatch` 로 실행.
- 수동 실행: Actions 탭 → **Weekly Lotto Data Update** → Run workflow. 로컬에서는 `python3 scripts/update_data.py --fetch`.
- 참고: GitHub 토큰으로 만든 push 는 다른 워크플로를 자동 트리거하지 않아, dispatch 를 명시해 두었습니다(`actions: write` 권한 사용).
  브랜치 보호 규칙으로 GitHub Actions 봇의 push 가 막혀 있으면 이 워크플로가 실패하니, `main` 에 봇 커밋을 허용하거나 PR 기반으로 바꾸세요.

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
- 아직 없는 필수 에셋: **휴대전화 스크린샷 2장 이상** — 에뮬레이터/실기기에서 앱 실행 후 캡처해 Play Console 에 직접 업로드.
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
6. [ ] 스크린샷 2장 이상 캡처 → 내부 테스트(Internal testing) 트랙에 `.aab` 업로드 → 테스터 초대
7. [ ] 비공개 테스트 요건 충족 후 프로덕션 출시 신청 (광고 미포함 버전)
