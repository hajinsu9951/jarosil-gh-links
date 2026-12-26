# -*- coding: utf-8 -*-
"""하진수 자료실 — 깃허브 페이지 링크 모음(const GH) 만들기

깃허브 계정 hajinsu9951의 공개 저장소 가운데 GitHub Pages가 켜진 것을 모두 훑어,
저장소마다 첫 화면 주소와 주요 하위 페이지(하위 폴더의 index.html, 맨 위에 놓인 낱장 html)를
제목과 함께 뽑아 자료실 페이지에 넣을 `const GH = [...]` 자바스크립트로 씁니다.

쓰는 법:  python 깃허브링크_수집.py  > GH.js
토큰 없이 공개 API만 씁니다(시간당 60회). GH_TOKEN 환경변수가 있으면 그것을 씁니다.
"""
import json, os, re, sys, urllib.request, urllib.parse, html

USER = "hajinsu9951"
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
MAX_SUB = 8          # 저장소마다 하위 페이지는 이만큼까지
SKIP = re.compile(r"(^|/)(_|node_modules|dist/|build/)|_build|_제출용|part\d")

# 사용자가 직접 붙인 이름. 페이지 제목 대신 이 이름을 씁니다(주소: 이름).
LABEL = {
    "https://hajinsu9951.github.io/gbl-table-2026/": "체험 테이블 (메인, QR)",
    "https://hajinsu9951.github.io/gbl-table-2026/booths.html": "학생 부스 자료",
    "https://hajinsu9951.github.io/gbl-table-2026/program.html": "우수 프로그램 발표",
}
# 저장소마다 꼭 보여 줄 하위 페이지(자동으로 안 잡히는 것)
EXTRA = {}


def api(path):
    req = urllib.request.Request("https://api.github.com/" + path,
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "jarosil-gh-links"})
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def title_of(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "jarosil-gh-links"})
        with urllib.request.urlopen(req, timeout=20) as r:
            text = r.read(200_000).decode("utf-8", "replace")
        m = re.search(r"<title[^>]*>(.*?)</title>", text, re.S | re.I)
        return html.unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else ""
    except Exception:
        return ""


def page_url(base, rel):
    rel = urllib.parse.quote(rel)
    if rel.endswith("index.html"):
        rel = rel[: -len("index.html")]
    return base + rel


def tree_of(name, branch):
    return api(f"repos/{USER}/{name}/git/trees/{branch}?recursive=1").get("tree", [])


def pages_of(r):
    """(브랜치, 원본 폴더, 첫 화면 주소, 파일 목록).
    pages API는 저장소 권한이 있는 토큰에만 열립니다(GitHub Actions 토큰은 404).
    그때는 파일 배치를 보고 원본 위치를 정합니다."""
    name = r["name"]
    default = r.get("default_branch", "main")
    try:
        pg = api(f"repos/{USER}/{name}/pages")
    except Exception:
        pg = None
    if pg:
        s = pg.get("source") or {}
        br = s.get("branch", default)
        return br, s.get("path", "/").strip("/"), pg["html_url"].rstrip("/") + "/", tree_of(name, br)

    site = f"https://{USER}.github.io/"
    base = site if name.lower() == f"{USER}.github.io".lower() else f"{site}{name}/"
    try:                      # gh-pages 브랜치가 있으면 그것이 게시 원본
        return "gh-pages", "", base, tree_of(name, "gh-pages")
    except Exception:
        pass
    tree = tree_of(name, default)
    paths = {t["path"] for t in tree}
    src = "docs" if "index.html" not in paths and "docs/index.html" in paths else ""
    return default, src, base, tree


def main():
    repos = api(f"users/{USER}/repos?per_page=100&sort=pushed")
    out = []
    for r in repos:
        if not r.get("has_pages"):
            continue
        name = r["name"]
        try:
            br, src, base, tree = pages_of(r)
        except Exception as e:
            print(f"건너뜀 {name}: {e}", file=sys.stderr)
            continue
        files = []
        for t in tree:
            p = t["path"]
            if t["type"] != "blob" or not p.endswith(".html"):
                continue
            if src:
                if not p.startswith(src + "/"):
                    continue
                p = p[len(src) + 1:]
            if SKIP.search(p):
                continue
            files.append(p)
        top = [p for p in files if "/" not in p and p != "index.html"]
        subidx = [p for p in files if p.count("/") == 1 and p.endswith("/index.html")]
        picks = (top if len(top) <= MAX_SUB else []) + subidx
        picks = picks[:MAX_SUB]
        picks = picks + [p for p in EXTRA.get(name, []) if p not in picks]
        main_title = title_of(base)
        subs = []
        for p in picks:
            u = page_url(base, p)
            l = LABEL.get(u) or title_of(u) or p
            if l == main_title:          # 첫 화면과 제목이 같으면 파일 이름으로 가른다
                l = urllib.parse.unquote(p)
            subs.append({"l": l, "u": u})
        out.append({
            "r": name,
            "t": main_title or name,
            "m": LABEL.get(base, ""),
            "d": r.get("description") or "",
            "u": base,
            "dt": (r.get("pushed_at") or "")[:10],
            "c0": (r.get("created_at") or "")[:10],
            "n": len(files),
            "lk": subs,
        })
    if not out:
        sys.exit("저장소를 하나도 모으지 못했습니다.")
    out.sort(key=lambda x: x["dt"], reverse=True)
    sys.stdout.reconfigure(encoding="utf-8")
    print("const GH = [")
    for o in out:
        print(json.dumps(o, ensure_ascii=False) + ",")
    print("];")


if __name__ == "__main__":
    main()
