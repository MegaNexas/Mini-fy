"""Finding lyrics and romanizing them. No Qt in here, so it can be tested on its own.

A "version" is one set of lyrics: {"id", "source", "script", "label", "synced", "times", "texts"}. Unsynced versions have
no times, the panel spreads their lines over the song instead."""
import html
import re
import unicodedata

import requests

from .config import VERSION

# Where the words come from, how long we wait for them, and how many uploads make the list. Eight is plenty, nobody
# scrolls through forty copies of one chorus.
LRCLIB = "https://lrclib.net/api/"
TIMEOUT = 8
MAX_VERSIONS = 8
SCRIPT_NAMES = {"ja": "Japanese", "ko": "Korean", "zh": "Chinese", "cyr": "Cyrillic", "latin": "Latin",
                "roman": "Romanized"}
ROMAN_NAMES = {"ja": "Romaji", "ko": "Romanized Korean", "zh": "Pinyin", "cyr": "Latin letters"}


# One GET, JSON or nothing. Any hiccup is a None, the panel does not need to hear about our network drama.
def _get(url, **params):
    try:
        # LRCLIB asks apps to say who they are and where they live
        agent = f"Mini-fy/{VERSION} (https://twitter.com/MegaNexas_)"
        r = requests.get(url, params=params, headers={"User-Agent": agent}, timeout=TIMEOUT)
        return r.json() if r.ok else None
    except Exception:
        return None


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Text helpers   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# LRC text in, (times, lines) out. A line with several timestamps is a repeated chorus, so it gets one row per stamp.
def parse_lrc(lrc):
    rows = []
    for line in (lrc or "").splitlines():
        text = html.unescape(re.sub(r"\[.*?\]", "", line)).strip()
        # some uploads open with credit lines (writer, composer...), those are not lyrics
        if re.match(r"^(作词|作詞|作曲|编曲|編曲|制作人|词|曲)\s*[:：]", text):
            continue
        for m, s in re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", line):
            rows.append((int(m) * 60 + float(s), text or "♪"))
    rows.sort()
    # a file with nothing but gaps is not lyrics
    if not any(t != "♪" for _, t in rows):
        return [], []
    return [r[0] for r in rows], [r[1] for r in rows]


# Which alphabet is this song wearing? Kana is checked before plain han, otherwise every Japanese song with serious
# kanji gets mistaken for Chinese.
def script_of(texts):
    s = "".join(texts)
    count = lambda pattern: len(re.findall(pattern, s))
    kana, hangul = count(r"[\u3040-\u30ff]"), count(r"[\uac00-\ud7a3]")
    han, cyr, latin = count(r"[\u4e00-\u9fff]"), count(r"[\u0400-\u04ff]"), count(r"[A-Za-z]")
    # English-heavy K-pop and J-pop still count, a fifth of the letters is enough
    threshold = max(8, (kana + hangul + han + cyr + latin) * 0.2)
    if hangul >= threshold:
        return "ko"
    if kana >= 5 and kana + han >= threshold:
        return "ja"
    if han >= threshold:
        return "zh"
    if cyr >= threshold:
        return "cyr"
    return "latin"


# A rough sniff test: enough "the" and "you" and it is English, not somebody's Romaji.
def _is_english(texts):
    words = re.findall(r"[a-z']+", " ".join(texts).lower())
    common = {"the", "you", "and", "i'm", "my", "is", "it", "that", "of", "your"}
    return bool(words) and sum(w in common for w in words) / len(words) > 0.08


# Squash a name down to bare letters and digits, so "Song!", "song" and the full-width version all shake hands.
def _norm(s):
    s = unicodedata.normalize("NFKC", s or "").casefold()
    return re.sub(r"[\W_]+", "", s)


# Equal, or one tucked inside the other. Very short names must match exactly, or "Go" would marry half the catalogue.
def _same(a, b):
    a, b = _norm(a), _norm(b)
    return bool(a and b) and (a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a)))


# Is this search hit really our song? Wrong lyrics are worse than no lyrics.
def _matches(title, artist, dur, hit_title, hit_artist, hit_dur):
    gap = abs(hit_dur - dur) if hit_dur and dur else None
    if not _same(title, hit_title):
        return False
    if _same(artist, hit_artist):
        return gap is None or gap <= 10
    # artist written in another alphabet: only trust a near identical length
    return gap is not None and gap <= 2


# Pack one upload into our version dict. Timed lines first, plain text as the backup, and None when there is nothing to
# sing.
def _version(vid, source, synced_lrc="", plain="", detail=""):
    times, texts = parse_lrc(synced_lrc)
    synced = bool(texts)
    if not synced:
        texts = [html.unescape(t).strip() for t in (plain or "").splitlines() if t.strip()]
        if not texts:
            return None
    return {"id": vid, "source": source, "script": script_of(texts), "label": detail, "synced": synced,
            "times": times, "texts": texts}


# Drop "(feat. ...)" and "- Remastered" and keep only the first artist. Search engines have no patience for the small
# print.
def clean_query(title, artist):
    clean = re.sub(r"\s*(\(|\[|-\s).*$", "", title or "").strip() or (title or "")
    return clean, (artist or "").split(",")[0].strip()


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   LRCLIB   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# One LRCLIB record -> one version. The menu detail is the length and album, so you can tell the twins apart.
def _from_lrclib(x):
    dur = int(x.get("duration") or 0)
    detail = " · ".join(p for p in (f"{dur // 60}:{dur % 60:02d}" if dur else "", (x.get("albumName") or "")[:28]) if p)
    return _version(f"lrclib:{x.get('id')}", "LRCLIB", x.get("syncedLyrics"), x.get("plainLyrics"), detail)


# The exact match, the same as before. Fast, so the panel can show it while the rest is still searching.
def lrclib_exact(title, artist, album, dur):
    clean, first = clean_query(title, artist)
    return (_get(LRCLIB + "get", artist_name=artist, track_name=title, album_name=album, duration=int(dur))
            or _get(LRCLIB + "get", artist_name=first, track_name=clean))


# Every other upload of this song on LRCLIB: this is where the Romaji and alternate versions come from.
def lrclib_search(title, artist, dur):
    clean, first = clean_query(title, artist)
    hits = (_get(LRCLIB + "search", track_name=clean, artist_name=first) or []) + \
           (_get(LRCLIB + "search", q=f"{clean} {first}") or [])

    def wanted(x):
        hit_dur = x.get("duration") or 0
        if _matches(clean, first, dur, x.get("trackName"), x.get("artistName"), hit_dur):
            return True
        # a romanized upload has a romanized title, so go by artist and length
        return _same(first, x.get("artistName")) and bool(hit_dur) and abs(hit_dur - dur) <= 1.5 \
            and script_of([title]) != script_of([x.get("trackName") or ""])
    return sorted((x for x in hits if wanted(x)), key=lambda x: abs((x.get("duration") or 0) - dur))


# Exact match first, synced before plain, no two copies of the same text.
def lrclib_versions(exact, hits):
    out, seen_ids, seen_text = [], set(), set()
    for x in ([exact] if exact else []) + hits:
        v = _from_lrclib(x)
        if not v or v["id"] in seen_ids:
            continue
        key = (v["synced"], _norm("".join(v["texts"])))
        seen_ids.add(v["id"])
        if key not in seen_text:
            seen_text.add(key)
            out.append(v)
    out.sort(key=lambda v: not v["synced"])
    # A Latin upload next to a Japanese / Korean / ... one that is not English is a romanized version
    foreign = next((v["script"] for v in out if v["script"] in ROMAN_NAMES), None)
    for v in out:
        if foreign and v["script"] == "latin" and not _is_english(v["texts"]):
            v["script"], v["roman_of"] = "roman", foreign
    # keep the first of every script inside the cap, so a Romaji upload cannot fall off the end
    firsts = {}
    for v in out:
        firsts.setdefault(v["script"], v)
    keep = list(firsts.values())
    keep += [v for v in out if v not in keep][:MAX_VERSIONS - len(keep)]
    return [v for v in out if v in keep]


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   The whole lookup   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# emit(versions, status) may be called twice: first with the exact match, then with the full list.
def find(title, artist, album, dur, emit):
    exact = lrclib_exact(title, artist, album, dur)
    first = _from_lrclib(exact) if exact else None
    if first and first["synced"]:
        emit([first], "synced")
    versions = lrclib_versions(exact, lrclib_search(title, artist, dur))
    instrumental = bool(exact and exact.get("instrumental"))
    status = "synced" if versions else "instrumental" if instrumental else "none"
    emit(versions, status)


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Romanizing (offline)   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

_tagger = None


# fugashi (MeCab) with the unidic-lite dictionary reads the kanji, jaconv spells the reading in Latin letters
def _romaji(line):
    global _tagger
    import fugashi
    import jaconv
    _tagger = _tagger or fugashi.Tagger()
    words = []
    for w in _tagger(line):
        # particles are spelled one way and said another (ha -> wa), so they go by pronunciation
        kana = getattr(w.feature, "pron" if w.feature.pos1 == "助詞" else "kana", None)
        if not kana or kana == "*":
            kana = w.surface
        text = jaconv.kana2alphabet(jaconv.kata2hira(kana))
        # a long-vowel bar repeats the vowel before it
        text = re.sub(r"([aiueo])[ーｰ-]", r"\1\1", text)
        # verb endings belong to their verb: "mite iru", but "miteta" stays one word
        if words and (w.feature.pos1 == "助動詞" or w.surface in ("て", "で") and w.feature.pos2 == "接続助詞"):
            words[-1] += text
        else:
            words.append(text)
    return " ".join(words)


# Chinese to Pinyin, no tone marks. We are singing along, not sitting an exam.
def _pinyin(line):
    from pypinyin import lazy_pinyin
    return " ".join(p.strip() for p in lazy_pinyin(line) if p.strip())


# Korean needs no dictionary: every Hangul syllable is maths (lead, vowel, tail), so these three tables do the lot. "_"
# means silent.
_KO_LEAD = "g kk n d tt r m b pp s ss _ j jj ch k t p h".split()
_KO_VOWEL = "a ae ya yae eo e yeo ye o wa wae oe yo u wo we wi yu eu ui i".split()
_KO_TAIL = "_ k k k n n n t l k m l l l p l m p p t t ng t t k t p t".split()
# final consonants that carry over to a following vowel: index -> (stays, moves)
_KO_LINK = {1: ("", "g"), 2: ("", "kk"), 4: ("", "n"), 7: ("", "d"), 8: ("", "r"), 16: ("", "m"), 17: ("", "b"),
            19: ("", "s"), 20: ("", "ss"), 22: ("", "j"), 23: ("", "ch"), 24: ("", "k"), 25: ("", "t"),
            26: ("", "p"), 27: ("", ""), 9: ("l", "g"), 10: ("l", "m"), 11: ("l", "b"), 18: ("p", "s")}


# Syllable by syllable. The one party trick: a final consonant slides over to a following vowel, the way it is actually
# sung.
def _hangul(line):
    out, carry = [], None
    for i, ch in enumerate(line):
        n = ord(ch) - 0xAC00
        if not 0 <= n < 11172:
            out.append(ch)
            continue
        lead, vowel, tail = n // 588, n % 588 // 28, n % 28
        start = carry if carry is not None else _KO_LEAD[lead].replace("_", "")
        carry, end = None, _KO_TAIL[tail].replace("_", "")
        after = ord(line[i + 1]) - 0xAC00 if i + 1 < len(line) else -1
        if tail in _KO_LINK and 0 <= after < 11172 and after // 588 == 11:
            end, carry = _KO_LINK[tail]
        out.append(start + _KO_VOWEL[vowel] + end)
    return "".join(out)


# Cyrillic, letter for letter. "_" marks the signs that make no sound of their own and just stand there looking
# important.
_CYR = dict(zip("абвгдежзийклмнопрстуфхцчшщъыьэюяєіїґ",
                "a b v g d e zh z i y k l m n o p r s t u f kh ts ch sh shch _ y _ e yu ya ye i yi g".split()))
_CYR["ё"] = "yo"


# Swap each letter and keep the capitals, so names still look like names.
def _cyrillic(line):
    out = []
    for ch in line:
        r = _CYR.get(ch.lower())
        if r is None:
            out.append(ch)
            continue
        r = r.replace("_", "")
        out.append(r.capitalize() if ch.isupper() else r)
    return "".join(out)


# A romanized copy of a version, or None when there is nothing to do or the library is missing.
def romanize(version):
    convert = {"ja": _romaji, "ko": _hangul, "zh": _pinyin, "cyr": _cyrillic}.get(version["script"])
    if not convert:
        return None
    try:
        texts = [convert(t) if t != "♪" else t for t in version["texts"]]
    except Exception:
        return None
    return {**version, "id": version["id"] + ":roman", "script": "roman", "roman_of": version["script"],
            "texts": texts, "auto": True}


# What goes on the panel. A version picked by hand is shown exactly as picked (":roman" = converted on this PC).
# Without a pick it is the best one, and with the sing-along switch on in Latin letters: an upload that somebody
# romanized by hand beats the automatic conversion.
def choose(versions, pick=None, roman=False):
    if not versions:
        return None
    if pick:
        base = next((v for v in versions if v["id"] == pick.removesuffix(":roman")), None)
        if base:
            return (romanize(base) or base) if pick.endswith(":roman") else base
    best = versions[0]
    if not roman or best["script"] not in ROMAN_NAMES:
        return best
    uploaded = next((v for v in versions if v.get("roman_of") == best["script"]
                     and v["synced"] >= best["synced"]), None)
    return uploaded or romanize(best) or best


# What a version calls itself in the list, for example "Romaji - 3:45 - Album name".
def menu_label(v):
    kind = ROMAN_NAMES.get(v.get("roman_of")) or SCRIPT_NAMES[v["script"]]
    parts = [kind, v["label"], "" if v["synced"] else "not synced"]
    return " · ".join(p for p in parts if p)
