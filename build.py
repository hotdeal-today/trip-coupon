#!/usr/bin/env python3
"""
coupon.infotoday.kr 정적 사이트 생성기

- 데이터: coupons_data.json  (링크·쿠폰·배너·사이드바·페이지 문구 전부)
- 실행:   python3 build.py     → index.html + 5개 하위 페이지 + sitemap.xml 생성
- 매달 갱신 순서
  1) coupons_data.json 의 site.updated / site.pill / 페이지 title·desc 문구를 그 달로 수정
  2) links 의 제휴 링크, coupons 의 코드·혜택·유효기간을 파트너센터 최신 값으로 교체
  3) 배너 교체
     - 이미지형 배너: sidebar / body_banners 의 이미지 파일을 images/ 에 넣고 경로·링크 교체
     - 카드형 배너: type="agoda_card"(사이드바 배너 박스 2) · type="tour_card"(본문 하단)
       는 이미지 없이 문구·링크만 JSON 에서 바꾼다 (아고다·마이리얼트립은 정적 배너가 없어 직접 제작)
  4) python3 build.py → git commit & push
애드센스 등 외부 광고 스크립트는 넣지 않습니다. 배너는 전부 제휴 이미지입니다.
"""

import html
import json
import pathlib
import re
from datetime import date, datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent
DATA = json.loads((ROOT / "coupons_data.json").read_text(encoding="utf-8"))

SITE = DATA["site"]
LINKS = DATA["links"]
BRANDS = DATA["brands"]
GROUPS = DATA["groups"]
SIDEBAR = DATA["sidebar"]
BANNERS = DATA["body_banners"]
TABS = DATA["tabs"]
PAGES = DATA["pages"]
COUPONS = DATA["coupons"]

# 네이버 서치어드바이저 사이트 소유확인 메타태그
NAVER_VERIFICATION = "027f7126a3fb538b5a530f1f5b7587848a8ad4ea"
NAVER_VERIFICATION_TAG = f'<meta name="naver-site-verification" content="{NAVER_VERIFICATION}" />\n'

# Google Analytics 4 (gtag.js). 애드센스 코드는 이 사이트에 넣지 않습니다.
GA4_ID = "G-Q2N5Y42RRN"
GA4_SNIPPET = (
    "<!-- Google tag (gtag.js) -->\n"
    f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}"></script>\n'
    "<script>\n"
    "  window.dataLayer = window.dataLayer || [];\n"
    "  function gtag(){dataLayer.push(arguments);}\n"
    "  gtag('js', new Date());\n"
    f"  gtag('config', '{GA4_ID}');\n"
    "</script>\n"
)


def e(value):
    return html.escape(str(value), quote=True)


NUM_RE = re.compile(r"(\d+(?:\.\d+)?%)")


def num_em(value):
    """텍스트 안의 퍼센트 숫자만 굵게 강조한다."""
    return NUM_RE.sub(r"<b>\1</b>", e(value))


# ── 마감일·D-Day ────────────────────────────────────────────────
# 쿠폰 카드의 D-Day 배지는 고정 문자열이 아니라 방문 시점(KST)에 계산한다.
# build.py 는 렌더링 시점 값을 넣어 두고(자바스크립트가 없어도 정확), 열람 시 JS 가 다시 계산한다.
KST = timezone(timedelta(hours=9))
DATE_RE = re.compile(r"(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})")
DDAY_RE = re.compile(r"^D\s*-?\s*\d+$|^D\s*-?\s*DAY$", re.IGNORECASE)


def exp_to_iso(exp):
    """'~2026.12.07' → '2026-12-07'. 날짜가 없으면 None."""
    m = DATE_RE.search(str(exp or ""))
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    except ValueError:
        return None


def dday_label(iso):
    """빌드 시점(KST) 기준 배지 문구. '오늘 마감' / 'D-1' / 지난 날짜는 '기간 확인'."""
    days = (date.fromisoformat(iso) - datetime.now(KST).date()).days
    if days > 0:
        return f"D-{days}"
    if days == 0:
        return "오늘 마감"
    return "기간 확인"


def asset(url, prefix):
    """사이트 루트 기준 경로를 현재 페이지 기준으로 바꾼다."""
    if url.startswith("http"):
        return url
    return prefix + url


def page_url(page):
    return SITE["base_url"] + "/" + (page["path"] + "/" if page["path"] else "")


def brand_label(coupon):
    base = BRANDS[coupon["brand"]]["label"]
    cat = coupon["cat"]
    if coupon["brand"] == "yeogi":
        return base if cat == "숙소" else base + " · 해외투어"
    return base + " · " + cat


CSS = """
  :root {
    --bg: #faf8f5; --card: #ffffff; --text: #1c1917; --muted: #6b6661;
    --border: #e7e2da; --amber: #d97706; --amber-dark: #b45309;
    --amber-soft: #fef3c7; --orange: #ea580c; --orange-soft: #ffedd5;
    --teal: #0f766e; --teal-soft: #ccfbf1;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 12px 14px 40px;
    font-family: -apple-system, BlinkMacSystemFont, "Pretendard", "Apple SD Gothic Neo", sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.55;
  }
  a { color: inherit; }
  .wrap { max-width: 1180px; margin: 0 auto; }
  .ftc-notice {
    background: var(--card); border: 1px solid var(--border); border-left: 4px solid var(--amber);
    border-radius: 10px; padding: 8px 12px; font-size: 12.5px; color: var(--muted); margin-bottom: 12px;
  }
  .hero { position: relative; overflow: hidden; border-radius: 20px; padding: 26px 22px; margin-bottom: 16px; color: #fff; background: #1c1917; }
  .hero-bg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0.42; }
  .hero-grad { position: absolute; inset: 0; background: linear-gradient(125deg, rgba(28,25,23,0.9) 0%, rgba(120,53,15,0.74) 55%, rgba(15,118,110,0.68) 100%); }
  .hero-in { position: relative; z-index: 2; text-align: center; }
  .urgency-pill { display: inline-flex; align-items: center; gap: 6px; background: linear-gradient(90deg, #f59e0b, #ea580c); color: #fff; padding: 4px 12px; border-radius: 999px; font-size: 12px; font-weight: 800; margin-bottom: 10px; }
  .hero h1 { margin: 0 0 8px; font-size: clamp(24px, 3.6vw, 34px); line-height: 1.25; letter-spacing: -0.4px; }
  .hero p { margin: 0 auto; font-size: 13.5px; color: rgba(255,255,255,0.92); max-width: 740px; }

  .main-layout { display: grid; grid-template-columns: 1fr; gap: 18px; align-items: start; }
  @media (min-width: 960px) { .main-layout { grid-template-columns: 1fr 288px; } }

  .tabs-wrap { background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 12px 14px; display: flex; flex-direction: column; gap: 10px; margin-bottom: 14px; }
  .tab-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .tab-row + .tab-row { padding-top: 10px; border-top: 1px solid var(--border); }
  .row-label { font-size: 11.5px; font-weight: 800; color: var(--muted); min-width: 52px; }
  .tabs { display: flex; gap: 6px; flex-wrap: wrap; }
  .tab { text-decoration: none; border: 1px solid var(--border); background: var(--bg); color: var(--text); padding: 7px 14px; border-radius: 999px; font-size: 13px; font-weight: 700; cursor: pointer; }
  .tab.active { background: var(--amber); color: #fff; border-color: var(--amber); }
  .tab.c-tab.active { background: var(--teal); border-color: var(--teal); }

  .group-head { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; margin: 18px 2px 10px; }
  .group-head:first-of-type { margin-top: 0; }
  .group-head h2 { margin: 0; font-size: 16.5px; font-weight: 800; letter-spacing: -0.2px; }
  .group-head span { font-size: 12px; color: var(--muted); }
  .group-head.ha h2 { color: var(--teal); }

  .grid { display: grid; grid-template-columns: 1fr; gap: 12px; }
  @media (min-width: 680px) { .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .group-grid[hidden] { display: none; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 15px; display: flex; flex-direction: column; gap: 9px; }
  .card.ha { border-color: #99f6e4; background: linear-gradient(180deg, #f7fffd 0%, #ffffff 60%); }
  .card-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .brand { font-size: 11.5px; font-weight: 700; color: var(--teal); background: var(--teal-soft); padding: 3px 9px; border-radius: 6px; }
  .card.ha .brand { color: #fff; background: var(--teal); }
  .badge-urg { font-size: 11px; font-weight: 800; color: var(--orange); background: var(--orange-soft); padding: 3px 8px; border-radius: 6px; }
  .card.ha .badge-urg { color: #0f766e; background: #ccfbf1; }
  .title { font-size: 15.5px; font-weight: 800; word-break: keep-all; }
  .desc { font-size: 12.5px; color: var(--muted); }
  .code-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; border: 1.5px dashed var(--amber); border-radius: 12px; padding: 8px 11px; background: var(--amber-soft); }
  .card.ha .code-row { border-color: var(--teal); background: #ecfdf5; }
  .code-val { font-family: ui-monospace, monospace; font-size: 13.5px; font-weight: 800; word-break: break-all; }
  .btn-copy { border: none; background: linear-gradient(90deg, #f59e0b, #ea580c); color: #fff; font-weight: 800; font-size: 12px; padding: 7px 11px; border-radius: 9px; cursor: pointer; white-space: nowrap; }
  .card.ha .btn-copy { background: linear-gradient(90deg, #0d9488, #0f766e); }
  .offer-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; border: 1.5px dashed var(--amber); border-radius: 12px; padding: 9px 12px; background: var(--amber-soft); }
  .card.ha .offer-row { border-color: var(--teal); background: #ecfdf5; }
  .offer-val { font-size: 14.5px; font-weight: 800; color: #b45309; }
  .card.ha .offer-val { color: var(--teal); }
  .offer-note { font-size: 11.5px; color: var(--muted); font-weight: 700; }
  .offer-val.exp-passed, .card.ha .offer-val.exp-passed { color: #78716c; }
  .note { font-size: 11.5px; color: #0f766e; background: #f0fdfa; border-radius: 8px; padding: 6px 9px; }
  .meta-foot { display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: var(--muted); }
  .btn-go { text-decoration: none; color: var(--amber-dark); font-weight: 800; font-size: 12.5px; }
  .card.ha .btn-go { color: var(--teal); }

  .seo-section { margin-top: 18px; background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 16px; }
  .seo-section h2 { margin: 0 0 10px; font-size: 16.5px; font-weight: 800; }
  .step-list { display: grid; grid-template-columns: 1fr; gap: 8px; }
  @media (min-width: 680px) { .step-list { grid-template-columns: repeat(2, 1fr); } }
  .step-item { border: 1px solid var(--border); border-radius: 12px; padding: 11px 12px; background: var(--bg); }
  .step-item b { display: block; font-size: 13.5px; margin-bottom: 4px; color: var(--amber-dark); }
  .step-item span { font-size: 12.5px; color: var(--muted); }
  .card-pay-list { margin: 0; padding-left: 18px; font-size: 13px; }
  .card-pay-list li { margin-bottom: 5px; }
  .faq-item { border-top: 1px solid var(--border); padding: 10px 0; }
  .faq-item:first-of-type { border-top: none; padding-top: 0; }
  .faq-q { font-size: 13.5px; font-weight: 800; margin-bottom: 4px; }
  .faq-a { font-size: 12.5px; color: var(--muted); }

  /* ── 본문 제휴 배너 (공식 배너 이미지) ── */
  .aff-banner { position: relative; display: block; margin-top: 16px; border-radius: 16px; overflow: hidden; border: 1px solid var(--border); background: #fff; transition: box-shadow .15s ease; }
  .aff-banner:hover { box-shadow: 0 8px 22px -14px rgba(28,25,23,.45); }
  .aff-banner img { display: block; width: 100%; height: auto; }
  .aff-banner.narrow { max-width: 728px; margin-left: auto; margin-right: auto; }
  .aff-tag { position: absolute; top: 8px; right: 8px; background: rgba(28,25,23,.66); color: #fff; font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 5px; }

  /* ── 사이드바 (3개 독립 박스) ── */
  .side-col { display: grid; gap: 14px; }
  .side-box { background: var(--card); border: 1px solid var(--border); border-radius: 18px; padding: 16px; }
  @media (min-width: 960px) { .side-box { padding: 13px; } }
  .side-head { display: flex; align-items: center; justify-content: space-between; gap: 6px 8px; flex-wrap: wrap; margin-bottom: 12px; }
  .side-head h2 { margin: 0; min-width: 0; font-size: 16px; font-weight: 800; letter-spacing: -0.2px; }
  @media (min-width: 960px) { .side-head { margin-bottom: 10px; } .side-head h2 { font-size: 14.5px; } .side-sub { display: none; } }
  .side-sub { font-size: 12px; color: var(--orange); font-weight: 700; white-space: nowrap; }
  .dest-list { display: grid; grid-template-columns: 1fr; gap: 10px; }
  @media (min-width: 960px) { .dest-list { gap: 8px; } }
  .dest-card { border: 1px solid var(--border); border-radius: 14px; overflow: hidden; background: var(--bg); display: flex; flex-direction: column; }
  .dest-img-wrap { position: relative; width: 100%; aspect-ratio: 16 / 9; overflow: hidden; }
  @media (min-width: 960px) { .dest-img-wrap { aspect-ratio: auto; height: 105px; } }
  .dest-img-wrap img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .dest-tag { position: absolute; top: 8px; left: 8px; background: rgba(28,25,23,0.82); color: #fde68a; font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 6px; }
  .dest-body { padding: 11px 12px; display: flex; flex-direction: column; gap: 6px; }
  @media (min-width: 960px) { .dest-body { padding: 9px 10px; gap: 4px; } }
  .dest-title { font-size: 14.5px; font-weight: 800; }
  @media (min-width: 960px) { .dest-title { font-size: 13.5px; } }
  .dest-why { font-size: 12px; color: var(--muted); }
  @media (min-width: 960px) { .dest-why { font-size: 11.5px; } }
  .dest-btn { display: inline-flex; align-items: center; justify-content: center; text-decoration: none; background: var(--card); border: 1px solid var(--amber); color: var(--amber-dark); font-weight: 800; font-size: 12.5px; padding: 7px 10px; border-radius: 9px; margin-top: 2px; }
  @media (min-width: 960px) { .dest-btn { padding: 6px 8px; font-size: 12px; } }

  /* 배너 박스: 눈에 띄는 컬러 강조 */
  .promo-box { color: #fff; border: 1px solid rgba(255,255,255,.22); padding: 14px; display: flex; flex-direction: column; gap: 4px; }
  .promo-box.rose { background: linear-gradient(155deg, #fb2c6a 0%, #d6116a 46%, #7a1663 100%); box-shadow: 0 14px 26px -18px rgba(214,17,106,.85); }
  .mobile-promo { display: none; margin-bottom: 14px; }
  @media (max-width: 959px) {
    .mobile-promo { display: flex; }
    .side-col .promo-top { display: none; }
  }
  .promo-box.indigo { background: linear-gradient(155deg, #6d28d9 0%, #4338ca 48%, #0e7490 100%); box-shadow: 0 14px 26px -18px rgba(67,56,202,.85); }
  .promo-kicker { align-self: flex-start; font-size: 10.5px; font-weight: 800; letter-spacing: .2px; background: rgba(255,255,255,.24); padding: 3px 9px; border-radius: 999px; }
  .promo-title { font-size: 16px; font-weight: 900; letter-spacing: -0.3px; line-height: 1.3; margin-top: 2px; word-break: keep-all; }
  @media (min-width: 960px) { .promo-title { font-size: 14.5px; } }
  .promo-sub { font-size: 12px; color: rgba(255,255,255,.9); font-weight: 700; word-break: keep-all; }
  .promo-img-link { display: block; margin-top: 8px; border-radius: 12px; overflow: hidden; background: #fff; }
  .promo-img-link img { display: block; width: 100%; height: auto; }
  .promo-cta { margin-top: 8px; display: block; text-align: center; text-decoration: none; background: #fff; color: #be123c; font-weight: 800; font-size: 12.5px; padding: 9px 10px; border-radius: 10px; }
  .promo-box.indigo .promo-cta { color: #4338ca; }

  /* ── 아고다 숙소 특가 카드 (사이드바 배너 박스 2) ── */
  .promo-box.agoda {
    background:
      radial-gradient(130% 100% at 100% 0%, rgba(253,224,71,.26) 0%, rgba(253,224,71,0) 58%),
      linear-gradient(158deg, #3b0764 0%, #6d28d9 46%, #a21caf 100%);
    box-shadow: 0 16px 30px -20px rgba(109,40,217,.92);
  }
  .promo-box.agoda .promo-kicker { background: rgba(255,255,255,.26); letter-spacing: .3px; }
  .promo-box.agoda .promo-title { margin-top: 5px; font-size: 17px; font-weight: 900; line-height: 1.42; }
  @media (min-width: 960px) { .promo-box.agoda .promo-title { font-size: 15.5px; } }
  .promo-box.agoda .promo-title b { color: #fde047; font-size: 1.32em; font-weight: 900; letter-spacing: -0.4px; }
  .promo-box.agoda .promo-highlight { margin-top: 9px; background: linear-gradient(90deg, #fde047, #fbbf24); color: #3b0764; font-weight: 900; font-size: 13px; padding: 8px 10px; border-radius: 10px; text-align: center; }
  @media (min-width: 960px) { .promo-box.agoda .promo-highlight { font-size: 12px; padding: 7px 9px; } }
  .promo-box.agoda .promo-cta { margin-top: 9px; color: #6d28d9; }
  .promo-box.agoda .promo-fine { margin-top: 6px; text-align: center; font-size: 10px; font-weight: 600; color: rgba(255,255,255,.7); }

  /* ── 본문 하단 마이리얼트립 투어 배너 ── */
  .tour-banner {
    position: relative; overflow: hidden; display: flex; align-items: center; justify-content: space-between;
    gap: 16px; margin-top: 16px; padding: 22px 26px; border-radius: 18px; text-decoration: none; color: #fff;
    background: linear-gradient(112deg, #ff6a3d 0%, #f43f5e 52%, #be123c 100%);
    box-shadow: 0 18px 34px -24px rgba(190,18,60,.9);
    transition: transform .15s ease, box-shadow .15s ease;
  }
  .tour-banner:hover { transform: translateY(-1px); box-shadow: 0 20px 38px -22px rgba(190,18,60,.95); }
  .tour-banner::after { content: ""; position: absolute; right: -50px; top: -70px; width: 240px; height: 240px; border-radius: 50%; background: rgba(255,255,255,.13); pointer-events: none; }
  .tb-body { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .tb-kicker { align-self: flex-start; margin-bottom: 3px; font-size: 11px; font-weight: 800; letter-spacing: .2px; background: rgba(255,255,255,.22); padding: 3px 9px; border-radius: 999px; }
  .tb-title { font-size: clamp(20px, 2.4vw, 26px); font-weight: 900; letter-spacing: -0.4px; line-height: 1.25; }
  .tb-sub { font-size: 14px; font-weight: 800; color: rgba(255,255,255,.96); word-break: keep-all; }
  .tb-sub b { color: #ffe066; font-size: 1.15em; }
  .tb-desc { font-size: 12px; font-weight: 600; color: rgba(255,255,255,.82); word-break: keep-all; }
  .tb-action { position: relative; z-index: 1; flex: 0 0 auto; }
  .tb-cta { display: inline-block; background: #fff; color: #be123c; font-weight: 900; font-size: 14px; padding: 12px 20px; border-radius: 12px; white-space: nowrap; }
  @media (max-width: 640px) {
    .tour-banner { flex-direction: column; align-items: stretch; gap: 12px; padding: 18px; }
    .tb-cta { display: block; text-align: center; }
  }

  .toast { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%); background: #1c1917; color: #fde68a; padding: 10px 16px; border-radius: 999px; font-size: 13px; font-weight: 700; display: none; z-index: 99; }

  .site-foot { max-width: 1180px; margin: 26px auto 0; padding: 20px 20px 44px; border-top: 1px solid var(--border); color: var(--muted); font-size: 12.5px; line-height: 1.8; }
  .site-foot .ft-links { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-bottom: 8px; font-weight: 800; }
  .site-foot a { color: var(--muted); text-decoration: underline; text-underline-offset: 2px; }
  .site-foot .ft-note { word-break: keep-all; }

  .doc { max-width: 780px; margin: 0 auto; padding: 26px 20px 70px; }
  .doc-top { max-width: 780px; margin: 0 auto; padding: 18px 20px 0; font-size: 13px; font-weight: 800; }
  .doc-top a { color: var(--amber-dark); text-decoration: none; }
  .doc h1 { font-size: 26px; font-weight: 900; letter-spacing: -0.5px; margin: 0 0 10px; }
  .doc .lead { color: var(--muted); font-size: 14px; line-height: 1.8; margin: 0 0 8px; word-break: keep-all; }
  .doc .date { color: var(--muted); font-size: 12.5px; font-weight: 700; margin: 0 0 22px; }
  .doc h2 { font-size: 17px; font-weight: 900; margin: 28px 0 8px; padding-left: 10px; border-left: 4px solid var(--amber); }
  .doc p, .doc li { font-size: 14px; line-height: 1.85; word-break: keep-all; }
  .doc p { margin: 0 0 10px; }
  .doc ul { margin: 0 0 12px; padding-left: 20px; }
  .doc a { color: var(--teal); }
"""

JS = """
function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.style.display = "block";
  clearTimeout(window.__tt); window.__tt = setTimeout(() => t.style.display = "none", 2200);
}
document.getElementById("catTabs").addEventListener("click", e => {
  const b = e.target.closest(".tab"); if (!b) return;
  document.querySelectorAll("#catTabs .tab").forEach(x => x.classList.remove("active"));
  b.classList.add("active");
  const cat = b.dataset.cat;
  document.querySelectorAll(".group-grid").forEach(grid => {
    let shown = 0;
    grid.querySelectorAll(".card").forEach(el => {
      const on = (cat === "all" || el.dataset.cat === cat);
      el.style.display = on ? "flex" : "none";
      if (on) shown++;
    });
    grid.hidden = (shown === 0);
    const head = grid.previousElementSibling;
    if (head && head.classList.contains("group-head")) head.hidden = (shown === 0);
  });
});
document.querySelectorAll(".btn-copy").forEach(btn => {
  btn.addEventListener("click", () => {
    const code = btn.dataset.code, url = btn.dataset.url, brand = btn.dataset.brand;
    if (navigator.clipboard) navigator.clipboard.writeText(code).catch(() => {});
    showToast(`${brand} [${code}] 복사 완료! 이동합니다`);
    window.open(url, "_blank", "noopener");
  });
});

// 마감 D-Day 배지를 접속 시점(한국 시간) 기준으로 다시 계산한다.
// 브라우저 시간대와 무관하게 UTC+9 기준 날짜를 구한다(로컬 오프셋을 더하지 않는다).
function kstTodayMs() {
  const kst = new Date(Date.now() + 9 * 3600000);
  return Date.UTC(kst.getUTCFullYear(), kst.getUTCMonth(), kst.getUTCDate());
}
function ddayLabel(iso) {
  const m = /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/.exec(iso || "");
  if (!m) return null;
  const expMs = Date.UTC(+m[1], +m[2] - 1, +m[3]);
  const days = Math.round((expMs - kstTodayMs()) / 86400000);
  if (days > 0) return `D-${days}`;
  if (days === 0) return "오늘 마감";
  return "기간 확인";
}
document.querySelectorAll("[data-exp]").forEach(el => {
  const label = ddayLabel(el.dataset.exp);
  if (!label) return;
  el.textContent = label;
  el.classList.toggle("exp-passed", label === "기간 확인");
});
"""


def footer_html(prefix):
    """모든 페이지 하단 공통 푸터 — 정책 페이지 링크와 운영 고지."""
    return (
        '<footer class="site-foot">\n'
        '  <div class="ft-links">\n'
        f'    <a href="{prefix}privacy.html">개인정보처리방침</a>\n'
        f'    <a href="{prefix}terms.html">이용약관</a>\n'
        '    <a href="https://news.infotoday.kr/">인포투데이 뉴스</a>\n'
        '    <a href="https://benefit.infotoday.kr/">5060 지원금</a>\n'
        '  </div>\n'
        f'  <div class="ft-note">© 2026 인포투데이 여행 할인쿠폰. 쿠폰·할인 조건은 각 제휴사 사정에 따라 예고 없이 바뀔 수 있으며, 예약 전 제휴사 공식 페이지에서 다시 확인하셔야 합니다.</div>\n'
        '</footer>\n'
    )


# ── 정책 페이지(개인정보처리방침·이용약관) ────────────────────────────
CONTACT_LINE = (
    '이 방침이나 사이트 내용(쿠폰 정보 정정·삭제 요청)에 대해 물으실 것이 있으면 '
    '<a href="https://blog.naver.com/rkwhr83" target="_blank" rel="noopener">운영 블로그</a>의 글에 댓글로 남겨 주십시오. '
    '확인한 뒤 처리하겠습니다.'
)

POLICY = {
    "privacy": {
        "title": "개인정보처리방침 | 인포투데이 여행 할인쿠폰",
        "h1": "개인정보처리방침",
        "desc": "인포투데이 여행 할인쿠폰(coupon.infotoday.kr)의 개인정보처리방침입니다. 수집 항목, 쿠키와 접속 통계, 제휴 링크 성과 측정, 문의처를 안내합니다.",
        "lead": "인포투데이 여행 할인쿠폰(coupon.infotoday.kr, 이하 “사이트”)은 여행 할인코드와 쿠폰 정보를 모아 보여 주는 사이트입니다. 이 방침은 사이트가 어떤 정보를 다루고 어떤 쿠키가 쓰이는지 알려 드립니다.",
        "body": """<h2>1. 수집하는 개인정보</h2>
<p>사이트는 회원가입이나 로그인 절차가 없고, 이름·전화번호·주소·카드번호 같은 정보를 입력받지 않습니다. 쿠폰 코드 복사 기능도 이용자 브라우저 안에서만 처리되며 서버로 보내지 않습니다.</p>
<p>예약과 결제는 각 제휴사(여기어때·아고다·트립닷컴·클룩·마이리얼트립 등) 사이트에서 이루어집니다. 그때 입력한 정보는 해당 제휴사가 받아 처리하고, 사이트는 그 내용을 받지 않습니다.</p>

<h2>2. 자동으로 모아지는 정보</h2>
<ul>
<li>접속 기록: IP 주소, 브라우저·기기 종류, 접속 시각</li>
<li>이용 기록: 방문한 페이지, 머문 시간, 유입 경로</li>
<li>쿠키와 비슷한 기술로 저장되는 값</li>
</ul>
<p>위 정보는 방문 통계와 링크 성과 확인 목적으로만 쓰이며, 특정 개인을 알아보는 데 쓰지 않습니다.</p>

<h2>3. 쿠키와 접속 통계</h2>
<p>사이트는 방문 통계를 보기 위해 Google Analytics를 사용하며, 이 도구가 쿠키를 저장합니다. 사이트에는 구글 애드센스 같은 제3자 광고를 넣지 않습니다.</p>
<ul>
<li>Google의 정보 처리 방식: <a href="https://policies.google.com/privacy" target="_blank" rel="noopener">Google 개인정보처리방침</a></li>
</ul>

<h2>4. 제휴 링크와 성과 측정</h2>
<p>사이트의 “예약하기”·“쿠폰 받기” 같은 버튼은 제휴 프로그램을 거친 링크입니다. 이 링크를 눌러 제휴사 사이트로 이동하면, 제휴사가 쿠키를 사용해 방문과 예약 성과를 확인합니다. 사이트는 그 대가로 제휴사에서 일정액의 수수료를 받을 수 있으며, 이용자가 내는 금액은 달라지지 않습니다.</p>

<h2>5. 보유 및 파기</h2>
<p>사이트가 직접 모아 보관하는 개인정보가 없으므로 따로 파기할 대상도 없습니다. Google Analytics가 처리하는 정보의 보관 기간과 방식은 Google 정책을 따릅니다.</p>

<h2>6. 이용자의 권리</h2>
<p>브라우저 설정에서 쿠키 저장을 막거나 이미 저장된 쿠키를 지울 수 있습니다. 쿠키를 막아도 쿠폰 목록과 링크는 그대로 쓸 수 있습니다.</p>

<h2>7. 문의처</h2>
<p>""" + CONTACT_LINE + """</p>

<h2>8. 방침 변경</h2>
<p>내용이 바뀌면 이 페이지에 바뀐 내용과 시행일을 적어 알립니다.</p>""",
    },
    "terms": {
        "title": "이용약관 | 인포투데이 여행 할인쿠폰",
        "h1": "이용약관",
        "desc": "인포투데이 여행 할인쿠폰(coupon.infotoday.kr) 이용약관입니다. 쿠폰 정보의 성격과 유효기간, 제휴 링크, 책임의 한계를 안내합니다.",
        "lead": "이 약관은 인포투데이 여행 할인쿠폰(coupon.infotoday.kr, 이하 “사이트”)의 쿠폰·할인 정보를 이용할 때 적용됩니다.",
        "body": """<h2>1. 목적</h2>
<p>이 약관은 사이트가 제공하는 여행 할인코드·쿠폰 정보의 이용 조건과, 사이트와 이용자의 권리·의무를 정하는 것을 목적으로 합니다.</p>

<h2>2. 정보의 성격</h2>
<p>사이트는 각 제휴사가 공개한 공식 쿠폰과 할인 정보를 정리해 보여 주는 정보 안내 사이트입니다. 제휴사나 여행사의 공식 사이트가 아닙니다.</p>
<p>쿠폰은 제휴사 사정에 따라 예고 없이 조기 종료되거나 조건이 바뀔 수 있습니다. 사이트는 카드마다 유효기간을 함께 적고 주기적으로 점검하지만, 예약 전 제휴사 공식 페이지에서 적용 여부와 최종 금액을 다시 확인하셔야 합니다.</p>

<h2>3. 제휴 링크 고지</h2>
<p>사이트의 링크 상당수는 제휴 프로그램을 통해 제공되며, 그 링크를 통한 예약에 대해 사이트가 수수료를 받을 수 있습니다. 이 수수료는 이용자가 내는 금액에 영향을 주지 않습니다.</p>

<h2>4. 저작권</h2>
<p>쿠폰 정보와 배너 이미지의 권리는 각 제휴사와 원저작자에게 있습니다. 사이트의 편집과 구성에 대한 권리는 운영자에게 있습니다. 출처를 밝히지 않은 전재·복제, 자동 수집과 재배포는 허락하지 않습니다.</p>

<h2>5. 외부 링크</h2>
<p>사이트에서 이동한 제휴사·여행사 사이트의 내용, 예약과 취소, 결제, 개인정보 처리에 대해서는 해당 사업자가 책임집니다.</p>

<h2>6. 책임의 한계</h2>
<p>사이트는 정확한 정보를 적으려 노력하지만 쿠폰의 적용 여부와 할인 금액을 보장하지 않습니다. 사이트의 정보를 믿고 한 예약으로 생긴 손해에 대해 사이트는 책임지지 않습니다. 다만 운영자의 고의나 중대한 과실이 있는 경우에는 관련 법령에 따릅니다.</p>

<h2>7. 문의</h2>
<p>""" + CONTACT_LINE + """</p>

<h2>8. 약관 변경·준거법</h2>
<p>약관이 바뀌면 이 페이지에 바뀐 내용과 시행일을 적어 알립니다. 이 약관은 대한민국 법률에 따라 해석됩니다.</p>""",
    },
}


def policy_page(kind):
    """privacy.html · terms.html 을 만든다(루트 기준, prefix 없음)."""
    doc = POLICY[kind]
    url = SITE["base_url"] + "/" + kind + ".html"
    today = datetime.now(KST)
    date_txt = "%d년 %d월 %d일" % (today.year, today.month, today.day)
    parts = [
        "<!DOCTYPE html>\n<html lang=\"ko\">\n<head>\n",
        '<meta charset="utf-8">\n',
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n',
        NAVER_VERIFICATION_TAG,
        GA4_SNIPPET,
        f'<title>{e(doc["title"])}</title>\n',
        f'<meta name="description" content="{e(doc["desc"])}">\n',
        '<meta name="robots" content="index,follow">\n',
        f'<link rel="canonical" href="{e(url)}">\n',
        f'<link rel="alternate" type="application/rss+xml" title="인포투데이 여행 할인쿠폰" href="{e(SITE["base_url"])}/rss.xml">\n',
        '<meta property="og:type" content="website">\n',
        f'<meta property="og:title" content="{e(doc["title"])}">\n',
        f'<meta property="og:description" content="{e(doc["desc"])}">\n',
        f'<meta property="og:url" content="{e(url)}">\n',
        f"<style>{CSS}</style>\n",
        "</head>\n<body>\n",
        '<div class="doc-top"><a href="./">← 여행 할인쿠폰 홈</a></div>\n',
        '<main class="doc">\n',
        f'  <h1>{e(doc["h1"])}</h1>\n',
        f'  <p class="lead">{e(doc["lead"])}</p>\n',
        f'  <p class="date">시행일 {date_txt} · 인포투데이 여행 할인쿠폰</p>\n',
        f'  {doc["body"]}\n',
        "</main>\n",
        footer_html(""),
        "</body>\n</html>\n",
    ]
    return "".join(parts)


def card_html(c, prefix):
    brand = BRANDS[c["brand"]]["label"]
    url = e(asset(LINKS[c["url_key"]], ""))
    classes = "card ha" if c["group"] == "ha" else "card"
    if c.get("code"):
        code = e(c["code"])
        body = (
            '          <div class="code-row">\n'
            f'            <span class="code-val">{code}</span>\n'
            f'            <button class="btn-copy" type="button" data-code="{code}" data-url="{url}" data-brand="{e(brand)}">복사하고 이동</button>\n'
            "          </div>\n"
        )
        link_label = "할인 받기"
    else:
        end_iso = exp_to_iso(c.get("end_date")) or (
            exp_to_iso(c.get("exp")) if DDAY_RE.match(str(c.get("offer", "")).strip()) else None
        )
        if end_iso:
            badge = (
                f'            <span class="offer-val dday" data-exp="{end_iso}">'
                f'{e(dday_label(end_iso))}</span>\n'
            )
        else:
            badge = f'            <span class="offer-val">{e(c.get("offer", ""))}</span>\n'
        body = (
            '          <div class="offer-row">\n'
            + badge
            + f'            <span class="offer-note">{e(c.get("offer_note", ""))}</span>\n'
            "          </div>\n"
        )
        link_label = c["cta"]
    note = f'          <div class="note">{e(c["note"])}</div>\n' if c.get("note") else ""
    return (
        f'        <article class="{classes}" data-cat="{e(c["cat"])}">\n'
        '          <div class="card-top">\n'
        f'            <span class="brand">{e(brand_label(c))}</span>\n'
        f'            <span class="badge-urg">{e(c["badge"])}</span>\n'
        "          </div>\n"
        f'          <div class="title">{e(c["title"])}</div>\n'
        f'          <div class="desc">{e(c["desc"])}</div>\n'
        + body
        + note
        + '          <div class="meta-foot">\n'
        f'            <span>유효기간 {e(c["exp"])}</span>\n'
        f'            <a class="btn-go" href="{url}" target="_blank" rel="sponsored nofollow noopener">{e(link_label)} →</a>\n'
        "          </div>\n"
        "        </article>\n"
    )


def group_block(key, cards, prefix, heading=True):
    if not cards:
        return ""
    head = ""
    if heading:
        info = GROUPS[key]
        head = (
            f'      <div class="group-head{" ha" if key == "ha" else ""}">\n'
            f'        <h2>{e(info["title"])}</h2>\n'
            f'        <span>{e(info["sub"])}</span>\n'
            "      </div>\n"
        )
    cards_html = "".join(card_html(c, prefix) for c in cards)
    return head + f'      <div class="group-grid grid">\n{cards_html}      </div>\n'


def agoda_card(box):
    """사이드바 배너 박스 2 — 아고다 숙소 특가 카드 (파트너센터 정적 배너가 없어 직접 제작)."""
    title = "<br>".join(num_em(t) for t in box["title_lines"])
    fine = f'        <div class="promo-fine">{e(box["fine"])}</div>\n' if box.get("fine") else ""
    return (
        '      <div class="side-box promo-box agoda">\n'
        f'        <span class="promo-kicker">{e(box["kicker"])}</span>\n'
        f'        <div class="promo-title">{title}</div>\n'
        f'        <div class="promo-highlight">{e(box["highlight"])}</div>\n'
        f'        <a class="promo-cta" href="{e(box["href"])}" target="_blank" rel="sponsored nofollow noopener">{e(box["cta"])} →</a>\n'
        + fine
        + "      </div>\n"
    )


def tour_card(b):
    """본문 하단 — 마이리얼트립 투어·액티비티 특가 카드."""
    return (
        f'      <a class="tour-banner" href="{e(b["href"])}" target="_blank" rel="sponsored nofollow noopener">\n'
        '        <div class="tb-body">\n'
        f'          <span class="tb-kicker">{e(b["kicker"])}</span>\n'
        f'          <div class="tb-title">{e(b["title"])}</div>\n'
        f'          <div class="tb-sub">{num_em(b["sub"])}</div>\n'
        f'          <div class="tb-desc">{e(b["desc"])}</div>\n'
        "        </div>\n"
        '        <div class="tb-action">\n'
        f'          <span class="tb-cta">{e(b["cta"])} →</span>\n'
        "        </div>\n"
        "      </a>\n"
    )


def body_banner_html(banner, prefix, narrow=False):
    if banner.get("type") == "tour_card":
        return tour_card(banner)
    return banner_html(banner, prefix, narrow)


def sidebar_bottom_html(box, prefix):
    if box.get("type") == "agoda_card":
        return agoda_card(box)
    return promo_box(box, prefix)


def banner_html(banner, prefix, narrow=False):
    cls = "aff-banner narrow" if narrow else "aff-banner"
    return (
        f'      <a class="{cls}" href="{e(banner["href"])}" target="_blank" rel="sponsored nofollow noopener">\n'
        f'        <img src="{e(asset(banner["img"], prefix))}" alt="{e(banner["alt"])}" loading="lazy">\n'
        f'        <span class="aff-tag">{e(banner["tag"])}</span>\n'
        "      </a>\n"
    )


def promo_box(box, prefix, extra_class=""):
    theme = box["theme"]
    classes = "side-box promo-box " + theme + (" " + extra_class if extra_class else "")
    return (
        f'      <div class="{classes}">\n'
        f'        <span class="promo-kicker">{e(box["kicker"])}</span>\n'
        f'        <div class="promo-title">{e(box["title"])}</div>\n'
        f'        <div class="promo-sub">{e(box["sub"])}</div>\n'
        f'        <a class="promo-img-link" href="{e(box["href"])}" target="_blank" rel="sponsored nofollow noopener">\n'
        f'          <img src="{e(asset(box["img"], prefix))}" alt="{e(box["alt"])}">\n'
        "        </a>\n"
        f'        <a class="promo-cta" href="{e(box["href"])}" target="_blank" rel="sponsored nofollow noopener">{e(box["cta"])} →</a>\n'
        "      </div>\n"
    )


def sidebar_html(prefix):
    dests = "".join(
        '        <div class="dest-card">\n'
        '          <div class="dest-img-wrap">\n'
        f'            <img src="{e(asset(d["img"], prefix))}" alt="{e(d["alt"])}" loading="lazy">\n'
        f'            <span class="dest-tag">{e(d["tag"])}</span>\n'
        "          </div>\n"
        '          <div class="dest-body">\n'
        f'            <div class="dest-title">{e(d["title"])}</div>\n'
        f'            <div class="dest-why">{e(d["why"])}</div>\n'
        f'            <a class="dest-btn" href="{e(d["href"])}" target="_blank" rel="sponsored nofollow noopener">{e(d["btn"])} →</a>\n'
        "          </div>\n"
        "        </div>\n"
        for d in SIDEBAR["destinations"]
    )
    return (
        '    <aside class="side-col">\n'
        + promo_box(SIDEBAR["banner_top"], prefix, "promo-top")
        + '      <div class="side-box">\n'
        '        <div class="side-head">\n'
        f'          <h2>{e(SIDEBAR["dest_head"])}</h2>\n'
        f'          <span class="side-sub">{e(SIDEBAR["dest_sub"])}</span>\n'
        "        </div>\n"
        '        <div class="dest-list">\n'
        + dests
        + "        </div>\n"
        "      </div>\n"
        + sidebar_bottom_html(SIDEBAR["banner_bottom"], prefix)
        + "    </aside>\n"
    )


def tabs_html(page, prefix):
    sites = []
    for tab in TABS["sites"]:
        if tab["key"] == "main":
            href = prefix or "./"   # 현재 탭이라도 빈 href를 두지 않는다(클릭 시 홈으로)
        else:
            href = prefix + tab["key"] + "/"
        active = " active" if tab["key"] == page["key"] else ""
        sites.append(f'<a class="tab{active}" href="{href}">{e(tab["label"])}</a>')
    cats = ['<button class="tab c-tab active" data-cat="all">모두 보기</button>']
    for cat in TABS["cats"]:
        cats.append(f'<button class="tab c-tab" data-cat="{e(cat)}">{e(cat)}</button>')
    return (
        '      <div class="tabs-wrap">\n'
        '        <div class="tab-row">\n'
        '          <span class="row-label">사이트</span>\n'
        '          <div class="tabs">' + "\n".join(sites) + "</div>\n"
        "        </div>\n"
        '        <div class="tab-row">\n'
        '          <span class="row-label">혜택 분류</span>\n'
        '          <div class="tabs" id="catTabs">\n            ' + "\n            ".join(cats) + "\n          </div>\n"
        "        </div>\n"
        "      </div>\n"
    )


def section_html(section):
    h2 = f'        <h2>{e(section["h2"])}</h2>\n'
    if section["type"] == "list":
        items = "".join(f"<li>{e(i)}</li>\n" for i in section["items"])
        body = f'        <ul class="card-pay-list">{items}</ul>\n'
    elif section["type"] == "steps":
        items = "".join(f'<div class="step-item"><b>{e(i["b"])}</b><span>{e(i["s"])}</span></div>\n' for i in section["items"])
        body = f'        <div class="step-list">{items}</div>\n'
    elif section["type"] == "faq":
        items = "".join(f'<div class="faq-item"><div class="faq-q">{e(i["q"])}</div><div class="faq-a">{e(i["a"])}</div></div>\n' for i in section["items"])
        body = items
    else:
        raise ValueError(section["type"])
    return '      <section class="seo-section">\n' + h2 + body + "      </section>\n"


def faq_jsonld(page):
    faq = next((s for s in page["sections"] if s["type"] == "faq"), None)
    if not faq:
        return ""
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": i["q"], "acceptedAnswer": {"@type": "Answer", "text": i["a"]}}
            for i in faq["items"]
        ],
    }
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>\n"


def render(page):
    prefix = "" if page["key"] == "main" else "../"
    page_coupons = [c for c in COUPONS if c["brand"] in page["brands"] and (page["key"] != "main" or c.get("on_main"))]
    official = [c for c in page_coupons if c["group"] == "official"]
    ha = [c for c in page_coupons if c["group"] == "ha"]
    url = page_url(page)
    og_img = SITE["base_url"] + "/" + page["og_img"]
    sections = page["sections"]
    title = page["title"]
    desc = page["desc"]

    html_parts = [
        "<!DOCTYPE html>\n<html lang=\"ko\">\n<head>\n",
        '<meta charset="utf-8">\n',
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n',
        NAVER_VERIFICATION_TAG,
        GA4_SNIPPET,
        f"<title>{e(title)}</title>\n",
        f'<meta name="description" content="{e(desc)}">\n',
        f'<link rel="canonical" href="{e(url)}">\n',
        f'<link rel="alternate" type="application/rss+xml" title="인포투데이 여행 할인쿠폰" href="{e(SITE["base_url"])}/rss.xml">\n',
        '<meta property="og:type" content="website">\n',
        f'<meta property="og:title" content="{e(title)}">\n',
        f'<meta property="og:description" content="{e(desc)}">\n',
        f'<meta property="og:url" content="{e(url)}">\n',
        f'<meta property="og:image" content="{e(og_img)}">\n',
        faq_jsonld(page),
        f"<style>{CSS}</style>\n",
        "</head>\n<body>\n<div class=\"wrap\">\n",
        f'  <div class="ftc-notice">{e(SITE["notice"])}</div>\n',
        '  <div class="hero">\n',
        f'    <img class="hero-bg" src="{e(asset(SITE["hero_img"], prefix))}" alt="{e(SITE["hero_alt"])}">\n',
        '    <div class="hero-grad"></div>\n',
        '    <div class="hero-in">\n',
        f'      <div class="urgency-pill">{e(SITE["pill"])}</div>\n',
        f'      <h1>{e(page["h1"])}</h1>\n',
        f'      <p>{e(page["sub"])}</p>\n',
        "    </div>\n  </div>\n",
        '  <div class="main-layout">\n    <main>\n',
        tabs_html(page, prefix),
        promo_box(SIDEBAR["banner_top"], prefix, "mobile-promo"),
        group_block("official", official, prefix),
        group_block("ha", ha, prefix),
        section_html(sections[0]),
        banner_html(BANNERS["mid"], prefix),
        "".join(section_html(s) for s in sections[1:]),
        body_banner_html(BANNERS["bottom"], prefix, narrow=True),
        "    </main>\n",
        sidebar_html(prefix),
        "  </div>\n</div>\n",
        footer_html(prefix),
        '<div class="toast" id="toast"></div>\n',
        f"<script>{JS}</script>\n",
        "</body>\n</html>\n",
    ]
    return "".join(html_parts)


def rss_date(offset=0):
    """site.updated 를 RFC822 로. 항목 순서대로 1분씩 벌려 최신순을 유지한다."""
    try:
        day = datetime.strptime(SITE["updated"], "%Y-%m-%d")
    except (KeyError, ValueError):
        day = datetime.now(timezone(timedelta(hours=9))).replace(tzinfo=None)
    dt = day.replace(hour=8, minute=0, tzinfo=timezone(timedelta(hours=9))) - timedelta(minutes=offset)
    return dt.strftime("%a, %d %b %Y %H:%M:%S +0900")


def build_rss(limit=50):
    """네이버 서치어드바이저·RSS 리더용 RSS 2.0 (여행 할인쿠폰 최신 50건)."""
    items = []
    for idx, c in enumerate(COUPONS[:limit]):
        brand = BRANDS.get(c.get("brand"), {"label": c.get("brand", "")})
        page = next((pg for pg in PAGES if pg["key"] == c.get("brand")), PAGES[0])
        url = page_url(page)
        title = f"{brand['label']} {c.get('title', '')}".strip()
        bits = [c.get("desc", "")]
        if c.get("offer"):
            bits.append(f"혜택 {c['offer']}" + (f" ({c['offer_note']})" if c.get("offer_note") else ""))
        if c.get("exp"):
            bits.append(f"기간 {c['exp']}")
        desc = " · ".join(b for b in bits if b)
        items.append(
            "<item>"
            f"<title>{e(title)}</title>"
            f"<link>{e(url)}</link>"
            f'<guid isPermaLink="false">{e(url)}#{e(str(idx + 1))}</guid>'
            f"<pubDate>{rss_date(idx)}</pubDate>"
            f"<category>{e(c.get('cat') or brand['label'])}</category>"
            f"<description>{e(desc)}</description>"
            "</item>"
        )
    base = SITE["base_url"]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "<channel>"
        "<title>인포투데이 여행 할인쿠폰</title>"
        f"<link>{e(base)}/</link>"
        f'<atom:link href="{e(base)}/rss.xml" rel="self" type="application/rss+xml"/>'
        "<description>아고다·트립닷컴·클룩·마이리얼트립·여기어때까지, 지금 실제로 적용되는 여행 할인코드와 쿠폰을 "
        "모아 정리한 인포투데이 여행 할인쿠폰의 최신 혜택입니다.</description>"
        "<language>ko-KR</language>"
        f"<lastBuildDate>{rss_date(0)}</lastBuildDate>"
        "<copyright>인포투데이 여행 할인쿠폰</copyright>"
        + "".join(items)
        + "</channel></rss>\n"
    )


def build_sitemap():
    rows = []
    for page in PAGES:
        rows.append(f'  <url><loc>{e(page_url(page))}</loc><lastmod>{SITE["updated"]}</lastmod></url>')
    for kind in ("privacy", "terms"):
        rows.append(
            f'  <url><loc>{e(SITE["base_url"])}/{kind}.html</loc><lastmod>{SITE["updated"]}</lastmod></url>'
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )


def main():
    for page in PAGES:
        target = ROOT / page["path"] / "index.html" if page["path"] else ROOT / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(page), encoding="utf-8")
        print("wrote", target.relative_to(ROOT))
    (ROOT / "sitemap.xml").write_text(build_sitemap(), encoding="utf-8")
    print("wrote sitemap.xml")
    (ROOT / "rss.xml").write_text(build_rss(), encoding="utf-8")
    print("wrote rss.xml")
    for kind in ("privacy", "terms"):
        (ROOT / (kind + ".html")).write_text(policy_page(kind), encoding="utf-8")
        print("wrote", kind + ".html")


if __name__ == "__main__":
    main()
