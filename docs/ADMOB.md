# AdMob 연동 가이드 (나중에 붙일 때)

현재 프로젝트는 **비공개 테스트 전 단계**라 AdMob 플러그인과 App ID 가 전혀 들어 있지 않다.
그래서 지금 상태로 `npm ci && npx cap sync android && ./gradlew bundleRelease` 가 **AdMob 설정 없이도 그대로 빌드된다.**
(AdMob 은 App ID 가 없거나 잘못되면 앱 실행 시 크래시가 나므로, 테스트가 끝나고 실제 광고를 넣기로 결정한 뒤에 아래 순서로 추가한다.)

---

## 0. 먼저 결정할 것

- 광고를 넣으면 Google Play **앱 콘텐츠 → 광고 포함 여부**를 "예"로 바꾸고,
  **데이터 보안** 설문에서 AdMob 이 수집하는 항목(광고 ID 등)을 신고해야 한다.
- 개인정보처리방침(`store/privacy-policy.html`)에 "제3자 광고(Google AdMob)" 조항을 추가하고 시행일을 갱신한다.
- 대상 연령은 **만 18세 이상**으로 유지한다(아동 대상 앱에는 맞춤 광고를 게재할 수 없음).
- 광고 단위는 처음에는 **배너 1개**만 조심스럽게 붙이는 것을 권장한다(전면광고는 정책·심사 리스크가 큼).

## 1. AdMob 콘솔에서 App ID / 광고 단위 만들기

1. <https://admob.google.com> → **앱 → 앱 추가** → Android → Play 스토어 앱과 연결(또는 아직 미게시면 "아니요"로 생성).
2. 앱 설정에서 **AdMob App ID** 확인: `ca-app-pub-XXXXXXXXXXXXXXXX~YYYYYYYYYY` (물결표 `~`).
3. **광고 단위 → 광고 단위 추가** → 배너 → 이름 지정 → **광고 단위 ID** 확인: `ca-app-pub-XXXXXXXXXXXXXXXX/ZZZZZZZZZZ` (슬래시 `/`).
4. 테스트 중에는 실제 ID 대신 **Google 공식 테스트 ID** 를 쓴다.

   | 용도 | 테스트 ID |
   | --- | --- |
   | App ID | `ca-app-pub-3940256099942544~3347511713` |
   | 배너 | `ca-app-pub-3940256099942544/6300978111` |
   | 전면 | `ca-app-pub-3940256099942544/1033173712` |
   | 보상형 | `ca-app-pub-3940256099942544/5224354917` |

   ※ 실제 ID 를 넣기 전까지는 `isTesting: true` / 테스트 기기 등록을 유지한다. 본인 광고를 클릭하면 계정이 정지될 수 있다.

## 2. 플러그인 설치

```bash
# Capacitor 8 과 호환되는 버전인지 peerDependencies 를 먼저 확인
npm view @capacitor-community/admob peerDependencies

npm install @capacitor-community/admob
npx cap sync android
```

> 플러그인 API(메서드명·옵션명)는 메이저 버전마다 조금씩 다르다. 설치한 버전의 README
> (<https://github.com/capacitor-community/admob>)에 있는 Initialize / Banner 예제를 기준으로 아래 3·4단계를 맞춘다.

## 3. Android App ID 등록

`android/app/src/main/res/values/strings.xml` 에 App ID 를 추가하고,

```xml
<string name="admob_app_id">ca-app-pub-3940256099942544~3347511713</string>
```

`android/app/src/main/AndroidManifest.xml` 의 `<application>` 태그 안에 meta-data 를 넣는다.

```xml
<meta-data
    android:name="com.google.android.gms.ads.APPLICATION_ID"
    android:value="@string/admob_app_id" />
```

- 값을 `strings.xml` 로 뺀 이유: 테스트 ID → 실제 ID 교체와 코드 리뷰가 쉬움.
- **잘못된 ID(예: `ca-app-pub-xxxx` 같은 임시값)를 넣으면 앱이 시작하자마자 종료된다.** 실제 ID 가 준비되기 전까지는 위 테스트 App ID 를 그대로 쓴다.
- 실제 ID 를 넣을 때 `google-services.json` 은 필요 없다(AdMob 은 Firebase 없이 동작).

## 4. 앱 코드에서 초기화 + 배너 표시

`www/index.html` 맨 아래(기존 `<script>` 뒤)에 아래처럼 플러그인이 있을 때만 동작하는 스크립트를 추가한다.
플러그인이 없으면(현재) 아무 일도 하지 않으므로 빌드·실행에 영향이 없다.

```html
<script>
  // AdMob 이 설치되어 있을 때만 동작하는 안전한 초기화 스니펫 (플러그인 API 는 설치 버전 문서 확인)
  document.addEventListener('deviceready', async function () {
    var Cap = window.Capacitor;
    var AdMob = Cap && Cap.Plugins && Cap.Plugins.AdMob;
    if (!AdMob) return; // AdMob 미연동 상태

    try {
      await AdMob.initialize({
        // initializeForTesting: true,   // 테스트 빌드에서만 true
      });

      // 배너 광고 (테스트 ID — 실제 ID 로 교체)
      await AdMob.showBanner({
        adId: 'ca-app-pub-3940256099942544/6300978111',
        adSize: 'ADAPTIVE_BANNER',
        position: 'BOTTOM_CENTER',
        isTesting: true
      });
    } catch (e) {
      // 광고 실패가 앱 기능을 막지 않도록 조용히 무시
      console.warn('AdMob init failed', e);
    }
  });
</script>
```

- 배너는 하단에 뜨므로 `www/index.html` 의 `.wrap` 하단 여백(`padding-bottom`)을 배너 높이만큼 늘려 주면 면책 문구가 가려지지 않는다.
- 수익화 단계: 배너 → (필요하면) 전면광고를 "전체 다시 뽑기" 같은 자연스러운 전환 시점에만 제한적으로. 강제·오클릭 유도 배치는 정책 위반이다.
- EEA/영국 사용자를 대상으로 광고를 게재하면 UMP 동의(Consent) 흐름을 추가해야 한다(플러그인의 `requestConsentInfo` / `showConsentForm` API 및 Google UMP 문서 참고).

## 5. Play Console / 정책 업데이트 체크리스트

- [ ] **앱 콘텐츠 → 광고**: "예, 앱에 광고가 포함되어 있습니다" 로 변경
- [ ] **앱 콘텐츠 → 데이터 보안**: AdMob SDK 가 수집·공유하는 데이터(예: 기기 또는 기타 ID) 신고 — Google 의 "AdMob 데이터 보안 가이드" 최신 표를 그대로 따른다
- [ ] **개인정보처리방침**(`store/privacy-policy.html`): 제3자 광고(Google AdMob) 관련 조항·링크 추가 후 시행일 갱신, GitHub Pages 재배포
- [ ] Play Console **개인정보처리방침 URL** 최신 상태 유지
- [ ] 대상 연령: 만 18세 이상 유지(가족 프로그램 비참여)
- [ ] 테스트 ID / 테스트 기기로만 검증 후 실제 ID 로 교체, 실제 광고 클릭 금지

## 6. 빌드 영향 메모

- AdMob 플러그인은 Google Play 서비스(play-services-ads) 의존성을 추가한다. Capacitor 8(AGP 8.13 / compileSdk 36)과 호환되는 최신 플러그인을 쓸 것.
- `android/app/build.gradle` 의 `google-services` 블록은 `google-services.json` 이 있을 때만 적용되므로, AdMob 만으로는 추가 설정이 필요 없다.
- 앱이 외부 네트워크(광고)를 쓰게 되면 `store/privacy-policy.html` 의 "인터넷에 연결해 데이터를 주고받지 않습니다" 문구를 반드시 수정한다.
