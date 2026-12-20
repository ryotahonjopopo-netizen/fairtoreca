# タップ数を数える中継ページ（2026-12-20 導入）
#
# 外部リンク（抽選の応募先・楽天/A8・BASE・eBay・SNS など）を
# https://fairtoreca.com/go/<名前>.html 経由にする。中継ページにも
# Cloudflare Web Analytics が入るので、/go/<名前>.html のページビュー
# ＝そのリンクが押された回数として Cloudflare に出る。
# 名前と行き先の一覧は docs/go/list.html（検索よけ）に出す。
import hashlib, html, os, re
from urllib.parse import urlparse

SITE = "https://fairtoreca.com"
OWN_HOSTS = {"fairtoreca.com", "www.fairtoreca.com"}

# よく使う行き先は読みやすい名前にする（ホスト名・パスの先頭で判定）
KNOWN = [
    ("nakamacard.base.shop", "base"),
    ("www.ebay.com/str/otakustocktokyo", "ebay"),
    ("www.instagram.com/honjoryota", "instagram"),
    ("x.com/popoTCG", "x"),
    ("www.threads.net/@popo.hreads", "threads"),
    ("www.youtube.com/channel/UCZ6QVxF1ysUGEIqAiHdgNPg", "youtube"),
    ("www.youtube.com/@popo_tcg", "youtube"),
    ("www.tiktok.com/@popo_tcg", "tiktok"),
    ("note.com/clear_toucan6080", "note"),
    ("calendar.google.com", "calendar-google"),
]

_map = {}    # slug -> (dest, label)
_by_dest = {}


def _clean(s):
    s = re.sub(r"[^a-z0-9-]+", "-", s.lower()).strip("-")
    return s[:60] or "link"


def _auto_slug(dest):
    u = urlparse(dest)
    key = (u.netloc + u.path).rstrip("/")
    for prefix, name in KNOWN:
        if key == prefix or key.startswith(prefix + "/") or (prefix == u.netloc):
            return name
    host = u.netloc.replace("www.", "").split(".")[0]
    return f"{_clean(host)}-{hashlib.sha1(dest.encode()).hexdigest()[:6]}"


def go(dest, slug=None, label=""):
    """dest を中継ページ経由の URL にして返す。http(s) 以外・自サイトはそのまま。"""
    if not dest or not isinstance(dest, str):
        return dest
    u = urlparse(dest)
    if u.scheme not in ("http", "https") or u.netloc in OWN_HOSTS:
        return dest
    if dest in _by_dest and slug is None:
        return f"{SITE}/go/{_by_dest[dest]}.html"
    slug = _clean(slug) if slug else _auto_slug(dest)
    base, n = slug, 2
    while slug in _map and _map[slug][0] != dest:
        slug, n = f"{base}-{n}", n + 1
    _map.setdefault(slug, (dest, label))
    _by_dest.setdefault(dest, slug)
    return f"{SITE}/go/{slug}.html"


# 静的HTMLの <a href="https://外部"> を書き換える
_A_HREF = re.compile(r'(<a\b[^>]*?\shref=")(https?://[^"]+)(")', re.I)


def rewrite_html(h):
    return _A_HREF.sub(lambda m: m.group(1) + html.escape(go(html.unescape(m.group(2))), quote=True) + m.group(3), h)


PAGE = """<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><meta name="referrer" content="origin">
<title>移動中… | フェアトレカ</title>
<noscript><meta http-equiv="refresh" content="1;url={dest}"></noscript>
<style>body{{margin:0;font:15px/1.6 system-ui,sans-serif;background:#10131c;color:#e8ecf4;display:grid;place-items:center;min-height:100vh;text-align:center}}a{{color:#f5c518}}</style>
</head><body>
<p>リンク先へ移動しています…<br><a href="{dest}" rel="nofollow noopener">すぐに開く</a></p>
<script>(function(){{var d={dest_js};var go=function(){{location.replace(d)}};if(document.readyState==="complete")setTimeout(go,300);else addEventListener("load",function(){{setTimeout(go,300)}});setTimeout(go,2500)}})();</script>
</body></html>
"""


def write_pages(docs_dir):
    import json
    out = os.path.join(docs_dir, "go")
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.endswith(".html"):
            os.remove(os.path.join(out, f))
    for slug, (dest, _) in _map.items():
        with open(os.path.join(out, slug + ".html"), "w", encoding="utf-8") as fp:
            fp.write(PAGE.format(dest=html.escape(dest, quote=True), dest_js=json.dumps(dest).replace("</", "<\\/")))
    rows = "".join(
        f"<tr><td>/go/{html.escape(s)}.html</td><td>{html.escape(l)}</td><td><a href=\"{html.escape(d, quote=True)}\" rel=\"nofollow noopener\">{html.escape(d[:90])}</a></td></tr>"
        for s, (d, l) in sorted(_map.items()))
    with open(os.path.join(out, "list.html"), "w", encoding="utf-8") as fp:
        fp.write('<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
                 '<title>中継ページ一覧 | フェアトレカ</title><style>body{font:13px/1.5 system-ui,sans-serif;margin:16px}td{border-bottom:1px solid #ddd;padding:4px 8px;vertical-align:top;word-break:break-all}</style></head><body>'
                 f'<h1>中継ページ一覧（{len(_map)}件）</h1><p>Cloudflare Web Analytics で /go/◯◯.html のページビュー＝そのリンクが押された回数。</p>'
                 f'<table><tr><th>パス</th><th>何のリンクか</th><th>行き先</th></tr>{rows}</table></body></html>\n')
    return len(_map)
