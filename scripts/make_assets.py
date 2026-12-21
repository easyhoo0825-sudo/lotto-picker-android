#!/usr/bin/env python3
"""Seven Orbit - 로또 번호 브랜드 에셋 생성 스크립트 (골드 궤도 스피어).

원본 로고: store/logo_gold_1024.png (1024×1024)
생성 파일
  * store/icon_512.png / store/icon_1024_master.png   (스토어 앱 아이콘)
  * store/feature_graphic_1024x500.png                (피처 그래픽)
  * www/assets/hero-bg.jpg                            (앱 상단 히어로 배경 - 남색)
  * android/app/src/main/res/mipmap-*/ic_launcher*.png (런처 아이콘 3종 × 5밀도)
  * android/app/src/main/res/drawable*/splash.png      (스플래시: 골드 스피어 + Seven Orbit)

1.0.0 제출본(4색 볼 아이콘)은 store/*_v1_backup.png 로 보존되어 있다.
인트로/헤더에 인라인으로 넣는 WebP data URI 는 index.html 안에 들어 있으므로
로고를 바꾸면 index.html 의 data:image/webp;base64 값도 함께 바꿔야 한다.

필요 패키지: Pillow, numpy
사용법: python3 scripts/make_assets.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / "store" / "logo_gold_1024.png"

FONT_CANDIDATES = [
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "C:/Windows/Fonts/malgun.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if Path(p).exists()), None)

BG = (15, 17, 21)  # #0F1115
GOLD_STOPS = [(0.0, (246, 226, 179)), (0.52, (217, 173, 82)), (1.0, (182, 138, 53))]


def find_font() -> str:
    if FONT_PATH is None:
        raise SystemExit("한글 폰트를 찾지 못했습니다. FONT_CANDIDATES 에 경로를 추가하세요.")
    return FONT_PATH


def crop_square(im: Image.Image, cx: float, cy: float, size: int) -> Image.Image:
    left = int(round(cx - size / 2))
    top = int(round(cy - size / 2))
    return im.crop((left, top, left + size, top + size))


def feathered_circle(im: Image.Image, size: int, solid: float = 0.80) -> Image.Image:
    """정사각 이미지를 원형으로 부드럽게 오려낸 RGBA."""
    img = im.resize((size, size), Image.LANCZOS).convert("RGBA")
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx - (size - 1) / 2) / (size / 2)
    ny = (yy - (size - 1) / 2) / (size / 2)
    r = np.sqrt(nx * nx + ny * ny)
    t = np.clip((r - solid) / (1.0 - solid), 0.0, 1.0)
    alpha = (1.0 - t * t * (3.0 - 2.0 * t)) * 255.0
    arr = np.asarray(img).copy()
    arr[..., 3] = np.minimum(arr[..., 3], alpha.astype(np.uint8))
    return Image.fromarray(arr, "RGBA")


def radial_bg(w: int, h: int, glow_cx: float, glow_cy: float, glow_r: float,
              glow_color=(196, 150, 62), glow_alpha: float = 0.22) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[..., 0], rgb[..., 1], rgb[..., 2] = BG
    d2 = ((xx - glow_cx) ** 2 + (yy - glow_cy) ** 2) / (glow_r ** 2)
    g = np.exp(-d2 * 1.8) * glow_alpha
    for i in range(3):
        rgb[..., i] = rgb[..., i] * (1 - g) + glow_color[i] * g
    vx = (xx / max(w - 1, 1) - 0.5) * 2
    vy = (yy / max(h - 1, 1) - 0.5) * 2
    rgb *= np.clip(1.0 - 0.16 * np.sqrt(vx * vx + vy * vy), 0.0, 1.0)[..., None]
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def gold_gradient(size: tuple[int, int]) -> Image.Image:
    w, h = size
    t = np.linspace(0, 1, max(h, 1))
    stops = np.array([s[1] for s in GOLD_STOPS], dtype=np.float32)
    pos = np.array([s[0] for s in GOLD_STOPS], dtype=np.float32)
    col = np.stack([np.interp(t, pos, stops[:, c]) for c in range(3)], axis=1).astype(np.uint8)
    return Image.fromarray(np.repeat(col[:, None, :], w, axis=1), "RGB")


def draw_gold_text(img: Image.Image, xy: tuple[float, float], text: str,
                   font: ImageFont.FreeTypeFont, anchor: str = "la") -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).text(xy, text, font=font, fill=255, anchor=anchor)
    bbox = mask.getbbox()
    if not bbox:
        return img
    grad = gold_gradient((bbox[2] - bbox[0], bbox[3] - bbox[1]))
    layer = Image.new("RGB", img.size, (0, 0, 0))
    layer.paste(grad, (bbox[0], bbox[1]))
    img.paste(layer, (0, 0), mask)
    return img


def circle_mask(size: int) -> Image.Image:
    big = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(big).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    return big.resize((size, size), Image.LANCZOS)


def make_hero_bg(w: int = 1080, h: int = 620) -> Image.Image:
    """상단 히어로 배경: 짙은 남색 대각선 그라데이션."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip(0.28 * (xx / (w - 1)) + 0.72 * (yy / (h - 1)), 0.0, 1.0)
    c0 = np.array([13, 20, 36], dtype=np.float32)
    c1 = np.array([30, 49, 99], dtype=np.float32)
    rgb = c0 + (c1 - c0) * t[..., None]
    d2 = ((xx - 0.84 * w) ** 2 + (yy - 0.08 * h) ** 2) / (0.62 * max(w, h)) ** 2
    rgb += np.exp(-d2 * 2.0)[..., None] * np.array([44, 78, 160], dtype=np.float32) * 0.60
    d2b = ((xx - 0.05 * w) ** 2 + (yy - 0.95 * h) ** 2) / (0.55 * max(w, h)) ** 2
    rgb += np.exp(-d2b * 2.4)[..., None] * np.array([30, 64, 120], dtype=np.float32) * 0.35
    stripe = (np.sin((xx * 0.86 + yy * 0.62) / 30.0) * 0.5 + 0.5) ** 9
    rgb += stripe[..., None] * np.array([34, 58, 118], dtype=np.float32) * 0.16
    vx = (xx / (w - 1) - 0.5) * 2
    vy = (yy / (h - 1) - 0.5) * 2
    rgb *= np.clip(1.0 - 0.28 * np.sqrt(vx * vx + vy * vy), 0.0, 1.0)[..., None]
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def main() -> int:
    if not LOGO.is_file():
        raise SystemExit(f"원본 로고가 없습니다: {LOGO}")
    font_path = find_font()
    src = Image.open(LOGO).convert("RGB")
    store = ROOT / "store"
    res = ROOT / "android" / "app" / "src" / "main" / "res"
    (ROOT / "www" / "assets").mkdir(parents=True, exist_ok=True)

    # 스토어 아이콘
    icon_crop = crop_square(src, 512, 508, 820)
    icon_crop.resize((1024, 1024), Image.LANCZOS).convert("RGB").save(store / "icon_1024_master.png", optimize=True)
    icon_crop.resize((512, 512), Image.LANCZOS).convert("RGB").save(store / "icon_512.png", optimize=True)
    print("icon_512.png / icon_1024_master.png 생성")

    # 피처 그래픽 1024×500
    fw, fh = 1024, 500
    feat = radial_bg(fw, fh, 800, 250, 300, glow_alpha=0.30).convert("RGBA")
    sphere_d = 430
    sphere = feathered_circle(crop_square(src, 512, 508, 860), sphere_d, solid=0.78)
    feat.alpha_composite(sphere, (800 - sphere_d // 2, 250 - sphere_d // 2))
    feat_rgb = feat.convert("RGB")
    feat_rgb = draw_gold_text(feat_rgb, (58, 118), "Seven Orbit", ImageFont.truetype(font_path, 82), anchor="la")
    d = ImageDraw.Draw(feat_rgb)
    d.text((62, 222), "로또 번호", font=ImageFont.truetype(font_path, 40), fill=(203, 182, 138))
    d.line((62, 286, 262, 286), fill=(150, 120, 62), width=2)
    d.text((62, 308), "1~45번 당첨 통계로 뽑는 참고용 조합", font=ImageFont.truetype(font_path, 24), fill=(182, 186, 196))
    d.text((62, 346), "동행복권 공식 앱 아님 · 당첨을 보장하지 않습니다", font=ImageFont.truetype(font_path, 18), fill=(126, 132, 144))
    feat_rgb.save(store / "feature_graphic_1024x500.png", optimize=True)
    print("feature_graphic_1024x500.png 생성")

    # 히어로 배경
    make_hero_bg().save(ROOT / "www" / "assets" / "hero-bg.jpg", quality=88, optimize=True)
    print("www/assets/hero-bg.jpg 생성")

    if res.exists():
        densities = {"mdpi": 1.0, "hdpi": 1.5, "xhdpi": 2.0, "xxhdpi": 3.0, "xxxhdpi": 4.0}
        mask = circle_mask(1024)
        for name, mult in densities.items():
            folder = res / f"mipmap-{name}"
            folder.mkdir(parents=True, exist_ok=True)
            launcher = int(round(48 * mult))
            ic = icon_crop.resize((launcher, launcher), Image.LANCZOS).convert("RGB")
            ic.save(folder / "ic_launcher.png", optimize=True)
            rnd = ic.convert("RGBA")
            rnd.putalpha(mask.resize((launcher, launcher), Image.LANCZOS))
            rnd.save(folder / "ic_launcher_round.png", optimize=True)
            canvas = int(round(108 * mult))
            fg = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
            img_d = max(2, int(round(canvas * 0.80)))
            logo = feathered_circle(crop_square(src, 512, 508, 860), img_d, solid=0.80)
            off = (canvas - img_d) // 2
            fg.alpha_composite(logo, (off, off))
            fg.save(folder / "ic_launcher_foreground.png", optimize=True)
        print(f"Android 런처 아이콘 {len(densities)}개 밀도 갱신")

        for p in sorted(res.glob("drawable*/splash.png")):
            w, h = Image.open(p).size
            img = radial_bg(w, h, w / 2, h * 0.42, min(w, h) * 0.52, glow_alpha=0.26).convert("RGBA")
            logo_d = int(min(w, h) * 0.46)
            logo = feathered_circle(crop_square(src, 512, 508, 860), logo_d, solid=0.78)
            top = int(h * 0.41) - logo_d // 2
            img.alpha_composite(logo, ((w - logo_d) // 2, top))
            rgb = img.convert("RGB")
            title_size = max(16, int(min(w, h) * 0.062))
            sub_size = max(10, int(min(w, h) * 0.032))
            ty = int(h * 0.41) + int(logo_d * 0.40)
            rgb = draw_gold_text(rgb, (w / 2, ty), "Seven Orbit", ImageFont.truetype(font_path, title_size), anchor="mm")
            ImageDraw.Draw(rgb).text((w / 2, ty + int(title_size * 1.05)), "로또 번호",
                                     font=ImageFont.truetype(font_path, sub_size),
                                     fill=(167, 151, 120), anchor="mm")
            rgb.save(p, optimize=True)
        print("Android 스플래시 갱신")
    else:
        print("android/ 폴더가 없어 런처 아이콘·스플래시는 건너뜀")

    print("완료")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
