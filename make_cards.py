import os
import re
import textwrap
import requests
import unicodedata
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# =========================
# 기본 설정
# =========================
DOC_PATH = "guide.txt"
RES_DIR = "res"
FONTS_DIR = "fonts"
COVERS_DIR = "covers"
OUTPUT_DIR = "output"

FONT_BOLD = os.path.join(FONTS_DIR, "NotoSansCJKkr-Bold.otf")
FONT_REGULAR = os.path.join(FONTS_DIR, "NotoSansCJKkr-Regular.otf")

CANVAS_W = 1024
CANVAS_H = 1024

os.makedirs(COVERS_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# =========================
# 커버 URL 매핑
# =========================
COVER_URLS = {
    # 기존 커버 매핑
    "SDMU-171": "https://www.javdatabase.com/covers/full/1s/1sdmu00171pl.webp",
    "SDDE-368": "https://www.javdatabase.com/covers/full/1s/1sdde00368pl.webp",
    "SDDE-465": "https://www.javdatabase.com/covers/full/1s/1sdde00465pl.webp",
    "CAWD-238": "https://www.javdatabase.com/covers/full/ca/cawd00238pl.webp",
    "MNGS-045": "https://www.javdatabase.com/covers/full/mn/mngs00045pl.webp",
    "HMN-707":  "https://www.javdatabase.com/covers/full/hm/hmn00707pl.webp",
    "IPX-018":  "https://www.javdatabase.com/covers/full/ip/ipx00018pl.webp",
    "IPX-104":  "https://www.javdatabase.com/covers/full/ip/ipx00104pl.webp",
    "IPX-177":  "https://www.javdatabase.com/covers/full/ip/ipx00177pl.webp",
    "STAR-347": "https://www.javdatabase.com/covers/full/1s/1star00347pl.webp",
    "STAR-359": "https://www.javdatabase.com/covers/full/1s/1star00359pl.webp",
    "STAR-656": "https://www.javdatabase.com/covers/full/1s/1star00656pl.webp",
    "SDDE-376": "https://www.javdatabase.com/covers/full/1s/1sdde00376pl.webp",
    "SDDE-404": "https://www.javdatabase.com/covers/full/1s/1sdde00404pl.webp",
    "SDDE-418": "https://www.javdatabase.com/covers/full/1s/1sdde00418pl.webp",
    # Vol.02 추천작 커버 매핑
    "IPX-235": "https://www.javdatabase.com/covers/full/ip/ipx00235pl.webp",
    "IPX-264": "https://www.javdatabase.com/covers/full/ip/ipx00264pl.webp",
    "IPZZ-170": "https://www.javdatabase.com/covers/full/ip/ipzz00170pl.webp",
    "DV-1531": "https://www.javdatabase.com/covers/full/53/53dv01531pl.webp",
    "SSNI-940": "https://www.javdatabase.com/covers/full/ss/ssni00940pl.webp",
    "SSIS-271": "https://www.javdatabase.com/covers/full/ss/ssis00271pl.webp",
    "SNIS-190": "https://www.javdatabase.com/covers/full/sn/snis00190pl.webp",
    "SNIS-598": "https://www.javdatabase.com/covers/full/sn/snis00598pl.webp",
    "FNS-093": "https://www.javdatabase.com/covers/full/1f/1fns00093pl.webp",
    "MIDV-285": "https://www.javdatabase.com/covers/full/mi/midv00285pl.webp",
    "FWAY-008": "https://www.javdatabase.com/covers/full/fw/fway00008pl.webp",
    "MDVR-369": "https://www.javdatabase.com/covers/full/md/mdvr00369pl.webp",
    "SSIS-133": "https://www.javdatabase.com/covers/full/ss/ssis00133pl.webp",
    "SSIS-701": "https://www.javdatabase.com/covers/full/ss/ssis00701pl.webp",
    "SNOS-049": "https://www.javdatabase.com/covers/full/sn/snos00049pl.webp",
}

# =========================
# 문서 읽기 / 파싱
# =========================
def load_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def extract_items(doc_text):
    pattern = re.compile(
        r"\((?P<file_name>\d+_[^)]+?_[A-Z0-9\-]+\.png)\s+삽입\)\s*"
        r"추천작:\s*(?P<code>[A-Z0-9\-]+)\s*"
        r"\[한국어 가제\]\s*(?P<title>.*?)\s*"
        r"\[직역 제목\]\s*(?P<literal>.*?)\s*"
        r"\[영문 커버명\]\s*(?P<english>.*?)\s*"
        r"\[📝 시놉시스\]\s*(?P<synopsis>.*?)\s*"
        r"\[📊 지표\]\s*(?P<metrics>.*?)\s*"
        r"\[💡 감상 포인트\]\s*(?P<tip>.*?)\s*"
        r"\[✍️ 에디터 코멘트\]\s*(?P<comment>.*?)(?=\n---|\n\d{2}\.\s|$)",
        re.S
    )

    items = []
    for m in pattern.finditer(doc_text):
        item = {k: v.strip() for k, v in m.groupdict().items()}
        items.append(item)
    return items

def parse_metrics(metrics_text):
    result = []
    parts = [p.strip() for p in metrics_text.split("|")]
    for p in parts:
        m = re.match(r"(.+?)\s*(★[★☆]+)", p)
        if m:
            result.append((m.group(1).strip(), m.group(2).strip()))
        else:
            result.append((p, ""))
    return result

# =========================
# 배우명 / 얼굴 이미지
# =========================
def get_actress_name_from_filename(file_name):
    m = re.match(r"\d+_(.+?)_[A-Z0-9\-]+\.png", file_name)
    if not m:
        return None
    name = m.group(1).strip()
    return unicodedata.normalize("NFC", name)

def find_face_image(item):
    actress_name = get_actress_name_from_filename(item["file_name"])
    if not actress_name:
        return None

    # Normalization
    actress_name_nfc = unicodedata.normalize("NFC", actress_name)
    actress_name_nfd = unicodedata.normalize("NFD", actress_name)

    # Let's collect candidates for this actress name
    candidates = []
    
    # Try exact name (NFC/NFD) first (which matches the new png files!)
    for name in [actress_name_nfc, actress_name_nfd]:
        for ext in [".png", ".jpg", ".jpeg", ".webp"]:
            candidates.append(os.path.join(RES_DIR, f"{name}{ext}"))

    # Fallback to old name mappings if exact match not found
    name_map = {
        "츠카사아오이": "아오이 츠카사",
        "이시카와미오": "이키카와미오",
    }
    fallback_name = name_map.get(actress_name)
    if fallback_name:
        fallback_nfc = unicodedata.normalize("NFC", fallback_name)
        fallback_nfd = unicodedata.normalize("NFD", fallback_name)
        for name in [fallback_nfc, fallback_nfd]:
            for ext in [".png", ".jpg", ".jpeg", ".webp"]:
                candidates.append(os.path.join(RES_DIR, f"{name}{ext}"))

    for path in candidates:
        if os.path.exists(path):
            return path
    return None

# =========================
# 커버 다운로드
# =========================
def download_cover(code):
    url = COVER_URLS.get(code)
    if not url:
        return None

    ext = os.path.splitext(url)[1] or ".webp"
    save_path = os.path.join(COVERS_DIR, f"{code}{ext}")

    if os.path.exists(save_path):
        return save_path

    # 국내 망(SNI 차단 등) 환경에서도 커버 이미지를 원활하게 받도록 DuckDuckGo 이미지 프록시 우회 적용
    proxy_url = f"https://proxy.duckduckgo.com/iu/?u={url}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    r = requests.get(proxy_url, headers=headers, timeout=30)
    r.raise_for_status()

    with open(save_path, "wb") as f:
        f.write(r.content)

    return save_path

# =========================
# 이미지 유틸
# =========================
def cover_resize(img, size):
    tw, th = size
    w, h = img.size
    scale = max(tw / w, th / h)
    nw, nh = int(w * scale), int(h * scale)
    img = img.resize((nw, nh), Image.LANCZOS)
    left = (nw - tw) // 2
    top = (nh - th) // 2
    return img.crop((left, top, left + tw, top + th))

def circle_crop(img, size):
    img = cover_resize(img, (size, size))
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size, size), fill=255)

    result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    result.paste(img, (0, 0), mask)
    return result

def rounded_crop(img, size, radius):
    img = cover_resize(img, size)
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, size[0], size[1]), radius=radius, fill=255)

    result = Image.new("RGBA", size, (0, 0, 0, 0))
    result.paste(img, (0, 0), mask)
    return result

def rounded_rect(draw, box, radius, fill):
    draw.rounded_rectangle(box, radius=radius, fill=fill)

def draw_callout_box(draw, box, radius, fill_color, border_color, border_width=5):
    # Draw rounded background
    draw.rounded_rectangle(box, radius=radius, fill=fill_color)
    # Draw inset left vertical bar to prevent sticking out of rounded corners
    x0, y0, x1, y1 = box
    draw.rounded_rectangle((x0 + 4, y0 + 10, x0 + 4 + border_width, y1 - 10), radius=2, fill=border_color)

def wrap_text_by_pixels(draw, text, font, max_width):
    lines = []
    for paragraph in text.splitlines():
        if not paragraph:
            lines.append("")
            continue
        
        words = paragraph.split(" ")
        current_line = ""
        
        for word in words:
            test_line = (current_line + " " + word).strip()
            bbox = draw.textbbox((0, 0), test_line, font=font)
            w = bbox[2] - bbox[0]
            
            if w <= max_width:
                current_line = test_line
            else:
                bbox_word = draw.textbbox((0, 0), word, font=font)
                if bbox_word[2] - bbox_word[0] > max_width:
                    for char in word:
                        test_line_char = (current_line + (" " if not current_line.endswith(" ") and current_line else "") + char).strip()
                        bbox_char = draw.textbbox((0, 0), test_line_char, font=font)
                        if bbox_char[2] - bbox_char[0] <= max_width:
                            current_line = test_line_char
                        else:
                            if current_line:
                                lines.append(current_line)
                            current_line = char
                else:
                    if current_line:
                        lines.append(current_line)
                    current_line = word
                    
        if current_line:
            lines.append(current_line)
    return lines

def draw_text_block(draw, text, font, fill, x, y, max_width, line_spacing=8, stroke_width=0, stroke_fill=None):
    lines = wrap_text_by_pixels(draw, text, font, max_width)
    current_y = y
    for line in lines:
        if line:
            draw.text(
                (x, current_y),
                line,
                font=font,
                fill=fill,
                stroke_width=stroke_width,
                stroke_fill=stroke_fill
            )
            bbox = draw.textbbox((x, current_y), line, font=font, stroke_width=stroke_width)
            h = bbox[3] - bbox[1]
        else:
            bbox = draw.textbbox((x, current_y), "A", font=font, stroke_width=stroke_width)
            h = bbox[3] - bbox[1]
        current_y += h + line_spacing
    return current_y

# =========================
# 카드 생성
# =========================
def make_card(item):
    code = item["code"]
    cover_path = download_cover(code)
    if not cover_path:
        print(f"[SKIP] 커버 URL 없음: {code}")
        return

    # 1. 배경 생성 (Cover blur + Dark Overlay)
    bg = Image.open(cover_path).convert("RGBA")
    bg = cover_resize(bg, (CANVAS_W, CANVAS_H))
    bg = bg.filter(ImageFilter.GaussianBlur(radius=4))

    dark_overlay = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 90))
    canvas = Image.alpha_composite(bg, dark_overlay)

    panel = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(panel)

    # 2. 패널 그리기 (원래 지오메트리 복구)
    rounded_rect(pdraw, (40, 40, 984, 984), 36, (15, 15, 15, 175))
    rounded_rect(pdraw, (112, 280, 912, 570), 24, (0, 0, 0, 95))
    rounded_rect(pdraw, (112, 590, 912, 920), 24, (0, 0, 0, 95))

    # 3. 배우 얼굴 이미지 (중앙 배치)
    face_path = find_face_image(item)
    if face_path:
        face = Image.open(face_path).convert("RGBA")
        face = circle_crop(face, 170)

        border_size = 182
        border = Image.new("RGBA", (border_size, border_size), (0, 0, 0, 0))
        bd = ImageDraw.Draw(border)
        bd.ellipse((0, 0, border_size - 1, border_size - 1), fill=(255, 255, 255, 230))
        bd.ellipse((6, 6, border_size - 7, border_size - 7), fill=(30, 30, 30, 255))

        bx, by = 421, 80
        panel.paste(border, (bx, by), border)
        panel.paste(face, (bx + 6, by + 6), face)

    # 4. 텍스트 드로잉 정의
    font_title = ImageFont.truetype(FONT_BOLD, 42)
    font_code = ImageFont.truetype(FONT_BOLD, 28)
    font_sub = ImageFont.truetype(FONT_REGULAR, 22)
    font_metric = ImageFont.truetype(FONT_BOLD, 24)
    font_small = ImageFont.truetype(FONT_REGULAR, 18)

    # 5. 상단 섹션 (중앙 집중식 텍스트 배치 및 자동 줄바꿈)
    x = 152
    y = 310

    pdraw.text(
        (x, y),
        item["title"],
        font=font_title,
        fill="white",
        stroke_width=2,
        stroke_fill=(0, 0, 0, 180)
    )
    y += 58

    pdraw.text(
        (x, y),
        f"추천작 {code}",
        font=font_code,
        fill=(255, 220, 120),
        stroke_width=1,
        stroke_fill=(0, 0, 0, 180)
    )
    y += 42

    y = draw_text_block(pdraw, f"영문명: {item['english']}", font_sub, (230, 230, 230), x, y, 720, 6)
    y += 10
    y = draw_text_block(pdraw, f"가제: {item['literal']}", font_sub, (210, 210, 210), x, y, 720, 6)

    # 6. 하단 섹션 (시놉시스 + 지표)
    x2 = 152
    y2 = 615

    pdraw.text((x2, y2), "시놉시스", font=font_code, fill="white")
    y2 += 36
    y2 = draw_text_block(pdraw, item["synopsis"], font_small, (235, 235, 235), x2, y2, 720, 8)

    y2 += 16
    pdraw.text((x2, y2), "지표", font=font_code, fill="white")
    y2 += 36

    metrics = parse_metrics(item["metrics"])
    for name, stars in metrics:
        pdraw.text((x2, y2), name, font=font_metric, fill=(255, 255, 255))
        pdraw.text((x2 + 150, y2), stars, font=font_metric, fill=(255, 220, 120))
        y2 += 34

    # 7. 푸터 브랜딩
    actress_name = get_actress_name_from_filename(item["file_name"]) or ""
    footer = f"{actress_name} | {code}"
    pdraw.text((112, 940), footer, font=font_small, fill=(180, 180, 180))

    # 8. 병합 및 최종 저장
    canvas = Image.alpha_composite(canvas, panel)
    out_name = item["file_name"].replace(".png", "_final.jpg")
    out_path = os.path.join(OUTPUT_DIR, out_name)
    canvas.convert("RGB").save(out_path, quality=95)
    print(f"[OK] 생성 완료: {out_path}")

def download_fonts_if_missing():
    os.makedirs(FONTS_DIR, exist_ok=True)
    urls = {
        FONT_BOLD: "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/Korean/NotoSansCJKkr-Bold.otf",
        FONT_REGULAR: "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/Korean/NotoSansCJKkr-Regular.otf"
    }
    for path, url in urls.items():
        if not os.path.exists(path):
            print(f"[INFO] 폰트 파일이 없습니다. 다운로드 중: {os.path.basename(path)}...")
            try:
                r = requests.get(url, timeout=120)
                r.raise_for_status()
                with open(path, "wb") as f:
                    f.write(r.content)
                print(f"[OK] 다운로드 완료: {path}")
            except Exception as e:
                print(f"[ERROR] 폰트 다운로드 실패: {e}")

# =========================
# 실행
# =========================
def main():
    if not os.path.exists(DOC_PATH):
        print(f"[ERROR] 문서 없음: {DOC_PATH}")
        return

    download_fonts_if_missing()

    if not os.path.exists(FONT_BOLD) or not os.path.exists(FONT_REGULAR):
        print(f"[ERROR] fonts 폴더에 {os.path.basename(FONT_BOLD)} / {os.path.basename(FONT_REGULAR)} 넣어줘")
        return

    if not os.path.exists(RES_DIR):
        print(f"[ERROR] 얼굴 이미지 폴더 없음: {RES_DIR}")
        return

    doc_text = load_text(DOC_PATH)
    items = extract_items(doc_text)

    print(f"파싱된 항목 수: {len(items)}")

    if not items:
        print("[ERROR] 문서 파싱 결과가 0개야. guide.txt 형식 확인해줘.")
        return

    for item in items:
        try:
            make_card(item)
        except Exception as e:
            print(f"[ERROR] {item.get('code')} -> {e}")

if __name__ == "__main__":
    main()
