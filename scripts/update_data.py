#!/usr/bin/env python3
"""로또 번호 추천기 — 주간 당첨 통계 갱신 스크립트 (android-lotto-app 전용).

동행복권 공식 당첨 결과 API에서 전체 회차를 받아
1~45번 통계와 회차별 1등 당첨자 명수·1인당 당첨금(rounds)을 정리하고
아래 두 파일을 동시에 다시 쓴다.
  * www/data.js  — 앱에 내장되는 오프라인 기본 데이터 (window.LOTTO_DATA = {...};)
  * data.json    — GitHub Pages(https://easyhoo0825-sudo.github.io/lotto-picker-android/data.json)
                   로 공개되는 순수 JSON. 앱이 시작 시 fetch 해서 자동 업데이트한다.
(mini-apps/lotto-picker/update_data.py 와 같은 수집·계산 로직이며,
 이 저장소에서는 위 두 파일을 함께 갱신하도록 독립 실행 가능하게 정리했다.)

사용법:
    python3 scripts/update_data.py --fetch           # 공식 API에서 받아 www/data.js + data.json 갱신
    python3 scripts/update_data.py --json file.json  # 미리 받아 둔 공식 JSON으로 갱신
    python3 scripts/update_data.py --fetch --csv downloads/lotto_stats.csv  # CSV도 함께 저장

GitHub Actions: .github/workflows/update-data.yml (매주 토요일 밤 KST 자동 실행)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_JS_PATH = ROOT / "www" / "data.js"
DATA_JSON_PATH = ROOT / "data.json"

API_URL = "https://www.dhlottery.co.kr/lt645/selectPstLt645Info.do?srchLtEpsd=all"
KST = timezone(timedelta(hours=9))

CSV_HEADER = [
    "번호",
    "1등_횟수",
    "회차대비_출현율(%)",
    "전체추첨공대비_점유율(%)",
    "보너스_횟수",
    "보너스_비율(%)",
    "합계_횟수",
]


def fetch_official() -> bytes:
    """동행복권 공식 API에서 전체 회차 JSON을 내려받는다."""
    req = urllib.request.Request(
        API_URL,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
            ),
            "Referer": "https://www.dhlottery.co.kr/gameResult.do?method=byWin",
            "Accept": "application/json, text/javascript, */*; q=0.01",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}")
        return resp.read()


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def to_int(value) -> int:
    """API 값이 문자열·None 이어도 안전하게 정수로 바꾼다."""
    try:
        return int(str(value).strip()) if value is not None else 0
    except (TypeError, ValueError):
        return 0


def load_rounds_from_bytes(raw: bytes) -> list[dict]:
    """공식 API JSON 바이트를 읽어 회차 오름차순의 정리된 레코드 목록을 돌려준다."""
    payload = json.loads(raw.decode("utf-8-sig"))
    records = payload["data"]["list"]
    if not isinstance(records, list) or not records:
        raise ValueError("응답에 회차 목록이 없습니다")

    rounds: dict[int, dict] = {}
    for rec in records:
        try:
            epsd = int(rec["ltEpsd"])
        except (KeyError, TypeError, ValueError):
            continue
        if epsd <= 0:
            continue
        mains = [int(rec[f"tm{i}WnNo"]) for i in range(1, 7)]
        bonus = int(rec["bnsWnNo"])
        if not all(1 <= n <= 45 for n in mains) or not (1 <= bonus <= 45):
            continue
        if len(set(mains)) != 6:
            continue
        ymd = str(rec.get("ltRflYmd") or "").strip()
        date = f"{ymd[0:4]}-{ymd[4:6]}-{ymd[6:8]}" if len(ymd) == 8 and ymd.isdigit() else ymd
        rounds[epsd] = {
            "round": epsd,
            "date": date,
            "numbers": sorted(mains),
            "bonus": bonus,
            # 공식 API 의 1등 당첨자 명수(rnk1WnNope) 와 1인당 1등 당첨금(rnk1WnAmt, 원)
            "winners": to_int(rec.get("rnk1WnNope")),
            "prize": to_int(rec.get("rnk1WnAmt")),
            # 2·3등 1인당 당첨금(원) — 토요일 당첨 결과 알림의 2·3등 당첨금·평균 계산에 쓴다.
            "prize2": to_int(rec.get("rnk2WnAmt")),
            "prize3": to_int(rec.get("rnk3WnAmt")),
        }
    if not rounds:
        raise RuntimeError("회차 데이터를 찾지 못했습니다")
    return [rounds[r] for r in sorted(rounds)]


def compute_stats(rounds: list[dict]) -> dict:
    latest = rounds[-1]
    round_count = latest["round"]
    main_counts = {n: 0 for n in range(1, 46)}
    bonus_counts = {n: 0 for n in range(1, 46)}
    for rec in rounds:
        for n in rec["numbers"]:
            main_counts[n] += 1
        bonus_counts[rec["bonus"]] += 1

    stats = []
    for n in range(1, 46):
        mc = main_counts[n]
        bc = bonus_counts[n]
        stats.append(
            {
                "no": n,
                "mainCount": mc,
                "mainRoundPct": round(mc / round_count * 100, 2),
                "mainBallPct": round(mc / (round_count * 6) * 100, 2),
                "bonusCount": bc,
                "bonusPct": round(bc / round_count * 100, 2),
                "totalCount": mc + bc,
            }
        )
    return {
        "latestRound": round_count,
        "latestDate": latest["date"],
        "latestNumbers": latest["numbers"],
        "latestBonus": latest["bonus"],
        "stats": stats,
    }


def write_csv(stats: dict, csv_path: Path) -> None:
    rounds = stats["latestRound"]
    rows = [
        [
            str(s["no"]),
            str(s["mainCount"]),
            f"{s['mainCount'] / rounds * 100:.2f}",
            f"{s['mainCount'] / (rounds * 6) * 100:.2f}",
            str(s["bonusCount"]),
            f"{s['bonusCount'] / rounds * 100:.2f}",
            str(s["totalCount"]),
        ]
        for s in stats["stats"]
    ]
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = csv_path.with_name(csv_path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADER)
        w.writerows(rows)
    os.replace(tmp, csv_path)


def build_payload(stats: dict, rounds: list[dict]) -> dict:
    # rounds 는 최신 회차 우선, 컴팩트한 짧은 키로 저장한다.
    #   r=회차, d=추첨일, w=1등 당첨자 명수, p=1인당 1등 당첨금(원), n=당첨번호 6개, b=보너스
    #   p2=1인당 2등 당첨금(원), p3=1인당 3등 당첨금(원) — 4등 50,000원·5등 5,000원은 고정
    rounds_out = [
        {
            "r": r["round"],
            "d": r["date"],
            "w": r.get("winners", 0),
            "p": r.get("prize", 0),
            "p2": r.get("prize2", 0),
            "p3": r.get("prize3", 0),
            "n": r["numbers"],
            "b": r["bonus"],
        }
        for r in reversed(rounds)
    ]
    return {
        "latestRound": stats["latestRound"],
        "latestDate": stats["latestDate"],
        "latestNumbers": stats["latestNumbers"],
        "latestBonus": stats["latestBonus"],
        "stats": stats["stats"],
        "rounds": rounds_out,
    }


def write_data_js(payload: dict, path: Path) -> None:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    js = (
        "// 자동 생성 파일: android-lotto-app/scripts/update_data.py\n"
        "// 매주 새 회차가 나오면 이 스크립트를 --fetch 로 실행해 갱신하세요.\n"
        "// rounds(최신 회차 우선): r=회차, d=추첨일, w=1등 당첨자 명수, p=1인당 1등 당첨금(원), p2=2등, p3=3등(원), n=당첨번호, b=보너스\n"
        f"window.LOTTO_DATA = {body};\n"
    )
    atomic_write(path, js.encode("utf-8"))


def write_data_json(payload: dict, path: Path) -> None:
    """GitHub Pages 에서 앱이 fetch 하는 순수 JSON (window.LOTTO_DATA 와 같은 객체)."""
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    atomic_write(path, (body + "\n").encode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="로또 번호 추천기 데이터 갱신")
    parser.add_argument("--fetch", action="store_true", help="동행복권 공식 API에서 받아 갱신")
    parser.add_argument("--json", type=Path, help="미리 받아 둔 공식 JSON 파일로 갱신")
    parser.add_argument("--out", type=Path, default=DATA_JS_PATH, help="출력 data.js 경로 (www/data.js)")
    parser.add_argument("--out-json", type=Path, default=DATA_JSON_PATH, help="출력 data.json 경로 (GitHub Pages 루트)")
    parser.add_argument("--csv", type=Path, help="통계 CSV 도 함께 저장")
    args = parser.parse_args()

    if args.json is not None:
        raw = args.json.read_bytes()
    elif args.fetch:
        print(f"[fetch] {API_URL}")
        raw = fetch_official()
    else:
        parser.error("--fetch 또는 --json 을 지정하세요.")

    try:
        rounds = load_rounds_from_bytes(raw)
    except Exception as exc:  # noqa: BLE001
        print(f"[error] 응답을 해석하지 못했습니다: {exc}", file=sys.stderr)
        return 1

    stats = compute_stats(rounds)
    payload = build_payload(stats, rounds)
    write_data_js(payload, args.out)
    write_data_json(payload, args.out_json)
    if args.csv is not None:
        write_csv(stats, args.csv)

    latest = rounds[-1]
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    print(f"[완료] 기준 회차: {stats['latestRound']}회 ({stats['latestDate']})")
    print(f"[완료] 최신 당첨번호: {', '.join(map(str, stats['latestNumbers']))} + 보너스 {stats['latestBonus']}")
    print(f"[완료] 생성: {args.out} (1~45번 {len(stats['stats'])}개, 역대 당첨자 {len(rounds)}회차)")
    print(f"[완료] 생성: {args.out_json} (GitHub Pages 자동 업데이트용 JSON)")
    print(f"[완료] 최신 1등: {latest.get('winners', 0)}명 · 1인당 {latest.get('prize', 0):,}원")
    print(f"[완료] 최신 2등: 1인당 {latest.get('prize2', 0):,}원 · 3등: 1인당 {latest.get('prize3', 0):,}원")
    print(f"[완료] 실행 시각: {now}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
