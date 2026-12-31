#!/usr/bin/env python3
"""Seven Orbit — 복권 판매점 목록 · 1등 배출 횟수 갱신 스크립트.

동행복권 공식 홈페이지의 '복권 판매점 찾기' / '당첨 판매점 조회' 화면이 스스로 호출하는
공개 JSON 주소에서 아래 두 가지를 받아, 앱이 쓰는 경량 파일 `www/shops.js` 를 만든다.

  1) 판매점 기본 목록 (전국 온라인복권(로또6/45) 판매점 약 9,000곳)
     - 주소: /prchsplcsrch/selectLtShp.do
     - 상호·전화번호(shpTelno)·도로명주소·위도/경도·판매점 ID(ltShpId)를 10건씩 페이지로 준다.
     - 전화번호는 일부 판매점(약 40%)만 값이 있고, '000-000-0000' 처럼 자리표시 번호는 버린다.
  2) 회차별 1등 배출 판매점 (262회 ~ 최신 회차)
     - 주소: /wnprchsplcsrch/selectLtWnShp.do?srchWnShpRnk=1&srchLtEpsd={회차}
     - 262회부터 공개되며, 각 항목에 판매점 ID(ltShpId)·좌표·주소가 함께 온다.
     - 판매점 ID가 양쪽에 그대로 있어 이름·주소 추측 없이 정확히 맞출 수 있다.
       (현재 판매점 목록에 없는 ID = 폐점·이전 등으로 목록에서 빠진 곳 → 집계에서 제외)

`www/shops.js` 형식:
    // 자동 생성 파일 안내 주석 ...
    window.LOTTO_SHOPS = {
      "updated": "2026-12-30",        // 마지막 생성일
      "source": "...",                  // 출처
      "license": "...",                 // 이용 조건
      "winFrom": 262, "winTo": 1256,   // 1등 배출을 집계한 회차 범위(양 끝 포함)
      "winRounds": [262, ...],          // 집계한 회차 목록(오름차순)
      "winRoundCounts": [2, ...],       // 회차별 1등 배출 판매점 수(집계·검증용)
      "shops": [[ltShpId, 상호, 도로명주소, 위도, 경도, 1등배출횟수, 동, 전화번호], ...]
    }
    전화번호는 8번째 칸(없으면 빈 문자열). 기존 7칸 형식도 앱이 그대로 읽는다.

사용법
    # 매주 토요일 추첨 후: 새 회차의 1등 배출 판매점만 받아 반영 (이미 반영한 회차는 자동 건너뜀)
    python3 scripts/update_shops.py --fetch

    # 과거 회차 최초 수집(262회~) — 오래 걸리므로 --chunk-limit 으로 나눠 실행 가능
    python3 scripts/update_shops.py --backfill --from 262 --to 1256 --chunk-limit 250
    python3 scripts/update_shops.py --backfill --from 262 --to 1256 --chunk-limit 250   # 이어서

    # 판매점 기본 목록 재수집 (폐점·신규 반영, 몇 달에 한 번)
    python3 scripts/update_shops.py --refresh-shops --chunk-limit 250
    python3 scripts/update_shops.py --refresh-shops --chunk-limit 250                  # 이어서

    # 캐시만으로 www/shops.js 다시 만들기(네트워크 없음)
    python3 scripts/update_shops.py --build

    # 기존 www/shops.js 의 판매점 행 끝에 캐시된 전화번호(8번째 칸)만 채워 넣기(네트워크 없음)
    python3 scripts/update_shops.py --fill-phones

    # 진행 상황 보기
    python3 scripts/update_shops.py --status

모든 수집은 캐시 디렉터리(기본 .cache/lotto-shops, git 무시 대상)에 응답을 저장해 두고
이미 받은 것은 다시 요청하지 않는다(멱등·재개 가능). 요청은 한 번에 하나씩, 기본 0.45초
간격으로 보내며(과도한 병렬 요청 금지), 403·429 응답이 오면 즉시 멈춘다.

GitHub Actions 의 .github/workflows/*.yml 은 이 저장소 토큰 권한으로 수정할 수 없어서,
새 회차 반영은 예약 실행(Pickle 등)이 이 스크립트를 돌리고 www/shops.js 만 커밋하는 방식으로
운영한다. 워크플로에 합칠 패치 예시는 README 5-2 참고.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHOPS_JS_PATH = ROOT / "www" / "shops.js"
DATA_JSON_PATH = ROOT / "data.json"
DATA_JS_PATH = ROOT / "www" / "data.js"
DEFAULT_CACHE = ROOT / ".cache" / "lotto-shops"

BASE = "https://www.dhlottery.co.kr"
SHOP_LIST_URL = BASE + "/prchsplcsrch/selectLtShp.do"
WIN_SHOP_URL = BASE + "/wnprchsplcsrch/selectLtWnShp.do"
SHOP_REFERER = BASE + "/prchsplcsrch/home"
WIN_REFERER = BASE + "/wnprchsplcsrch/home"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)

# '복권 판매점 찾기' 화면의 시·도 코드 (ctpvMap)
REGIONS = [
    "서울", "경기", "부산", "대구", "인천", "대전", "울산", "강원",
    "충북", "충남", "전남광주", "전북", "경북", "경남", "제주", "세종",
]
PAGE_SIZE = 10  # 서버가 10건으로 고정

WIN_FIRST_ROUND = 262           # 1등 배출 판매점이 공개되기 시작한 회차
ONLINE_SHOP_ID = "51100000"     # '인터넷 복권판매사이트'(동행복권 본사 주소로 찍히는 온라인 판매) → 실제 방문 판매점이 아니므로 제외

KST = timezone(timedelta(hours=9))

SOURCE_TEXT = "동행복권 공식 홈페이지 복권 판매점 찾기·당첨 판매점 조회(공개 화면)"
LICENSE_TEXT = (
    "동행복권 공개 화면에서 수집한 참고용 자료. 상호·주소·좌표·전화번호·1등 배출 이력은 "
    "동행복권 공식 안내와 다를 수 있으며, 당첨 확률과는 관계가 없습니다."
)

# 전화번호: '지역번호-국번-번호' 꼴만 쓴다. '054-000-0000', '05-400-0000' 같은 자리표시 값은 버린다.
TEL_RE = re.compile(r"^(0\d{1,2})-(\d{3,4})-(\d{4})$")


def clean_tel(value) -> str:
    if value is None:
        return ""
    v = str(value).strip()
    if not v:
        return ""
    m = TEL_RE.match(v)
    if not m:
        return ""
    area, mid, last = m.groups()
    if area != "02" and not (len(area) == 3 and area[1] in "12345679"):
        return ""
    if set(mid) == {"0"} or set(last) == {"0"}:
        return ""
    return v


# ---------------------------------------------------------------------------
# 캐시·파일 도우미
# ---------------------------------------------------------------------------
def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def read_json(path: Path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_json(path: Path, obj) -> None:
    atomic_write(path, json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


# ---------------------------------------------------------------------------
# 네트워크
# ---------------------------------------------------------------------------
class Fetcher:
    """한 번에 하나씩, 간격을 두고 요청하는 다운로더. 요청 예산(chunk-limit)을 넘기면 멈춘다."""

    def __init__(self, delay: float, chunk_limit: int | None, jitter: float = 0.0):
        self.delay = max(0.0, delay)
        self.jitter = max(0.0, jitter)
        self.chunk_limit = chunk_limit
        self.requests = 0
        self._last = 0.0
        self.stopped = False

    def budget_left(self) -> bool:
        return self.chunk_limit is None or self.requests < self.chunk_limit

    def get_json(self, url: str, referer: str) -> dict:
        if not self.budget_left():
            self.stopped = True
            raise BudgetExceeded()
        gap = self.delay + (random.uniform(0, self.jitter) if self.jitter else 0.0)
        wait = gap - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Referer": referer,
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "Accept-Language": "ko-KR,ko;q=0.9",
            },
        )
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    self.requests += 1
                    self._last = time.monotonic()
                    if resp.status != 200:
                        raise RuntimeError(f"HTTP {resp.status}")
                    return json.loads(resp.read().decode("utf-8-sig"))
            except urllib.error.HTTPError as exc:
                self.requests += 1
                self._last = time.monotonic()
                if exc.code in (403, 429, 503):
                    self.stopped = True
                    raise Blocked(f"HTTP {exc.code} — 사이트가 요청을 막은 것 같습니다. 한참 뒤에 다시 실행하세요.") from exc
                last_err = exc
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                self.requests += 1
                self._last = time.monotonic()
                last_err = exc
            if attempt < 2:
                time.sleep(3.0 * (attempt + 1))
        if isinstance(last_err, (TimeoutError, urllib.error.URLError)) and not isinstance(
                getattr(last_err, "reason", None), urllib.error.HTTPError):
            # 연결 자체가 타임아웃되면 IP가 일시 차단된 것으로 보고 바로 멈춘다(계속 두드리지 않는다).
            self.stopped = True
            raise Blocked(f"연결 타임아웃 — IP가 일시 차단됐을 수 있습니다. 몇 시간 뒤에 다시 실행하세요. ({last_err})") from last_err
        raise RuntimeError(f"요청 실패: {url} ({last_err})")


class BudgetExceeded(Exception):
    pass


class Blocked(Exception):
    pass


# ---------------------------------------------------------------------------
# 판매점 기본 목록
# ---------------------------------------------------------------------------
def shop_page_path(cache: Path, region: str, page: int) -> Path:
    return cache / "shops" / f"{region}_{page:04d}.json"


def fetch_shop_pages(cache: Path, fetcher: Fetcher) -> tuple[int, int]:
    """전국 온라인복권(로또6/45) 판매점 페이지를 캐시에 받는다. (받은 페이지, 전체 페이지 수)"""
    fetched = 0
    total_pages = 0
    base_q = (
        "l645LtNtslYn=Y&l520LtNtslYn=N&st5LtNtslYn=N&st10LtNtslYn=N&st20LtNtslYn=N"
        "&cpexUsePsbltyYn=N&recordCountPerPage=10&pageCount=5"
    )
    for region in REGIONS:
        first = read_json(shop_page_path(cache, region, 1))
        if first is None:
            url = f"{SHOP_LIST_URL}?{base_q}&pageNum=1&srchCtpvNm={urllib.parse.quote(region)}&srchSggNm="
            try:
                payload = fetcher.get_json(url, SHOP_REFERER)
            except BudgetExceeded:
                return fetched, -1
            rows = ((payload.get("data") or {}).get("list")) or []
            total = int((payload.get("data") or {}).get("total") or 0)
            write_json(shop_page_path(cache, region, 1), {"total": total, "rows": rows})
            fetched += 1
            first = {"total": total}
        total = int(first.get("total") or 0)
        pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
        total_pages += pages
        for page in range(1, pages + 1):
            path = shop_page_path(cache, region, page)
            if path.exists():
                continue
            url = (
                f"{SHOP_LIST_URL}?{base_q}&pageNum={page}"
                f"&srchCtpvNm={urllib.parse.quote(region)}&srchSggNm="
            )
            try:
                payload = fetcher.get_json(url, SHOP_REFERER)
            except BudgetExceeded:
                return fetched, total_pages
            rows = ((payload.get("data") or {}).get("list")) or []
            write_json(path, {"total": total, "rows": rows})
            fetched += 1
    return fetched, total_pages


def load_cached_shops(cache: Path) -> tuple[list[dict], int, int]:
    """캐시에서 판매점 목록을 읽어 중복 ID를 제거한 목록과 (받은 페이지, 전체 페이지) 수를 돌려준다."""
    shops: dict[str, dict] = {}
    have_pages = 0
    need_pages = 0
    for region in REGIONS:
        first = read_json(shop_page_path(cache, region, 1))
        if first is None:
            continue
        total = int(first.get("total") or 0)
        pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
        need_pages += pages
        for page in range(1, pages + 1):
            data = read_json(shop_page_path(cache, region, page))
            if data is None:
                continue
            have_pages += 1
            for row in data.get("rows") or []:
                sid = str(row.get("ltShpId") or "").strip()
                if not sid or sid == ONLINE_SHOP_ID:
                    continue
                name = (row.get("conmNm") or "").strip()
                addr = (row.get("bplcRdnmDaddr") or "").strip()
                dong = (row.get("tm3BplcLctnAddr") or "").strip()
                tel = clean_tel(row.get("shpTelno"))
                lat = row.get("shpLat")
                lng = row.get("shpLot")
                if not name or not addr:
                    continue
                try:
                    lat = float(lat)
                    lng = float(lng)
                except (TypeError, ValueError):
                    continue
                if not (33.0 <= lat <= 39.0 and 124.0 <= lng <= 132.0):
                    continue
                if sid not in shops:
                    shops[sid] = {"id": sid, "name": name, "addr": addr, "lat": lat, "lng": lng, "dong": dong, "tel": tel}
    return list(shops.values()), have_pages, need_pages


# ---------------------------------------------------------------------------
# 회차별 1등 배출 판매점
# ---------------------------------------------------------------------------
def win_round_path(cache: Path, round_no: int) -> Path:
    return cache / "wins" / f"{round_no:04d}.json"


def fetch_win_rounds(cache: Path, fetcher: Fetcher, rounds: list[int]) -> int:
    fetched = 0
    for r in rounds:
        path = win_round_path(cache, r)
        if path.exists():
            continue
        url = f"{WIN_SHOP_URL}?srchWnShpRnk=1&srchLtEpsd={r}&srchShpLctn="
        try:
            payload = fetcher.get_json(url, WIN_REFERER)
        except BudgetExceeded:
            return fetched
        rows = ((payload.get("data") or {}).get("list")) or []
        slim = []
        for row in rows:
            if row.get("wnShpRnk") not in (1, "1"):
                continue
            slim.append({
                "id": str(row.get("ltShpId") or "").strip(),
                "n": (row.get("shpNm") or "").strip(),
                "a": (row.get("shpAddr") or "").strip(),
                "m": (row.get("atmtPsvYnTxt") or "").strip(),
            })
        write_json(path, {"round": r, "stores": slim})
        fetched += 1
    return fetched


def load_cached_win_rounds(cache: Path, start: int, end: int) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    for r in range(start, end + 1):
        data = read_json(win_round_path(cache, r))
        if data is not None:
            out[r] = data.get("stores") or []
    return out


# ---------------------------------------------------------------------------
# 집계 · 출력
# ---------------------------------------------------------------------------
def build_shops_payload(shops: list[dict], win_rounds: dict[int, list[dict]], win_from: int, win_to: int) -> dict:
    by_id = {s["id"]: s for s in shops}
    wins = {s["id"]: 0 for s in shops}
    round_list: list[int] = []
    round_counts: list[int] = []
    matched_entries = 0
    unmatched_entries = 0
    for r in sorted(win_rounds):
        seen: set[str] = set()
        for st in win_rounds[r]:
            sid = st.get("id") or ""
            if not sid or sid == ONLINE_SHOP_ID:
                continue
            if sid in seen:          # 한 회차에 같은 판매점이 두 번 나오면 한 번만 센다
                continue
            seen.add(sid)
            if sid in wins:
                wins[sid] += 1
                matched_entries += 1
            else:
                unmatched_entries += 1
        round_list.append(r)
        round_counts.append(len(seen))

    shops_out = []
    for s in sorted(shops, key=lambda x: (x["id"])):
        shops_out.append([
            s["id"], s["name"], s["addr"],
            round(s["lat"], 5), round(s["lng"], 5), wins.get(s["id"], 0), s.get("dong", ""),
            s.get("tel", ""),
        ])
    payload = {
        "updated": datetime.now(KST).strftime("%Y-%m-%d"),
        "source": SOURCE_TEXT,
        "license": LICENSE_TEXT,
        "winFrom": win_from,
        "winTo": max(round_list) if round_list else win_from - 1,
        "winRounds": round_list,
        "winRoundCounts": round_counts,
        "shops": shops_out,
    }
    return payload, matched_entries, unmatched_entries


def write_shops_js(payload: dict, path: Path) -> None:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    js = (
        "// 자동 생성 파일: android-lotto-app/scripts/update_shops.py\n"
        "// 판매점 목록: 동행복권 공식 '복권 판매점 찾기'(공개 JSON) / 1등 배출: '당첨 판매점 조회' 262회~\n"
        "// shops 항목: [판매점ID, 상호, 도로명주소, 위도, 경도, 1등배출횟수, 동, 전화번호] — 참고용, 당첨 확률과 무관\n"
        "// 매주 새 회차가 나오면 python3 scripts/update_shops.py --fetch 로 갱신하세요.\n"
        f"window.LOTTO_SHOPS = {body};\n"
    )
    atomic_write(path, js.encode("utf-8"))


def parse_shops_js_text(text: str):
    marker = text.find("window.LOTTO_SHOPS")
    if marker == -1:
        return None
    eq = text.find("=", marker)
    if eq == -1:
        return None
    body = text[eq + 1:]
    semi = body.rfind(";")
    if semi != -1:
        body = body[:semi]
    body = body.strip()
    if not body.startswith("{"):
        return None
    try:
        return json.loads(body)
    except ValueError:
        return None


def read_current_shops(path: Path):
    try:
        return parse_shops_js_text(path.read_text(encoding="utf-8"))
    except OSError:
        return None


def latest_round_from_repo() -> int:
    """data.json(없으면 www/data.js)에서 최신 회차를 읽는다."""
    dj = read_json(DATA_JSON_PATH)
    if isinstance(dj, dict) and isinstance(dj.get("latestRound"), int):
        return dj["latestRound"]
    try:
        text = DATA_JS_PATH.read_text(encoding="utf-8")
        m = re.search(r'"latestRound"\s*:\s*(\d+)', text)
        if m:
            return int(m.group(1))
    except OSError:
        pass
    return 0


def winners_by_round() -> dict[int, int]:
    """data.json 의 회차별 1등 당첨자 수 {회차: 명수}. 0명인 회차는 1등 배출 판매점이 없는 게 정상."""
    dj = read_json(DATA_JSON_PATH)
    out: dict[int, int] = {}
    if isinstance(dj, dict):
        for rec in dj.get("rounds") or []:
            try:
                out[int(rec["r"])] = int(rec.get("w") or 0)
            except (KeyError, TypeError, ValueError):
                continue
    return out


def write_counts_summary(payload: dict, matched: int, unmatched: int, total_shops: int) -> None:
    counts = payload["winRoundCounts"]
    shops = payload["shops"]
    with_win = [s for s in shops if s[5] > 0]
    top = sorted(with_win, key=lambda s: (-s[5], s[1]))[:5]
    print(f"[요약] 판매점 {total_shops}곳 · 1등 배출 집계 {payload['winFrom']}~{payload['winTo']}회 "
          f"({len(payload['winRounds'])}회차, 1등 배출 항목 {sum(counts)}건 중 매칭 {matched} · 미매칭 {unmatched})")
    print(f"[요약] 1등 배출 판매점 {len(with_win)}곳 · 최다: " +
          ", ".join(f"{s[1]} {s[5]}회" for s in top))
    if counts:
        print(f"[요약] 회차별 1등 배출 판매점 수: 최소 {min(counts)} · 최대 {max(counts)} · 평균 {sum(counts)/len(counts):.1f}")


# ---------------------------------------------------------------------------
# 명령
# ---------------------------------------------------------------------------
def cmd_refresh_shops(cache: Path, fetcher: Fetcher) -> int:
    fetched, total_pages = fetch_shop_pages(cache, fetcher)
    shops, have_pages, need_pages = load_cached_shops(cache)
    print(f"[판매점 목록] 이번에 받은 페이지 {fetched} · 캐시 {have_pages}/{need_pages}쪽 · 판매점 {len(shops)}곳")
    if fetcher.stopped:
        print("[중단] 요청 예산(--chunk-limit)에 도달 — 다시 실행하면 이어서 받습니다.")
        return 0
    return 0


def cmd_backfill(cache: Path, fetcher: Fetcher, start: int, end: int, out: Path) -> int:
    rounds = list(range(max(start, WIN_FIRST_ROUND), end + 1))
    fetched = fetch_win_rounds(cache, fetcher, rounds)
    have = load_cached_win_rounds(cache, max(start, WIN_FIRST_ROUND), end)
    print(f"[1등 배출] 이번에 받은 회차 {fetched} · 캐시 {len(have)}/{len(rounds)}회차")
    if fetched and len(have) < len(rounds):
        print("[중단] 요청 예산(--chunk-limit)에 도달 — 다시 실행하면 이어서 받습니다.")
        return 0
    if len(have) < len(rounds):
        missing = [r for r in rounds if r not in have][:10]
        print(f"[대기] 아직 받지 않은 회차가 있습니다(예: {missing} ...) — --refresh-shops / --backfill 을 이어서 실행하세요.")
        return 0
    shops, have_pages, need_pages = load_cached_shops(cache)
    if have_pages < need_pages or not shops:
        print(f"[대기] 판매점 목록 캐시가 아직 덜 받아졌습니다({have_pages}/{need_pages}쪽). "
              "먼저 python3 scripts/update_shops.py --refresh-shops 를 실행하세요.")
        return 0
    payload, matched, unmatched = build_shops_payload(shops, have, min(have), end)
    write_shops_js(payload, out)
    write_counts_summary(payload, matched, unmatched, len(shops))
    print(f"[완료] 생성: {out} ({out.stat().st_size:,} bytes)")
    return 0


def cmd_fetch(cache: Path, fetcher: Fetcher, out: Path, round_arg: int | None) -> int:
    """주간 증분 갱신: 이미 반영한 winTo 다음 회차부터 target 회차까지만 받아 반영한다."""
    current = read_current_shops(out)
    target = round_arg or latest_round_from_repo()
    if target <= 0:
        print("[오류] 최신 회차를 알 수 없습니다. --round N 을 지정하거나 data.json 을 먼저 갱신하세요.", file=sys.stderr)
        return 2
    if not current:
        print("[오류] www/shops.js 가 없습니다. 먼저 --refresh-shops 와 --backfill 로 기본 데이터를 만드세요.", file=sys.stderr)
        return 2
    prev_to = int(current.get("winTo") or 0)
    prev_from = int(current.get("winFrom") or WIN_FIRST_ROUND)
    if target <= prev_to:
        print(f"[최신] 이미 {prev_to}회까지 반영돼 있습니다(대상 {target}회). 변경 없음.")
        return 0

    rounds = list(range(max(prev_to + 1, prev_from), target + 1))
    wmap = winners_by_round()
    fetched = fetch_win_rounds(cache, fetcher, rounds)
    have = load_cached_win_rounds(cache, max(prev_to + 1, prev_from), target)
    missing = [r for r in rounds if r not in have]
    if missing:
        print(f"[대기] {missing[:5]} 회차를 아직 받지 못했습니다. 다시 실행하면 이어서 받습니다.")
        return 0
    # 1등 당첨자가 있는 회차인데 배출 판매점 목록이 비어 있으면 아직 공개 전일 수 있으니 반영하지 않는다.
    not_ready = [r for r in rounds if not have[r] and wmap.get(r, 1) > 0]
    if not_ready:
        for r in not_ready:            # 빈 응답 캐시를 지워 다음 실행 때 다시 받는다
            try:
                win_round_path(cache, r).unlink()
            except OSError:
                pass
        print(f"[대기] {not_ready} 회차: 1등 당첨자는 있지만 판매점 목록이 아직 비어 있습니다(공개 전). 잠시 후 다시 실행하세요.")
        return 0

    # 기존 shops.js 의 판매점 목록 + 기존 배출 횟수를 그대로 두고 새 회차만 더한다.
    shops = []
    for row in current.get("shops") or []:
        shops.append({"id": row[0], "name": row[1], "addr": row[2], "lat": row[3], "lng": row[4],
                      "dong": row[6] if len(row) > 6 else "", "tel": clean_tel(row[7]) if len(row) > 7 else ""})
    # 현재 shops.js 에 없지만 예전 집계에 있던(폐점 등) 매칭은 다시 계산할 수 없으므로 경고만 남긴다.
    old_counts = {row[0]: int(row[5] or 0) for row in current.get("shops") or []}
    old_rounds = list(current.get("winRounds") or [])
    old_round_counts = list(current.get("winRoundCounts") or [])

    by_id = {s["id"]: s for s in shops}
    wins = {s["id"]: 0 for s in shops}
    round_list: list[int] = []
    round_counts: list[int] = []
    matched_new = 0
    unmatched_new = 0
    for r in rounds:
        seen: set[str] = set()
        for st in have[r]:
            sid = st.get("id") or ""
            if not sid or sid == ONLINE_SHOP_ID or sid in seen:
                continue
            seen.add(sid)
            if sid in wins:
                wins[sid] += 1
                matched_new += 1
            else:
                unmatched_new += 1
        round_list.append(r)
        round_counts.append(len(seen))

    # 새 회차 배출 횟수를 기존 값에 더한다.
    for sid, add in wins.items():
        old_counts[sid] = old_counts.get(sid, 0) + add

    shops_out = []
    for s in sorted(shops, key=lambda x: x["id"]):
        shops_out.append([s["id"], s["name"], s["addr"], s["lat"], s["lng"], old_counts.get(s["id"], 0), s.get("dong", ""),
                          s.get("tel", "")])
    payload = dict(current)
    payload["updated"] = datetime.now(KST).strftime("%Y-%m-%d")
    payload["winFrom"] = prev_from
    payload["winTo"] = target
    payload["winRounds"] = old_rounds + round_list
    payload["winRoundCounts"] = old_round_counts + round_counts
    payload["shops"] = shops_out
    write_shops_js(payload, out)
    print(f"[완료] {prev_to} → {target}회 반영 (새 회차 {len(rounds)}개, 매칭 {matched_new} · 미매칭 {unmatched_new})")
    print(f"[완료] 생성: {out} ({out.stat().st_size:,} bytes)")
    return 0


def cmd_build(cache: Path, out: Path, start: int | None, end: int | None) -> int:
    shops, have_pages, need_pages = load_cached_shops(cache)
    if not shops:
        print("[오류] 판매점 캐시가 없습니다. --refresh-shops 를 먼저 실행하세요.", file=sys.stderr)
        return 2
    if have_pages < need_pages:
        print(f"[경고] 판매점 캐시가 덜 받아졌습니다({have_pages}/{need_pages}쪽).")
    cached_rounds = sorted(
        int(p.stem) for p in (cache / "wins").glob("*.json") if p.stem.isdigit()
    )
    if not cached_rounds:
        print("[오류] 1등 배출 캐시가 없습니다. --backfill 을 먼저 실행하세요.", file=sys.stderr)
        return 2
    win_from = start if start is not None else max(WIN_FIRST_ROUND, min(cached_rounds))
    win_to = end if end is not None else max(cached_rounds)
    win_rounds = load_cached_win_rounds(cache, win_from, win_to)
    payload, matched, unmatched = build_shops_payload(shops, win_rounds, win_from, win_to)
    write_shops_js(payload, out)
    write_counts_summary(payload, matched, unmatched, len(shops))
    print(f"[완료] 생성: {out} ({out.stat().st_size:,} bytes)")
    return 0


def cmd_fill_phones(cache: Path, out: Path) -> int:
    """기존 www/shops.js 의 판매점 행 끝에 캐시된 전화번호(8번째 칸)만 채워 넣는다.

    회차별 1등 배출 캐시가 없어도 쓸 수 있고, 기존의 1등 배출 횟수·집계·출처·이용 조건은
    그대로 둔다. 판매점 목록 캐시(.cache/lotto-shops/shops)만 읽으므로 네트워크를 쓰지 않는다.
    """
    shops, have_pages, need_pages = load_cached_shops(cache)
    if not shops:
        print("[오류] 판매점 목록 캐시가 없습니다. --refresh-shops 를 먼저 실행하세요.", file=sys.stderr)
        return 2
    current = read_current_shops(out)
    if not current or not isinstance(current.get("shops"), list):
        print(f"[오류] {out} 를 읽지 못했습니다.", file=sys.stderr)
        return 2
    tel_by_id = {s["id"]: s.get("tel", "") for s in shops}
    rows_out = []
    newly = kept_old = unchanged = 0
    for row in current["shops"]:
        base = list(row[:7])
        while len(base) < 7:
            base.append("")
        old_tel = clean_tel(row[7]) if len(row) > 7 else ""
        tel = tel_by_id.get(str(row[0]), "") or old_tel
        if tel and not old_tel:
            newly += 1
        elif tel and tel == old_tel:
            unchanged += 1
        elif tel:
            kept_old += 1
        rows_out.append(base + [tel])
    payload = dict(current)
    payload["updated"] = datetime.now(KST).strftime("%Y-%m-%d")
    payload["shops"] = rows_out
    write_shops_js(payload, out)
    with_tel = sum(1 for r in rows_out if r[7])
    print(f"[전화번호] 판매점 {len(rows_out)}곳 중 {with_tel}곳에 전화번호 채움 "
          f"(새로 {newly} · 그대로 {unchanged} · 기존값 유지 {kept_old}) · 캐시 {have_pages}/{need_pages}쪽")
    if have_pages < need_pages:
        print(f"[경고] 판매점 캐시가 덜 받아졌습니다({have_pages}/{need_pages}쪽). 나머지는 다음 갱신 때 채워집니다.")
    print(f"[완료] 생성: {out} ({out.stat().st_size:,} bytes)")
    return 0


def cmd_status(cache: Path, out: Path) -> int:
    shops, have_pages, need_pages = load_cached_shops(cache)
    cached_rounds = sorted(int(p.stem) for p in (cache / "wins").glob("*.json") if p.stem.isdigit())
    print(f"[상태] 판매점 캐시 {have_pages}/{need_pages}쪽 · 판매점 {len(shops)}곳")
    if cached_rounds:
        print(f"[상태] 1등 배출 캐시 {len(cached_rounds)}회차 ({cached_rounds[0]}~{cached_rounds[-1]}회)")
    else:
        print("[상태] 1등 배출 캐시 없음")
    cur = read_current_shops(out)
    if cur:
        print(f"[상태] www/shops.js: 판매점 {len(cur.get('shops') or [])}곳 · 집계 {cur.get('winFrom')}~{cur.get('winTo')}회 "
              f"· updated {cur.get('updated')}")
    else:
        print("[상태] www/shops.js 없음")
    print(f"[상태] 저장소 최신 회차(data.json): {latest_round_from_repo()}회")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Seven Orbit 판매점 목록·1등 배출 갱신")
    parser.add_argument("--fetch", action="store_true", help="주간 증분: 새 회차 1등 배출만 반영 (기본 실행)")
    parser.add_argument("--refresh-shops", action="store_true", help="판매점 기본 목록 재수집")
    parser.add_argument("--backfill", action="store_true", help="1등 배출 과거 회차 수집")
    parser.add_argument("--build", action="store_true", help="캐시만으로 www/shops.js 다시 생성")
    parser.add_argument("--fill-phones", action="store_true", help="기존 shops.js 에 캐시된 전화번호(8번째 칸)만 채워 넣기(네트워크 없음)")
    parser.add_argument("--status", action="store_true", help="진행 상황 출력")
    parser.add_argument("--from", dest="start", type=int, default=WIN_FIRST_ROUND, help="--backfill 시작 회차 (기본 262)")
    parser.add_argument("--to", dest="end", type=int, default=None, help="--backfill/--fetch 대상 끝 회차")
    parser.add_argument("--round", type=int, default=None, help="--fetch 대상 회차 (기본: data.json latestRound)")
    parser.add_argument("--out", type=Path, default=SHOPS_JS_PATH, help="출력 www/shops.js 경로")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE, help="캐시 디렉터리 (기본 .cache/lotto-shops)")
    parser.add_argument("--delay", type=float, default=0.9, help="요청 사이 최소 간격(초), 기본 0.9")
    parser.add_argument("--jitter", type=float, default=0.4, help="요청 간격에 무작위로 더하는 초(기본 0.4 — 기계적 간격을 피함)")
    parser.add_argument("--chunk-limit", type=int, default=None, help="이번 실행에서 보낼 최대 요청 수(나눠 실행용)")
    args = parser.parse_args()

    cache: Path = args.cache_dir
    cache.mkdir(parents=True, exist_ok=True)
    out: Path = args.out

    if args.status:
        return cmd_status(cache, out)

    if args.build:
        return cmd_build(cache, out, args.start if args.start != WIN_FIRST_ROUND else None, args.end)

    if args.fill_phones:
        return cmd_fill_phones(cache, out)

    fetcher = Fetcher(delay=args.delay, chunk_limit=args.chunk_limit, jitter=args.jitter)
    try:
        if args.refresh_shops:
            cmd_refresh_shops(cache, fetcher)
            if args.backfill:
                end = args.end or latest_round_from_repo() or WIN_FIRST_ROUND
                return cmd_backfill(cache, fetcher, args.start, end, out)
            return 0
        if args.backfill:
            end = args.end or latest_round_from_repo()
            if end <= 0:
                print("[오류] 대상 회차를 알 수 없습니다. --to N 을 지정하세요.", file=sys.stderr)
                return 2
            if fetcher.budget_left() is False:
                return 0
            return cmd_backfill(cache, fetcher, args.start, end, out)
        if args.fetch:
            return cmd_fetch(cache, fetcher, out, args.round)
        parser.error("--fetch / --refresh-shops / --backfill / --build / --fill-phones / --status 중 하나를 지정하세요.")
    except Blocked as exc:
        print(f"[차단] {exc}", file=sys.stderr)
        return 3
    except RuntimeError as exc:
        print(f"[오류] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
