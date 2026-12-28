# -*- coding: utf-8 -*-
"""ค้นหาโค้ดเกม Roblox จากเน็ต (ไฟล์ใหม่ ไม่แตะระบบเดิม)
- ค้นผ่าน DuckDuckGo (POST) -> ได้ลิงก์เว็บรวมโค้ด
- ดึงทีละเว็บแล้วแกะรายชื่อโค้ด (WordPress pattern + generic fallback)
- เว็บที่บล็อกบอท (Fandom ฯลฯ) คืนลิงก์อย่างเดียวให้เปิดเบราว์เซอร์เอง
- จำผล 24 ชม. (codes_cache.json) — ไม่ต้องเรียลไทม์, ไม่การันตีหมดอายุ
- stdlib ล้วน (urllib + re + html)
"""
import html as htmlmod
import json
import os
import re
import time
import urllib.parse
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE = os.path.join(BASE_DIR, "codes_cache.json")
CACHE_HOURS = 24
CACHE_V = 3  # เปลี่ยนโครงข้อมูลเมื่อไหร่ bump เลขนี้ (ของเก่าใช้เทียบประวัติได้อย่างเดียว)

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/126.0 Safari/537.36",
      "Accept": "text/html",
      "Accept-Language": "en-US,en;q=0.9"}

CODE_RE = re.compile(r"^[A-Za-z0-9_!+\-]{3,32}$")
MAX_RESULTS = 6


def _get(url: str, timeout: int = 12, max_bytes: int = 1500000,
         post_data: bytes | None = None) -> str | None:
    try:
        req = urllib.request.Request(url, data=post_data, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raw = raw[:max_bytes]
        return raw.decode("utf-8", errors="replace")
    except Exception:
        return None


def _unwrap_ddg(href: str) -> str:
    """ลิงก์ DDG มักห่อไว้ใน /l/?uddg=<urlจริง> — แกะออก"""
    try:
        if "uddg=" in href:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
            if q.get("uddg"):
                return urllib.parse.unquote(q["uddg"][0])
        if href.startswith("//"):
            return "https:" + href
        return htmlmod.unescape(href)
    except Exception:
        return href


def ddg_search(game: str, n: int = MAX_RESULTS) -> list:
    """คืน [(title, url)] จาก DuckDuckGo"""
    data = urllib.parse.urlencode({"q": f"{game} codes roblox"}).encode()
    html = _get("https://html.duckduckgo.com/html/", post_data=data)
    if not html:
        return []
    out, seen = [], set()
    for m in re.finditer(
            r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
        url = _unwrap_ddg(m.group(1).strip())
        title = htmlmod.unescape(re.sub(r"<.*?>", "", m.group(2))).strip()
        if not url.startswith("http") or url in seen:
            continue
        if any(bad in url for bad in ("duckduckgo.com", "youtube.com/watch")):
            continue
        seen.add(url)
        out.append((title or url, url))
        if len(out) >= n:
            break
    return out


def _strip_noise(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|nav|footer|header|form)[^>]*>.*?</\1>", " ", html)
    return html


# คำที่หน้าตาเหมือนโค้ดแต่เป็น UI/เมนู/วิธีใช้ของเว็บ — เจอให้ทิ้ง
JUNK_CODES = {"all", "how", "why", "what", "when", "where", "home", "menu",
              "join", "joins", "bookmark", "bookmarks", "code", "codes",
              "expired", "active", "login", "search", "share", "shares",
              "click", "clicks", "faq", "help", "more", "here", "page",
              "shop", "wiki", "list", "lists", "gems", "tickets", "coins",
              "redeem", "copy", "submit", "claim", "enter", "code"}

# โค้ดจริงต้องมี "ของรางวัล" กำกับ — ข้อความข้างๆ ต้องเข้าข่ายรางวัล
REWARD_WORDS = {"free", "x2", "2x", "x3", "3x", "boost", "spin", "gem",
                "coin", "xp", "exp", "redeem", "reroll", "re-roll", "reset",
                "bonus", "chest", "pet", "beli", "cash", "robux", "reward",
                "gift", "skin", "title", "emote", "trait", "luck", "ticket",
                "double", "triple", "diamond", "gold", "potion", "roll"}


def _has_reward(text: str) -> bool:
    t = (text or "").lower()
    return bool(t) and any(w in t for w in REWARD_WORDS)


def _ok_code(tok: str) -> bool:
    t = (tok or "").strip().strip("\"'“”‘’")
    return (bool(CODE_RE.match(t)) and 4 <= len(t) <= 32
            and " " not in t and not t.isdigit()
            and t.lower() not in JUNK_CODES)


def _parse_jsonld(html: str) -> list:
    """บางเว็บฝังโค้ดใน JSON-LD ListItem: name=code, description=reward
    (คืนเป็น block เดียว; breadcrumb เมนูก็มาด้วยแต่โดน JUNK กรองออก)"""
    out, seen = [], set()
    for m in re.finditer(
            r'"@type"\s*:\s*"ListItem"[^{]*?"name"\s*:\s*"([^"]+)"[^{]*?"description"\s*:\s*"([^"]*)"',
            html):
        code = m.group(1).strip()
        reward = m.group(2).strip()[:120]
        if _ok_code(code) and code not in seen and _has_reward(reward):
            seen.add(code)
            out.append({"code": code, "reward": reward})
    return [out] if out else []


def _li_to_code(li_html: str):
    text = htmlmod.unescape(re.sub(r"<.*?>", " ", li_html)).strip()
    text = re.sub(r"\s+", " ", text)
    if not text:
        return None
    strong = re.search(r"<(?:strong|b)[^>]*>(.*?)</(?:strong|b)>", li_html, re.S)
    if strong:
        code = htmlmod.unescape(re.sub(r"<.*?>", "", strong.group(1))).strip()
        reward = text
        if code:
            reward = reward.replace(code, "", 1).strip(" -–—:：\u2013")
    else:
        parts = text.split(" ", 1)
        code, reward = parts[0], (parts[1] if len(parts) > 1 else "")
    if _ok_code(code) and _has_reward(reward):
        # ต้องมีของรางวัลกำกับ ไม่งั้นคือเมนู/วิธีใช้/FAQ
        return {"code": code.strip().strip("\"'“”‘’"), "reward": reward[:120]}
    return None


def _parse_wp_list(html: str) -> list:
    """WordPress: หัวข้อ Active/Working/All ... Codes + <ul> ถัดไป (คืนเป็น blocks)
    ข้ามหัวข้อ Expired ชัดๆ"""
    blocks = []
    for m in re.finditer(
            r"<h2[^>]*>([^<]*Codes[^<]*)</h2>\s*(?:<(?!ul)[^>]*>\s*)*(?:<ul[^>]*>(.*?)</ul>)?",
            html, re.S | re.I):
        heading = m.group(1)
        if re.search(r"expir", heading, re.I):
            continue
        if not re.search(r"Active|Working|All", heading):
            continue
        ul = m.group(2) or ""
        items = []
        for li in re.findall(r"<li[^>]*>(.*?)</li>", ul, re.S):
            c = _li_to_code(li)
            if c:
                items.append(c)
        if items:
            blocks.append(items)
    return blocks


def _parse_list_blocks(html: str) -> list:
    """<ul> ไหนก็ตาม (คืนเป็น blocks ให้ scorer เลือก block ดีสุด)"""
    blocks = []
    for m in re.finditer(r"<ul[^>]*>(.*?)</ul>", html, re.S):
        items = []
        for li in re.findall(r"<li[^>]*>(.*?)</li>", m.group(1), re.S):
            c = _li_to_code(li)
            if c:
                items.append(c)
        if items:
            blocks.append(items)
    return blocks


def _parse_generic(html: str) -> list:
    """fallback: เก็บ token หน้าตาเหมือนโค้ดจาก <strong>/<code>/<li> (block เดียว)"""
    out, seen = [], set()
    for m in re.finditer(r"<(?:strong|code|b)[^>]*>(.*?)</(?:strong|code|b)>", html, re.S):
        token = htmlmod.unescape(re.sub(r"<.*?>", "", m.group(1))).strip()
        token = token.strip("\"'“”‘’ \u00a0")
        if _ok_code(token) and token not in seen:
            seen.add(token)
            out.append({"code": token, "reward": ""})
        if len(out) >= 30:
            break
    return [out] if out else []


def extract_codes(html: str) -> tuple:
    """คืน (codes, method) — เลือก block ที่ยาวสุด (≥3 ข้อ) จากทุกวิธี
    เมนูเว็บ/วิธีใช้/FAQ จะเหลือไม่กี่ข้อหลังกรอง JUNK เลยแพ้ block โค้ดจริง"""
    cands = []  # (method, block)
    for b in _parse_jsonld(html):  # ต้องแกะก่อน strip (อยู่ใน <script>)
        cands.append(("jsonld", b))
    clean = _strip_noise(html)
    for b in _parse_wp_list(clean):
        cands.append(("wp", b))
    for b in _parse_list_blocks(clean):
        cands.append(("list", b))
    for b in _parse_generic(clean):
        cands.append(("generic", b))
    best, best_method, best_score = [], "none", 0
    for method, block in cands:
        seen, uniq = set(), []
        for c in block:
            k = c["code"].lower()
            if k not in seen:
                seen.add(k)
                uniq.append(c)
        if len(uniq) < 3:
            continue
        score = len(uniq) + (10 if any(c.get("reward") for c in uniq) else 0)
        if score > best_score:
            best, best_method, best_score = uniq, method, score
    return best[:40], best_method


def _load_cache() -> dict:
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_cache(data: dict):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


def _flag_new(reward: str) -> bool:
    return bool(re.search(r"\bnew\b|\(new\)|\[new\]|new!|limited", reward or "", re.I))


def _apply_order(results: list):
    """เรียงในแต่ละเว็บ: โผล่ใหม่ → ป้าย NEW → เจอหลายเว็บ → เดิม"""
    for site in results:
        for i, c in enumerate(site.get("codes", [])):
            c["_i"] = i
        site["codes"].sort(key=lambda c: (not c.get("fresh"), not c.get("flag_new"),
                                          -c.get("sites", 1), c["_i"]))
        for c in site["codes"]:
            c.pop("_i", None)


def clear_game(game: str) -> bool:
    """ล้างที่จำของเกมนี้ (ค้นใหม่สดๆ รอบหน้า)"""
    try:
        cache = _load_cache()
        if (game or "").lower() in cache:
            del cache[(game or "").lower()]
            _save_cache(cache)
            return True
    except Exception:
        pass
    return False


def search_codes(game: str) -> dict:
    """API หลัก: คืน {game, cached, at, results:[{title,url,codes,method,error}]}"""
    game = (game or "").strip()
    if not game:
        return {"game": "", "cached": False, "at": "", "results": [],
                "error": "พิมพ์ชื่อเกมก่อน"}
    key = game.lower()
    cache = _load_cache()
    hit = cache.get(key)
    known = set()
    if hit:
        try:
            for site in hit.get("results", []):
                for c in site.get("codes", []):
                    known.add(str(c.get("code", "")).lower())
        except Exception:
            pass
    links = ddg_search(game)
    if not links:
        # เน็ตล่ม/ค้นไม่ได้: เอาของที่จำไว้มาโชว์แทน (ดีกว่าได้หน้าว่าง)
        if hit and hit.get("results"):
            for site in hit["results"]:
                for c in site.get("codes", []):
                    c["fresh"] = False
                    c["flag_new"] = _flag_new(c.get("reward", ""))
            _apply_order(hit["results"])
            hit["cached"] = True
            return hit
        return {"game": game, "cached": False, "at": "", "results": [],
                "error": "ค้นหาไม่เจอ / เน็ตมีปัญหา ลองใหม่"}
    results = []
    for title, url in links:
        html = _get(url)
        if not html:
            results.append({"title": title, "url": url, "codes": [],
                            "method": "none",
                            "error": "เปิดเว็บไม่ได้ (โดนบล็อกบอท?) — กดเปิดเบราว์เซอร์แทน"})
            continue
        codes, method = extract_codes(html)
        results.append({"title": title, "url": url, "codes": codes[:40],
                        "method": method,
                        "error": "" if codes else "แกะโค้ดจากเว็บนี้ไม่ได้ — กดเปิดเบราว์เซอร์แทน"})
    # นับคะแนนข้ามเว็บ: โค้ดที่ซ้ำกันหลายเว็บ = โค้ดจริงชัวร์กว่า → ขึ้นก่อน
    votes: dict = {}
    for site in results:
        for c in site["codes"]:
            votes[c["code"].lower()] = votes.get(c["code"].lower(), 0) + 1
    for site in results:
        for c in site["codes"]:
            c["sites"] = votes.get(c["code"].lower(), 1)
            c["fresh"] = bool(known) and c["code"].lower() not in known
            c["flag_new"] = _flag_new(c.get("reward", ""))
    _apply_order(results)
    data = {"game": game, "cached": False, "v": CACHE_V,
            "at": time.strftime("%Y-%m-%d %H:%M"),
            "results": results, "error": ""}
    cache[key] = dict(data, t=time.time())
    _save_cache(cache)
    return data


def suggest_games(query: str, limit: int = 6) -> list:
    """suggest ชื่อเกมสำหรับ autocomplete (BloxScout: ออกแบบมาให้ยิงตรงๆ ได้)
    คืน [(ชื่อเกม, คนเล่นอยู่)] — ว่าง = พิมพ์ต่อ/เน็ตมีปัญหา"""
    query = (query or "").strip()
    if len(query) < 2:
        return []
    try:
        url = ("https://bloxscout.net/api/v1/search?q="
               + urllib.parse.quote(query) + f"&limit={limit}")
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.load(r)
        out = []
        for it in (data.get("data", {}).get("items", []) or [])[:limit]:
            name = str(it.get("name", "")).strip()
            if name:
                out.append((name, int(it.get("playing") or 0)))
        return out
    except Exception:
        return []
