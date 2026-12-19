#!/usr/bin/env python3
"""로또 번호 추천기 브랜드 에셋 생성 스크립트.

생성 파일
  * store/icon_512.png                  (512×512, Google Play 앱 아이콘)
  * store/feature_graphic_1024x500.png  (1024×500, Google Play 그래픽 이미지)
  * store/icon_1024_master.png          (1024×1024 원본)
  * www/assets/hero-bg.jpg              (앱 상단 히어로 배경)
  * android/app/src/main/res/mipmap-*/ic_launcher*.png  (런처 아이콘)
  * android/app/src/main/res/drawable-*/splash.png      (스플래시)

필요 패키지: Pillow, numpy
사용법: python3 scripts/make_assets.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

FONT_CANDIDATES = [
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "C:/Windows/Fonts/malgun.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if Path(p).exists()), None)

# 동행복권 공식 공 색상 계열 (1~10 노랑 / 11~20 파랑 / 21~30 빨강 / 41~45 초록)
COLORS = {
    "yellow": (251, 196, 0),
    "blue": (105, 200, 242),
    "red": (255, 114, 114),
    "green": (176, 216, 64),
    "gray": (156, 163, 175),
    "navy": (20, 24, 31),
}


def find_font() -> str:
    if FONT_PATH is None:
        raise SystemExit("한글 폰트를 찾지 못했습니다. FONT_CANDIDATES 에 경로를 추가하세요.")
    return FONT_PATH


def make_ball(diameter: int, color: tuple[int, int, int], number: int | None = None,
              font_path: str | None = None, label: str | None = None) -> Image.Image:
    """광택 있는 로또 공 한 개를 RGBA 이미지로 그린다."""
    S = 4
    size = int(diameter * S)
    R = size / 2.0
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx - size / 2 + 0.5) / R
    ny = (yy - size / 2 + 0.5) / R
    rho2 = nx * nx + ny * ny
    rho = np.sqrt(rho2)
    nz = np.sqrt(np.clip(1.0 - rho2, 0.0, 1.0))

    L = np.array([-0.35, -0.45, 0.82], dtype=np.float32)
    L /= np.linalg.norm(L)
    diff = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0.0, 1.0)

    base = np.array(color, dtype=np.float32) / 255.0
    rgb = base[None, None, :] * (0.58 + 0.50 * diff)[..., None]

    # 아래쪽 은은한 반사광
    rim = np.exp(-(((nx - 0.50) ** 2 + (ny - 0.60) ** 2) / 0.32)) * 0.20
    rgb = rgb + rim[..., None] * (1.0 - base[None, None, :])

    # 하이라이트
    spec = np.exp(-(((nx + 0.36) ** 2 + (ny + 0.42) ** 2) / 0.050)) * 0.32
    spec2 = np.exp(-(((nx + 0.28) ** 2 + (ny + 0.33) ** 2) / 0.012)) * 0.55
    rgb = np.clip(rgb + (spec + spec2)[..., None], 0.0, 1.0)

    # 테두리 안티앨리어싱
    alpha = (np.clip((1.0 - rho) * R, 0.0, 1.0) * 255.0).astype(np.uint8)
    arr = np.dstack([(rgb * 255.0).astype(np.uint8), alpha])
    img = Image.fromarray(arr, "RGBA")

    text = label if label is not None else (str(number) if number is not None else None)
    if text:
        draw = ImageDraw.Draw(img)
        font = ImageFont.truetype(font_path, int(size * (0.48 if len(text) < 3 else 0.40)))
        stroke = max(1, int(size * 0.014))
        draw.text((size / 2, size / 2 + size * 0.015), text, font=font,
                  fill=(17, 18, 20, 255), anchor="mm",
                  stroke_width=stroke, stroke_fill=(17, 18, 20, 255))
    return img.resize((int(diameter), int(diameter)), Image.LANCZOS)


def make_background(w: int, h: int) -> Image.Image:
    """짙은 남색 대각선 그라데이션 + 은은한 글로우/패턴 배경."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tx = xx / max(w - 1, 1)
    ty = yy / max(h - 1, 1)
    t = np.clip(0.28 * tx + 0.72 * ty, 0.0, 1.0)
    c0 = np.array([13, 20, 36], dtype=np.float32)
    c1 = np.array([30, 49, 99], dtype=np.float32)
    rgb = c0[None, None, :] + (c1 - c0)[None, None, :] * t[..., None]

    # 우상단 글로우
    gx, gy = 0.84 * w, 0.08 * h
    d2 = ((xx - gx) ** 2 + (yy - gy) ** 2) / (0.62 * max(w, h)) ** 2
    rgb += np.exp(-d2 * 2.0)[..., None] * np.array([44, 78, 160], dtype=np.float32) * 0.60

    # 좌하단 은은한 청록 글로우
    d2b = ((xx - 0.05 * w) ** 2 + (yy - 0.95 * h) ** 2) / (0.55 * max(w, h)) ** 2
    rgb += np.exp(-d2b * 2.4)[..., None] * np.array([30, 64, 120], dtype=np.float32) * 0.35

    # 사선 스트라이프 패턴
    stripe = (np.sin((xx * 0.86 + yy * 0.62) / 30.0) * 0.5 + 0.5) ** 9
    rgb += stripe[..., None] * np.array([34, 58, 118], dtype=np.float32) * 0.16

    # 비네트
    vx = (xx / max(w - 1, 1) - 0.5) * 2.0
    vy = (yy / max(h - 1, 1) - 0.5) * 2.0
    vig = np.clip(1.0 - 0.28 * np.sqrt(vx * vx + vy * vy), 0.0, 1.0)
    rgb *= vig[..., None]

    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def ball_layout(scale: float = 1.0, cx: float = 512.0, cy: float = 512.0):
    """1024 기준 공 배치: (cx, cy, 지름, 색, 숫자)."""
    items = [
        (258, 262, 196, "green", 44),
        (742, 318, 268, "blue", 18),
        (704, 726, 300, "red", 27),
        (404, 548, 470, "yellow", 7),
    ]
    out = []
    for x, y, d, cname, num in items:
        out.append((cx + (x - 512) * scale, cy + (y - 512) * scale, d * scale, cname, num))
    return out


def compose_icon(size: int = 1024, foreground: bool = False, font_path: str | None = None) -> Image.Image:
    W = size
    if foreground:
        img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        # 적응형 아이콘 안전 영역(가운데 66/108) 안에 들어오도록 축소
        scale = 0.60
    else:
        img = make_background(W, W).convert("RGBA")
        scale = 0.90
    k = W / 1024.0
    for x, y, d, cname, num in ball_layout(scale=scale):
        diameter = max(2, int(round(d * k)))
        ball = make_ball(diameter, COLORS[cname], num, font_path)
        px = int(round(x * k - diameter / 2))
        py = int(round(y * k - diameter / 2))
        img.alpha_composite(ball, (px, py))
    return img


def compose_feature() -> Image.Image:
    W, H = 1024, 500
    font_path = find_font()
    img = make_background(W, H).convert("RGBA")

    # 오른쪽 공 클러스터 (무대 뒤 은은한 원)
    deco = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    dd.ellipse((566, 28, 1046, 508), fill=(90, 130, 230, 22))
    img.alpha_composite(deco)

    cluster = [
        (630, 318, 130, "green", 44),
        (838, 362, 122, "gray", 33),
        (806, 132, 134, "blue", 18),
        (920, 226, 138, "red", 27),
    ]
    for x, y, d, cname, num in cluster:
        ball = make_ball(d, COLORS[cname], num, font_path)
        img.alpha_composite(ball, (int(x - d / 2), int(y - d / 2)))
    # 가운데 큰 노란 공
    ball = make_ball(184, COLORS["yellow"], 7, font_path)
    img.alpha_composite(ball, (int(720 - 92), int(252 - 92)))

    draw = ImageDraw.Draw(img)
    # 왼쪽 텍스트 블록
    title_font = ImageFont.truetype(font_path, 72)
    sub_font = ImageFont.truetype(font_path, 27)
    small_font = ImageFont.truetype(font_path, 19)
    x0 = 56
    draw.text((x0, 138), "로또 번호 추천기", font=title_font, fill=(255, 255, 255, 255),
              stroke_width=2, stroke_fill=(255, 255, 255, 255))
    draw.text((x0, 238), "1~45번 당첨 통계로 뽑는 참고용 조합", font=sub_font, fill=(203, 213, 225, 255))
    draw.text((x0, 278), "분산·균형 필터로 번호를 골라 드려요", font=sub_font, fill=(203, 213, 225, 255))
    draw.text((x0, 348), "동행복권 공식 앱이 아닌 참고용 도구 · 당첨을 보장하지 않습니다", font=small_font,
              fill=(148, 163, 184, 255))
    return img.convert("RGB")


def compose_hero_bg() -> Image.Image:
    return make_background(1080, 620)


def make_splash(w: int, h: int, font_path: str) -> Image.Image:
    img = Image.new("RGB", (w, h), (20, 24, 31))
    logo_d = int(min(w, h) * 0.56)
    # 투명 배경 위에 공만 그린 로고를 올려 사각형 경계가 보이지 않게 한다.
    logo = compose_icon(1024, foreground=True, font_path=font_path).resize((logo_d, logo_d), Image.LANCZOS)
    img.paste(logo, ((w - logo_d) // 2, int(h * 0.40) - logo_d // 2), logo)
    draw = ImageDraw.Draw(img)
    name_size = max(18, int(min(w, h) * 0.055))
    font = ImageFont.truetype(font_path, name_size)
    draw.text((w / 2, int(h * 0.40) + int(logo_d * 0.33) + name_size), "로또 번호 추천기",
              font=font, fill=(244, 245, 247), anchor="mm",
              stroke_width=max(1, name_size // 40), stroke_fill=(244, 245, 247))
    return img


def main() -> int:
    font_path = find_font()
    store = ROOT / "store"
    store.mkdir(parents=True, exist_ok=True)
    (ROOT / "www" / "assets").mkdir(parents=True, exist_ok=True)

    master = compose_icon(1024, foreground=False, font_path=font_path).convert("RGB")
    master.save(store / "icon_1024_master.png")
    master.resize((512, 512), Image.LANCZOS).save(store / "icon_512.png")
    print("icon_512.png / icon_1024_master.png 생성")

    feature = compose_feature()
    feature.save(store / "feature_graphic_1024x500.png")
    print("feature_graphic_1024x500.png 생성")

    hero = compose_hero_bg()
    hero.save(ROOT / "www" / "assets" / "hero-bg.jpg", quality=88, optimize=True)
    print("www/assets/hero-bg.jpg 생성")

    res = ROOT / "android" / "app" / "src" / "main" / "res"
    if res.exists():
        densities = {"mdpi": 1.0, "hdpi": 1.5, "xhdpi": 2.0, "xxhdpi": 3.0, "xxxhdpi": 4.0}
        icon_master = compose_icon(1024, foreground=False, font_path=font_path)
        fg_master = compose_icon(1024, foreground=True, font_path=font_path)
        round_master = icon_master.copy()
        mask = Image.new("L", (1024, 1024), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 1023, 1023), fill=255)
        round_master.putalpha(mask)

        for name, mult in densities.items():
            d = res / f"mipmap-{name}"
            d.mkdir(parents=True, exist_ok=True)
            launcher = int(48 * mult)
            icon_master.resize((launcher, launcher), Image.LANCZOS).convert("RGB").save(d / "ic_launcher.png")
            round_master.resize((launcher, launcher), Image.LANCZOS).save(d / "ic_launcher_round.png")
            fg = int(108 * mult)
            fg_master.resize((fg, fg), Image.LANCZOS).save(d / "ic_launcher_foreground.png")

        splash_jobs = []
        for p in res.glob("drawable*/splash.png"):
            with Image.open(p) as im:
                splash_jobs.append((p, im.size))
        for p, (w, h) in splash_jobs:
            make_splash(w, h, font_path).save(p, optimize=True)
        print(f"Android 아이콘 {len(densities)}개 밀도, 스플래시 {len(splash_jobs)}장 갱신")
    else:
        print("android/ 폴더가 없어 런처 아이콘·스플래시는 건너뜀")

    print("완료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
