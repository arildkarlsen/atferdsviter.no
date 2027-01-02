#!/usr/bin/env python3
"""Bygg atferdsviter.no: arkiv (index.html) + egen side per fulltekst
(tekst/<slug>.html) + tema-sider (tema/<slug>.html) + sitemap.xml,
robots.txt, stil.css og felles.js.

Bruk:  python3 bygg-sider.py <kilde-index.html> <utmappe>
Kilde-index.html må inneholde `const D=[...]` med arkivdataene
(date, title, link, source, group, type, rel, summary, tema, themes,
og text der hele teksten er hentet). Skriptet er idempotent: det kan
kjøres på nytt på den genererte index.html etter at nye fulltekster er
lagt inn i D, og regenererer da tekst-/tema-sider og sitemap.
"""
import html
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

BASE = "https://atferdsviter.no"
AUTHOR = "Arild Walter Gladmann Karlsen"

TEMA_INTRO = {
    "Skinner og atferdsanalyse": "Arild Karlsen skriver om B. F. Skinner og atferdsanalysen som vitenskap: seleksjon ved konsekvenser, radikal behaviorisme og hvorfor atferd forklares av miljøet og historien, ikke av indre instanser. Mange tekster er forsvar for faget mot det han mener er misforståelser og demonisering.",
    "Forsterkning": "Forsterkning er kjernen i Karlsens tekster: hvordan konsekvenser øker eller svekker atferd, forskjellen på positiv og negativ forsterkning, og hvordan forsterkere kan arrangeres i opplæring, behandling og hverdagsliv.",
    "Psykiatri og diagnoser": "Karlsen kritiserer psykiatriske diagnoser og sykdomsforklaringer på atferd. Tekstene argumenterer for at det som kalles psykiske lidelser bedre forstås som atferd formet av forsterkningshistorie, og at diagnoser ofte forklarer ingenting.",
    "Religion og overtro": "Tekster om religion, overtro og magisk tenkning, sett med atferdsanalytiske øyne: hvordan religiøs atferd forsterkes, og hvorfor Karlsen mener overtro bør motarbeides med kunnskap om atferd.",
    "Barn og barnevern": "Om barn, oppdragelse og barnevern: hvordan barns atferd formes av konsekvenser, kritikk av tvang og straff i omsorgen, og forslag til hvordan voksne kan arrangere bedre betingelser for læring og trivsel.",
    "Straff og tvang": "Karlsen skriver mot straff og tvang som virkemidler, i skole, omsorg, psykiatri og rettsvesen. Tekstene forklarer hvorfor straff sjelden lærer bort ønsket atferd, og hva som kan gjøres i stedet.",
    "Politikk og samfunn": "Politikk og samfunnsspørsmål kommentert fra et atferdsanalytisk ståsted: hvordan lover, regler og institusjoner virker som konsekvenser på folks atferd, og hvorfor gode intensjoner ikke er nok.",
    "Skole og undervisning": "Om skole, undervisning og læring: presisjonsopplæring, Direct Instruction, kritikk av læringsstiler og annen pedagogisk overtro, og hvordan undervisning bør arrangeres så alle elever lærer.",
    "Verbal atferd og språk": "Verbal atferd etter Skinner: hvordan språk læres og opprettholdes av sosiale konsekvenser, lesing og skriving, og kritikk av forklaringer som legger språket inn i hjernen eller sinnet.",
    "Sinn og følelser": "Om sinn, følelser, tanker og bevissthet: Karlsen argumenterer for at mentale begreper ikke forklarer atferd, og at følelser og tanker selv er atferd som må forklares av miljø og historie.",
    "Autisme og utviklingshemming": "Tekster om autisme og utviklingshemming: tidlig og intensiv opplæring basert på atferdsanalyse, kritikk av tilnærminger uten dokumentert effekt, og om rettigheter til virksom hjelp.",
    "Teknologi og KI": "Om teknologi, kunstig intelligens og maskiner: hva atferdsanalysen kan si om læring hos mennesker og maskiner, og kommentarer til ny teknologi i skole og samfunn.",
    "Motstandstrening": "Motstandstrening (kontraatferd) er Karlsens eget begrep og kanskje hans mest originale bidrag: hvordan atferd som møter motstand kan trenes opp, og hvorfor motstand er en forutsetning for læring og utvikling.",
    "Rus og avhengighet": "Om rus, avhengighet og behandling: avhengighet forstått som atferd opprettholdt av forsterkning, og kritikk av sykdomsmodeller og tvangsbehandling.",
}


# Temaklassifisering (nøkkelord) — kjøres på nytt ved hver bygging;
# eksisterende temaer beholdes, nye treff legges til.
import re
THEMES={
 "Skinner og atferdsanalyse":[r"skinner",r"atferdsanalyse",r"atferdsanalytisk",r"behavioris",r"radikal behaviorisme",r"seleksjon ved konsekvenser",r"operant",r"betinging",r"atferdsvitenskap",r"behavior analysis",r"\baba\b",r"eab\b",r"nafo",r"atferdsviter"],
 "Forsterkning":[r"forsterk",r"reinforc",r"positiv forsterkning",r"negativ forsterkning",r"ekstinksjon",r"utslukking",r"konsekvenser",r"token",r"belønn"],
 "Psykiatri og diagnoser":[r"psykiatri",r"diagnos",r"psykisk",r"adhd",r"depresjon",r"angst",r"schizofreni",r"bipolar",r"personlighetsforstyrrelse",r"medisin",r"psykofarmaka",r"terapi",r"psykolog"],
 "Religion og overtro":[r"religion",r"gud\b",r"overtro",r"jehova",r"kristen",r"islam",r"muslim",r"bibel",r"kirke",r"ateis",r"magisk tenkning",r"astrologi",r"homeopati",r"alternativ behandling",r"paranormal",r"sjel\b"],
 "Barn og barnevern":[r"barnevern",r"\bbarn\b",r"oppdragelse",r"foreldre",r"omsorg",r"fosterhjem",r"ungdom",r"spedbarn"],
 "Straff og tvang":[r"straff",r"tvang",r"fengsel",r"kriminal",r"politi",r"rettsvesen",r"domstol",r"vold"],
 "Politikk og samfunn":[r"politikk",r"politiker",r"storting",r"regjering",r"parti",r"valg",r"samfunn",r"demokrati",r"frp\b",r"arbeiderpartiet",r"høyre\b",r"mdg\b",r"klima",r"innvandring"],
 "Skole og undervisning":[r"skole",r"undervisning",r"lærer",r"elev",r"læringsstil",r"presisjonsopplæring",r"direct instruction",r"pedagog",r"utdanning",r"lesing",r"regning"],
 "Verbal atferd og språk":[r"verbal atferd",r"språk",r"lesing",r"skriving",r"ord\b",r"begrep",r"kommunikasjon",r"tale\b"],
 "Sinn og følelser":[r"sinn\b",r"følelse",r"tanker",r"bevissthet",r"mental",r"fri vilje",r"selv\b",r"personlighet",r"emosjon",r"vilje"],
 "Autisme og utviklingshemming":[r"autisme",r"autist",r"utviklingshemming",r"utviklingshemmet",r"down syndrom",r"eibi",r"tidlig intensiv",r"funksjonshemming",r"spesialpedagog"],
 "Teknologi og KI":[r"kunstig intelligens",r"\bki\b",r"teknologi",r"datamaskin",r"robot",r"internett",r"facebook",r"sosiale medier",r"chatgpt",r"maskinlæring"],
 "Motstandstrening":[r"motstandstrening",r"kontraatferd",r"motstand"],
 "Rus og avhengighet":[r"\brus\b",r"avhengighet",r"alkohol",r"narkotika",r"heroin",r"cannabis",r"røyking",r"spillavhengighet",r"avhengig",r"dop\b",r"vin\b",r"øl\b"],
}
def klassifiser_temaer(text):
    t=(text or '').lower()
    return [name for name,pats in THEMES.items() if any(re.search(p,t) for p in pats)]


def slugify(s, maxlen=70):
    s = s.lower().replace("æ", "ae").replace("ø", "o").replace("å", "a")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:maxlen].strip("-") or "tekst"


def esc(s):
    return html.escape(s or "", quote=True)


def lesetid(text):
    words = len((text or "").split())
    return max(1, round(words / 200))


def utdrag(entry, maxlen=180):
    src = (entry.get("summary") or entry.get("text") or "").replace("\n", " ")
    src = re.sub(r"\s+", " ", src).strip()
    if len(src) <= maxlen:
        return src
    return src[:maxlen].rsplit(" ", 1)[0] + "…"


def paragraphs(text):
    parts = re.split(r"\n\s*\n", (text or "").strip())
    out = []
    for p in parts:
        p = p.strip()
        if p:
            out.append("<p>" + esc(p).replace("\n", "<br>") + "</p>")
    return "\n".join(out)


STIL = """:root{--bg:#f7f5f0;--card:#fff;--text:#222;--muted:#555;--line:#e0ddd6;--accent:#175c2c;--badge:#e8efe7;--warn:#8a6d1a;--mark:#ffe58a}
html[data-theme=dark]{--bg:#171914;--card:#22241f;--text:#ece9e0;--muted:#b3afa2;--line:#3a3d35;--accent:#8fd0a0;--badge:#2c362c;--warn:#e0c06a;--mark:#6b5a12}
body{font-family:system-ui,-apple-system,sans-serif;font-size:18px;line-height:1.6;margin:0;background:var(--bg);color:var(--text)}
main{max-width:900px;margin:auto;padding:24px 16px 60px}
h1{font-size:34px;line-height:1.2;margin-bottom:4px}
h2{line-height:1.3}
a{color:var(--accent)}
.sub{color:var(--muted)}
.stats{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0}
.stat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 14px}
.controls{display:grid;grid-template-columns:2fr 1fr 1fr 1fr 1fr auto;gap:8px;margin:16px 0}
input,select,button{font:inherit;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--text)}
button{cursor:pointer}
article{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;margin:12px 0}
article h2{font-size:21px;margin:4px 0}
article h2 a{color:var(--text);text-decoration:none}
article h2 a:hover{text-decoration:underline}
.meta{color:var(--muted);font-size:15px}
.badge{display:inline-block;background:var(--badge);border-radius:999px;padding:2px 9px;margin:0 5px 5px 0;font-size:14px}
a.badge{color:var(--text);text-decoration:none}
a.badge:hover{text-decoration:underline}
.badge.ny{background:var(--accent);color:var(--bg);font-weight:700}
.themebtn{cursor:pointer;border:1px solid var(--line);background:var(--badge);border-radius:999px;padding:2px 9px;margin:0 5px 5px 0;font-size:14px;color:var(--text)}
details{margin:10px 0}
summary{cursor:pointer;color:var(--accent);font-weight:600}
.fulltekst{white-space:pre-wrap;line-height:1.65;margin-top:10px}
.kommer{color:var(--warn);font-size:15px}
.note{color:var(--muted);font-size:15px}
.treff{background:var(--bg);border-left:4px solid var(--accent);padding:8px 12px;border-radius:0 8px 8px 0;font-size:16px}
mark{background:var(--mark);color:inherit;padding:0 2px;border-radius:3px}
.topbar{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.temaliste{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.deling{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}
.deling a,.deling button{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:999px;padding:6px 14px;font-size:15px;text-decoration:none;cursor:pointer}
.tekstbody{font-size:19px;line-height:1.75}
.ingress{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 18px}
.temaliste-oppforinger{list-style:none;padding:0}
.temaliste-oppforinger li{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin:8px 0}
footer{color:var(--muted);font-size:15px;margin-top:40px}
a,.fulltekst,.tekstbody,.treff,.ingress,article h2,.temaliste-oppforinger li{overflow-wrap:anywhere}
.controls>*{min-width:0}
.controls input,.controls select{width:100%;box-sizing:border-box}
.omarkivet>summary{display:none}
.temaer>summary{font-size:24px;font-weight:700;color:var(--text);margin:18px 0 6px}
.temaer>summary h2{display:inline;font-size:24px;margin:0}
@media(max-width:700px){
main{display:flex;flex-direction:column;padding:16px 14px 48px}
.topbar{order:0}.controls{order:1}.omarkivet{order:2}.stats{order:3}.temaer{order:4}
#temanote{order:5}#count{order:6}#list{order:7}#more{order:8}footer{order:9}
.controls{grid-template-columns:1fr 1fr;margin:10px 0 4px}
.controls input{grid-column:1/-1}
h1{font-size:26px}body{font-size:17px}.tekstbody{font-size:18px}
#morkmodus{padding:6px 10px;font-size:14px}
.omarkivet{margin:6px 0 0}
.omarkivet>summary{display:block;font-size:15px}
.omarkivet .sub{font-size:16px;margin:6px 0}
.stats{gap:0;margin:8px 0 2px;font-size:15px;color:var(--muted)}
.stat{background:none;border:0;border-radius:0;padding:0}
.stat:not(:last-child)::after{content:" ·\\00a0"}
.temaer{margin:0}
#temanote:empty{display:none}
#count{margin:8px 0}
.temaer>summary{font-size:19px;margin:8px 0 4px;padding:8px 0}
.temaer>summary h2{font-size:19px}
a.badge,.themebtn{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;padding:8px 12px}
.deling a,.deling button{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;padding:8px 16px}
article{padding:14px}
article h2{font-size:20px}
}
"""

FELLES_JS = """(function(){
var root=document.documentElement;
function setTheme(t){root.setAttribute('data-theme',t);try{localStorage.setItem('atferdsviter-tema',t)}catch(e){}
 var b=document.getElementById('morkmodus');if(b)b.textContent=t==='dark'?'☀ Lys modus':'🌙 Mørk modus';}
var saved=null;try{saved=localStorage.getItem('atferdsviter-tema')}catch(e){}
setTheme(saved||(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'));
document.addEventListener('click',function(e){
 if(e.target.id==='morkmodus'){setTheme(root.getAttribute('data-theme')==='dark'?'light':'dark');}
 var k=e.target.closest('[data-kopier]');if(k){var url=k.getAttribute('data-kopier');
  if(navigator.clipboard){navigator.clipboard.writeText(url).then(function(){k.textContent='Lenke kopiert ✓';setTimeout(function(){k.textContent='Kopier lenke'},2000)});}}
 var d=e.target.closest('[data-del]');if(d&&navigator.share){e.preventDefault();
  navigator.share({title:document.title,url:d.getAttribute('data-del')}).catch(function(){});}
});
})();
"""

HEAD_TEMA_SCRIPT = """<script>(function(){try{var t=localStorage.getItem('atferdsviter-tema');if(t)document.documentElement.setAttribute('data-theme',t);else if(matchMedia('(prefers-color-scheme: dark)').matches)document.documentElement.setAttribute('data-theme','dark')}catch(e){}})();</script>"""


def head(title, desc, canonical, og_type="website", extra=""):
    return f"""<!doctype html>
<html lang="nb"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:site_name" content="Atferdsviter">
<meta property="og:locale" content="nb_NO">
<meta name="twitter:card" content="summary">
{extra}{HEAD_TEMA_SCRIPT}
<link rel="stylesheet" href="/stil.css">
<script src="/felles.js" defer></script>
<script data-goatcounter="https://atferdsviter.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</head>"""


def deling(url, title):
    from urllib.parse import quote
    return f"""<div class="deling"><span>Del:</span>
<button type="button" data-kopier="{esc(url)}">Kopier lenke</button>
<a href="https://www.facebook.com/sharer/sharer.php?u={quote(url, safe='')}" target="_blank" rel="noopener">Facebook</a>
<a href="mailto:?subject={quote(title)}&amp;body={quote(url)}">E-post</a>
<button type="button" data-del="{esc(url)}">Del …</button></div>"""


def bilde_note(d):
    """Bildemetadata fra Facebook: ingen bildefiler finnes i dataene,
    bare medietype og ev. OCR/oppsummering. Vis en ærlig note med
    lenke til originalen i stedet for å late som bildet er her."""
    bilder = d.get("images") or []
    if not bilder:
        return ""
    deler = []
    for b in bilder:
        t = b.get("media_type") or ""
        slag = "video" if "video" in t else "bilde"
        tekst = (b.get("media_summary") or b.get("media_ocr") or "").strip()
        if tekst:
            deler.append(f'<div class="ingress"><strong>Tekst i {"bildet" if slag == "bilde" else "videoen"} '
                         f'(maskinlest):</strong> {esc(tekst)}</div>')
        else:
            deler.append(f'<p class="note">Innlegget hadde {slag} på Facebook; '
                         f'se <a href="{esc(d["link"])}" target="_blank" '
                         f'rel="noopener">originalen</a>.</p>')
    return "\n".join(deler)


def main():
    src = Path(sys.argv[1]).read_text(encoding="utf-8")
    out = Path(sys.argv[2])
    i = src.index("const D=") + len("const D=")
    D, _ = json.JSONDecoder().raw_decode(src[i:])

    # Slugs for alle oppføringer (stabile: dato + tittel)
    # Temaer: klassifiser på nytt fra tittel/oppsummering/fulltekst,
    # behold eksisterende temaer (union) så ingen mister tema.
    for d in D:
        funnet = klassifiser_temaer(
            d.get("title", "") + " " + d.get("summary", "") + " " + (d.get("text") or ""))
        d["themes"] = list(dict.fromkeys(list(d.get("themes", [])) + funnet))
    # Slugs: behold eksisterende (faste lenker), tildel nye unike til resten
    used = Counter(d["slug"] for d in D if d.get("slug"))
    for d in D:
        if d.get("slug"):
            continue
        base = f"{d['date']}-{slugify(d['title'])}"
        n = used[base] + 1
        slug = base if n == 1 else f"{base}-{n}"
        while used[slug]:
            n += 1
            slug = f"{base}-{n}"
        used[base] = n
        used[slug] = 1
        d["slug"] = slug

    themes = Counter(t for d in D for t in d.get("themes", []))
    theme_slug = {t: slugify(t) for t in themes}
    by_theme = defaultdict(list)
    for d in D:
        for t in d.get("themes", []):
            by_theme[t].append(d)

    full = [d for d in D if d.get("text")]
    (out / "tekst").mkdir(parents=True, exist_ok=True)
    (out / "tema").mkdir(parents=True, exist_ok=True)
    (out / "stil.css").write_text(STIL, encoding="utf-8")
    (out / "felles.js").write_text(FELLES_JS, encoding="utf-8")

    # ---- Egen side per fulltekst ----
    for d in full:
        url = f"{BASE}/tekst/{d['slug']}.html"
        desc = utdrag(d)
        tema_badges = "".join(
            f'<a class="badge" href="/tema/{theme_slug[t]}.html">{esc(t)}</a>'
            for t in d.get("themes", []))
        related = []
        if d.get("themes"):
            t0 = d["themes"][0]
            related = [x for x in by_theme[t0] if x is not d and x.get("text")][:5]
        related_html = ""
        if related:
            items = "".join(
                f'<li><span class="meta">{x["date"]}</span> '
                f'<a href="/tekst/{x["slug"]}.html">{esc(x["title"])}</a></li>'
                for x in related)
            related_html = (f'<h2>Andre tekster om {esc(d["themes"][0])}</h2>'
                            f'<ul class="temaliste-oppforinger">{items}</ul>')
        ld = json.dumps({
            "@context": "https://schema.org", "@type": "Article",
            "headline": d["title"], "datePublished": d["date"],
            "author": {"@type": "Person", "name": AUTHOR},
            "mainEntityOfPage": url, "description": desc,
        }, ensure_ascii=False)
        page = head(f"{d['title']} – Atferdsviter", desc, url, "article",
                    f'<meta property="article:published_time" content="{d["date"]}">'
                    f'<meta property="article:author" content="{AUTHOR}">'
                    f'<script type="application/ld+json">{ld}</script>\n')
        page += f"""<body><main>
<div class="topbar"><nav><a href="/">← Arkivet</a></nav><button type="button" id="morkmodus">🌙 Mørk modus</button></div>
<article>
<div class="meta">{d['date']} · {esc(d['source'])}{(' · ' + esc(d['group'])) if d.get('group') else ''} · {lesetid(d['text'])} min lesetid</div>
<h1>{esc(d['title'])}</h1>
<p>{tema_badges}</p>
{('<div class="ingress"><strong>Om teksten:</strong> ' + esc(d['summary']) + '</div>') if d.get('summary') else ''}
{bilde_note(d)}
<div class="tekstbody">
{paragraphs(d['text'])}
</div>
<p><a href="{esc(d['link'])}" target="_blank" rel="noopener">Originalen på Facebook →</a></p>
{deling(url, d['title'])}
</article>
{related_html}
<footer>Tekst av {AUTHOR}, først publisert på Facebook {d['date']}. <a href="/">Tilbake til arkivet</a></footer>
</main></body></html>"""
        (out / "tekst" / f"{d['slug']}.html").write_text(page, encoding="utf-8")

    # ---- Tema-sider ----
    for t, count in themes.most_common():
        url = f"{BASE}/tema/{theme_slug[t]}.html"
        intro = TEMA_INTRO.get(t, f"Arild Karlsens tekster om {t.lower()}.")
        desc = utdrag({"summary": intro}, 180)
        items = []
        for d in by_theme[t]:
            if d.get("text"):
                link = f"/tekst/{d['slug']}.html"
                badge = f'<span class="badge">Hele teksten · {lesetid(d["text"])} min</span>'
            else:
                link = f"/#oppforing-{d['slug']}"
                badge = '<span class="badge">Fulltekst kommer</span>'
            items.append(f'<li><span class="meta">{d["date"]}</span> '
                         f'<a href="{link}">{esc(d["title"])}</a> {badge}</li>')
        page = head(f"{t} – Arild Karlsens tekster – Atferdsviter", desc, url)
        page += f"""<body><main>
<div class="topbar"><nav><a href="/">← Arkivet</a></nav><button type="button" id="morkmodus">🌙 Mørk modus</button></div>
<h1>{esc(t)}</h1>
<p class="sub">{esc(intro)}</p>
<p>{count} oppføringer. <a href="/?tema={esc(t)}">Filtrer på dette temaet i arkivet</a> for å kombinere med søk, år og relevans.</p>
<p class="note">Temaene er satt med nøkkelordmatching i tittel, oppsummering og hele teksten der den finnes. En oppføring kan ha flere temaer.</p>
{deling(url, t + " – Arild Karlsens tekster")}
<ul class="temaliste-oppforinger">
{''.join(items)}
</ul>
<footer><a href="/">Tilbake til arkivet</a></footer>
</main></body></html>"""
        (out / "tema" / f"{theme_slug[t]}.html").write_text(page, encoding="utf-8")

    # ---- Arkiv (index.html) ----
    tema_links = "".join(
        f'<a class="badge" href="/tema/{theme_slug[t]}.html">{esc(t)} ({c})</a>'
        for t, c in themes.most_common())
    stats = (f'<div class="stat"><strong>{len(D)}</strong> oppføringer</div>'
             f'<div class="stat"><strong>{len(full)}</strong> med hele teksten</div>'
             f'<div class="stat"><strong>2010–2026</strong></div>'
             f'<div class="stat"><strong>{sum(1 for d in D if d["source"]=="Profil")}</strong> fra profilen</div>'
             f'<div class="stat"><strong>{sum(1 for d in D if d["source"]!="Profil")}</strong> fra grupper</div>')
    desc = (f"{AUTHOR}s atferdsanalytiske tekster fra Facebook 2010–2026: "
            f"{len(D)} oppføringer, {len(full)} med hele teksten, søk og tema-filtre.")
    ld = json.dumps({
        "@context": "https://schema.org", "@type": "WebSite",
        "name": "Atferdsviter", "url": BASE + "/",
        "author": {"@type": "Person", "name": AUTHOR},
        "description": desc,
    }, ensure_ascii=False)
    # Arkivdata i egne JS-filer (index.html alene blir for stor å pushe
    # via GitHub-connectoren når fulltekstene er mange).
    (out / "arkivdata").mkdir(parents=True, exist_ok=True)
    chunks, cur, cur_size = [], [], 0
    for d in D:
        n = len(json.dumps(d, ensure_ascii=False).encode("utf-8")) + 1
        if cur and cur_size + n > 3_000_000:
            chunks.append(cur); cur, cur_size = [], 0
        cur.append(d); cur_size += n
    if cur:
        chunks.append(cur)
    for i, ch in enumerate(chunks, 1):
        (out / "arkivdata" / f"arkiv-{i}.js").write_text(
            f"window.__ARKIV{i}=" + json.dumps(ch, ensure_ascii=False) + ";\n",
            encoding="utf-8")
    arkivdata_scripts = "".join(
        f'<script src="/arkivdata/arkiv-{i}.js"></script>\n'
        for i in range(1, len(chunks) + 1))
    arkivdata_expr = "[" + ",".join(
        f"...window.__ARKIV{i}" for i in range(1, len(chunks) + 1)) + "]"

    index = head("Atferdsviter – Arild Karlsens tekster", desc, BASE + "/",
                 extra=f'<script type="application/ld+json">{ld}</script>\n')
    index += f"""<body><main>
<div class="topbar"><h1>Atferdsviter</h1><button type="button" id="morkmodus">🌙 Mørk modus</button></div>
<details class="omarkivet" open><summary>Om arkivet</summary><p class="sub">{AUTHOR}s atferdsanalytiske tekster fra Facebook, 2010–2026. Der hele teksten er hentet, kan den leses her og på egen side med fast lenke; lenken til originalen på Facebook står alltid ved. Oppføringer merket «Fulltekst kommer» har foreløpig bare tittel, dato og lenke. Nye innlegg legges til hver dag.</p></details>
<div class="stats">{stats}</div>
<details class="temaer" open><summary><h2>Temaer</h2></summary>
<div class="temaliste">{tema_links}</div></details>
<div class="controls"><input id="q" aria-label="Søk i tittel, tema, oppsummering eller hele teksten" placeholder="Søk i arkivet …"><select id="theme" aria-label="Tema"><option value="">Alle temaer</option></select><select id="year" aria-label="År"><option value="">Alle år</option></select><select id="source" aria-label="Kilde"><option value="">Profil og grupper</option><option>Profil</option><option>Gruppe</option></select><select id="rel" aria-label="Relevans"><option value="">All relevans</option><option>kjerne</option><option>grensetilfelle</option><option>uklar</option></select><button type="button" id="reset">Nullstill</button></div>
<p class="note" id="temanote"></p>
<p id="count"></p><section id="list"></section><button type="button" id="more">Vis flere</button>
<footer>Tekster av {AUTHOR}. Temaene er satt med nøkkelordmatching; en oppføring kan ha flere temaer.</footer>
</main>
{arkivdata_scripts}
<script>const D={arkivdata_expr};
const THEME_SLUG={json.dumps(theme_slug, ensure_ascii=False)};
{ARKIV_JS}
</script></body></html>"""
    (out / "index.html").write_text(index, encoding="utf-8")

    # ---- Sitemap + robots ----
    urls = [(BASE + "/", max(d["date"] for d in D))]
    urls += [(f"{BASE}/tema/{theme_slug[t]}.html",
              max(d["date"] for d in by_theme[t])) for t in themes]
    urls += [(f"{BASE}/tekst/{d['slug']}.html", d["date"]) for d in full]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{esc(u)}</loc><lastmod>{lm}</lastmod></url>"
           for u, lm in urls]
    sm.append("</urlset>")
    (out / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
        encoding="utf-8")

    print(f"Oppføringer: {len(D)}, fulltekst-sider: {len(full)}, "
          f"tema-sider: {len(themes)}, sitemap-URLer: {len(urls)}")


ARKIV_JS = r"""
if(matchMedia('(max-width:700px)').matches)for(const d of document.querySelectorAll('.omarkivet,.temaer'))d.removeAttribute('open');
const NYESTE=new Set(D.map((x,i)=>[x,i]).sort((a,b)=>b[0].date.localeCompare(a[0].date)||a[1]-b[1]).slice(0,10).map(p=>p[0]));
let shown=100, single=null;
const $=id=>document.getElementById(id);
const years=[...new Set(D.map(x=>x.date.slice(0,4)))].sort().reverse();
for(const y of years)$('year').add(new Option(y,y));
const themeCounts={};for(const x of D)for(const t of (x.themes||[]))themeCounts[t]=(themeCounts[t]||0)+1;
for(const t of Object.keys(themeCounts).sort((a,b)=>themeCounts[b]-themeCounts[a]))$('theme').add(new Option(t+' ('+themeCounts[t]+')',t));
const noTheme=D.filter(x=>!(x.themes||[]).length).length;
if(noTheme)$('theme').add(new Option('Uten tema foreløpig ('+noTheme+')','__none'));
function norm(s){return (s||'').toLowerCase().replace(/æ/g,'ae').replace(/ø/g,'o').replace(/å/g,'a').normalize('NFD').replace(/[\u0300-\u036f]/g,'')}
function words(s){return norm(s).split(/[^a-z0-9]+/).filter(w=>w.length>=3)}
for(const x of D){
  x._hay=norm(x.title+' '+x.tema+' '+(x.themes||[]).join(' ')+' '+x.summary+' '+x.group+' '+(x.text||''));
  x._title=norm(x.title); x._sum=norm(x.summary);
  x._wset=new Set(words(x.title+' '+x.tema+' '+(x.themes||[]).join(' ')+' '+x.summary+' '+(x.text||'')));
  x._pos={};
  if(x.text){const re=/[A-Za-zÆØÅæøå0-9]+/g;let m;while((m=re.exec(x.text))){const w=norm(m[0]);if(w.length>=3&&!(w in x._pos))x._pos[w]=m.index;}}
  x._min= x.text?Math.max(1,Math.round(x.text.split(/\s+/).length/200)):0;
}
function lev(a,b,max){if(Math.abs(a.length-b.length)>max)return max+1;
  let prev=[...Array(b.length+1).keys()];
  for(let i=1;i<=a.length;i++){let cur=[i];let best=i;
    for(let j=1;j<=b.length;j++){cur[j]=Math.min(prev[j]+1,cur[j-1]+1,prev[j-1]+(a[i-1]===b[j-1]?0:1));best=Math.min(best,cur[j]);}
    if(best>max)return max+1;prev=cur;}
  return prev[b.length];}
function tokenMatch(x,tok){
  if(x._hay.includes(tok))return tok;
  if(tok.length<5)return null;
  const max=tok.length>=8?2:1;
  for(const w of x._wset){if(Math.abs(w.length-tok.length)<=max&&lev(tok,w,max)<=max)return w;}
  return null;}
function search(q){
  const toks=words(q); if(!toks.length)return null;
  const res=[];
  for(const x of D){let score=0,matched=[];let ok=true;
    for(const tok of toks){const m=tokenMatch(x,tok);if(!m){ok=false;break;}
      matched.push(m);
      score+=x._title.includes(tok)?10:(x._sum.includes(tok)?4:1);}
    if(ok)res.push({x,score,matched});}
  res.sort((a,b)=>b.score-a.score||b.x.date.localeCompare(a.x.date));
  return res;}
function esc(s){const d=document.createElement('div');d.textContent=s||'';return d.innerHTML}
function excerpt(x,matched){
  if(!matched)return '';
  if(!x.text)return '';
  let pos=-1,word='';
  for(const w in x._pos){for(const m of matched){
    let cp=0;while(cp<w.length&&cp<m.length&&w[cp]===m[cp])cp++;
    if(w===m||(cp>=5&&cp>=Math.min(w.length,m.length)-2)){
      if(pos<0||x._pos[w]<pos){pos=x._pos[w];word=w;}break;}}}
  if(pos<0)return '';
  const hit=(x.text.slice(pos).match(/^[A-Za-zÆØÅæøå0-9]+/)||[''])[0];
  const start=Math.max(0,pos-90),end=Math.min(x.text.length,pos+hit.length+110);
  const clean=s=>esc(s.replace(/\s+/g,' '));
  return '<p class="treff">…'+clean(x.text.slice(start,pos))
    +'<mark>'+esc(hit)+'</mark>'+clean(x.text.slice(pos+hit.length,end))+'…</p>';}
function filtered(){
  if(single)return D.filter(x=>x.slug===single).map(x=>({x,matched:null}));
  const q=$('q').value.trim();
  let base=q?search(q):D.map(x=>({x,matched:null}));
  const th=$('theme').value,yr=$('year').value,so=$('source').value,rl=$('rel').value;
  return base.filter(r=>(!th||(th==='__none'?!(r.x.themes||[]).length:(r.x.themes||[]).includes(th)))
    &&(!yr||r.x.date.startsWith(yr))&&(!so||r.x.source===so)&&(!rl||r.x.rel===rl));}
function render(){
  const f=filtered();
  $('count').textContent=single?'Viser én oppføring (fast lenke). Trykk Nullstill for hele arkivet.'
    :'Viser '+Math.min(shown,f.length)+' av '+f.length+' oppføringer';
  const th=$('theme').value;
  $('temanote').innerHTML=(th&&THEME_SLUG[th])?'<a href="/tema/'+THEME_SLUG[th]+'.html">Les om temaet '+esc(th)+' →</a>':'';
  $('list').innerHTML=f.slice(0,shown).map(r=>{const x=r.x;
    const fast=x.text?'/tekst/'+x.slug+'.html':'/#oppforing-'+x.slug;
    const fastAbs='https://atferdsviter.no'+fast;
    return `<article id="oppforing-${x.slug}"><div class="meta">${NYESTE.has(x)?'<span class="badge ny">Ny</span> ':''}${x.date}${x.text?' · '+x._min+' min lesetid':''}</div>`
    +`<h2>${x.text?'<a href="'+fast+'">'+esc(x.title)+'</a>':esc(x.title)}</h2>`
    +`<p><span class="badge">${esc(x.source)}${x.group?' · '+esc(x.group):''}</span><span class="badge">${esc(x.type)}</span><span class="badge">${esc(x.rel)}</span>${x.text?'<span class="badge">Hele teksten</span>':''}</p>`
    +(x.summary?`<p>${esc(x.summary)}</p>`:'')
    +excerpt(x,r.matched)
    +((x.themes||[]).length?`<p>${x.themes.map(t=>`<a class="badge" href="/tema/${THEME_SLUG[t]}.html" title="Tema-side">${esc(t)}</a>`).join('')}</p>`:'')
    +(x.text?`<details><summary>Les hele teksten</summary><div class="fulltekst">${esc(x.text)}</div></details>`
            :'<p class="kommer">Fulltekst kommer – foreløpig bare tittel, dato og lenke.</p>')
    +`<p>${x.text?'<a href="'+fast+'">Egen side med fast lenke →</a> · ':''}<a href="${x.link}" target="_blank" rel="noopener">Originalen på Facebook →</a></p>`
    +`<div class="deling"><button type="button" data-kopier="${fastAbs}">Kopier lenke</button>`
    +`<a href="https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(fastAbs)}" target="_blank" rel="noopener">Del på Facebook</a></div>`
    +`</article>`;}).join('');
  $('more').style.display=shown<f.length?'':'none';}
for(const id of ['q','theme','year','source','rel'])$(id).addEventListener('input',()=>{single=null;shown=100;render()});
$('reset').onclick=()=>{single=null;$('q').value='';$('theme').value='';$('year').value='';$('source').value='';$('rel').value='';shown=100;history.replaceState(null,'','/');render()};
$('more').onclick=()=>{shown+=200;render()};
const params=new URLSearchParams(location.search);
if(params.get('tema')&&themeCounts[params.get('tema')])$('theme').value=params.get('tema');
if(params.get('q'))$('q').value=params.get('q');
if(location.hash.startsWith('#oppforing-'))single=location.hash.slice('#oppforing-'.length);
render();
"""

if __name__ == "__main__":
    main()
