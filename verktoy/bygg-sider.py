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


MANEDER = ["jan.", "feb.", "mars", "apr.", "mai", "juni", "juli",
           "aug.", "sep.", "okt.", "nov.", "des."]


def norsk_dato(iso):
    """2026-12-31 -> 31. des. 2026 (bare visning; dataene er ISO)."""
    try:
        a, m, d = iso.split("-")
        return f"{int(d)}. {MANEDER[int(m) - 1]} {a}"
    except Exception:
        return iso or ""


def utdrag(entry, maxlen=180):
    src = (entry.get("poeng") or entry.get("summary") or entry.get("text") or "").replace("\n", " ")
    src = re.sub(r"\s+", " ", src).strip()
    if len(src) <= maxlen:
        return src
    return src[:maxlen].rsplit(" ", 1)[0] + "…"


def fjern_mention(s):
    """Facebook-mention-markup @[id:2048:Navn] (også @[id:Navn]) vises
    som bare navnet. Navn kan inneholde escapet kolon (\\:)."""
    if not isinstance(s, str):
        return s
    s = re.sub(r"@\[\d+(?::\d+)?:((?:\\.|[^\]])+)\]",
               lambda m: m.group(1).replace("\\:", ":").replace("\\]", "]"),
               s)
    # Avkuttede titler kan slutte midt i markupen, uten lukkende ]:
    # «… om @[100000791566812:2048:Burr…» -> «… om Burr…», og
    # «… @[100003340044599:2048…» -> «… …» (bare avkuttingen står igjen).
    s = re.sub(r"@\[\d+(?::\d+)?:([^\]\s…\d][^\]]*?)…(?=\s*$)",
               lambda m: m.group(1).replace("\\:", ":") + "…", s)
    s = re.sub(r"@\[\d+(?::\d*)?:?…(?=\s*$)", "…", s)
    return s


def _rydd_tekst(s):
    s = fjern_mention(s or "")
    return re.sub(r"\s+", " ", s.replace("**", "")).strip()


def _kutt(s, maxlen):
    if len(s) <= maxlen:
        return s
    k = s[:maxlen]
    i = k.rfind(" ")
    return (k[:i] if i > 40 else k) + "…"


def sammendrag(entry):
    """Samme logikk som sammendrag() i arkiv-JS-en (arkivkortene).
    Poengsammendrag (data/poengsammendrag.json) går foran alt annet."""
    if (entry.get("poeng") or "").strip():
        return _rydd_tekst(entry["poeng"])
    if (entry.get("summary") or "").strip():
        return _rydd_tekst(entry["summary"])
    if not entry.get("text"):
        return ""
    tekst = _rydd_tekst(entry["text"])
    tittel = _rydd_tekst(entry.get("title", ""))
    avkortet = tittel.endswith("…")
    tittel_ren = tittel.rstrip("…").strip()
    if tittel_ren and tekst.lower().startswith(tittel_ren.lower()):
        rest = tekst[len(tittel_ren):].strip()
        if avkortet:
            i = rest.find(" ")
            rest = rest[i + 1:] if i >= 0 else ""
            if len(rest) >= 80:
                return "… " + _kutt(rest, 260)
        elif len(rest) >= 80:
            return _kutt(re.sub(r"^[.,;:!?]\s*", "", rest), 260)
        if len(tekst) <= len(tittel_ren) + 2:
            return ""
        return _kutt(tekst, 260)
    return _kutt(tekst, 260)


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
.controls{display:grid;grid-template-columns:1fr 1fr 1fr 1fr auto;gap:8px;margin:10px 0}
.sok{margin:14px 0 10px}
.sok input{width:100%;box-sizing:border-box}
.knapper{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 6px}
.knapper a,.knapper button{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:999px;padding:8px 16px;font-size:16px;text-decoration:none;cursor:pointer;display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box}
.knapper button[aria-expanded=true]{background:var(--badge);font-weight:700}
#temapanel{margin:4px 0 8px}
.omarkivet{margin-top:28px}
.omarkivet>summary{font-size:14px;color:var(--muted);font-weight:400}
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
button.lik[aria-pressed=true]{background:var(--accent);color:var(--bg);font-weight:700;border-color:var(--accent)}
.toppti{list-style:none;padding:0;counter-reset:tt}
.toppti li{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:8px 0;font-size:18px}
.toppti .plass{color:var(--accent);font-weight:800;margin-right:8px}
.toppti p{margin:6px 0 2px;font-size:16px;color:var(--muted)}
.sammendrag-etikett{color:var(--accent);font-size:14px;text-transform:uppercase;letter-spacing:.04em}
.toppti .leshele{margin:8px 0 2px;font-size:16px}
.lyd{margin:12px 0}
.lyd .lyd-merking{font-size:14px;text-transform:uppercase;letter-spacing:.04em;color:var(--accent);font-weight:700;margin:0 0 6px}
.lyd audio{width:100%;max-width:480px;display:block}
.temaliste-oppforinger button.lik{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:999px;padding:2px 12px;font-size:14px;cursor:pointer;margin-left:8px}
.temaliste-oppforinger button.lik[aria-pressed=true]{background:var(--accent);color:var(--bg);font-weight:700}
.tekstbody{font-size:19px;line-height:1.75}
.ingress{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 18px}
.temaliste-oppforinger{list-style:none;padding:0}
.temaliste-oppforinger li{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin:8px 0}
footer{color:var(--muted);font-size:15px;margin-top:40px}
a,.fulltekst,.tekstbody,.treff,.ingress,article h2,.temaliste-oppforinger li{overflow-wrap:anywhere}
.controls>*{min-width:0}
.controls input,.controls select{width:100%;box-sizing:border-box}
@media(max-width:700px){
main{display:flex;flex-direction:column;padding:16px 14px 48px}
.topbar{order:0}.sok{order:1}.knapper{order:2}#temapanel{order:3}#filterpanel{order:4}
#temanote{order:5}#list{order:6}#more{order:7}.omarkivet{order:8}footer{order:9}
.controls{grid-template-columns:1fr 1fr;margin:10px 0 4px}
.controls #reset{grid-column:1/-1}
h1{font-size:26px}body{font-size:17px}.tekstbody{font-size:18px}
#temanote:empty{display:none}
a.badge,.themebtn{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;padding:8px 12px}
.deling a,.deling button{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;padding:8px 16px}
article{padding:14px}
article h2{font-size:20px}
}
"""

FELLES_JS = """(function(){
var root=document.documentElement;
var mq=window.matchMedia?matchMedia('(prefers-color-scheme: dark)'):null;
function setTheme(){root.setAttribute('data-theme',mq&&mq.matches?'dark':'light');}
setTheme();if(mq&&mq.addEventListener)mq.addEventListener('change',setTheme);
document.addEventListener('click',function(e){
 var k=e.target.closest('[data-kopier]');if(k){var url=k.getAttribute('data-kopier');
  if(navigator.clipboard){navigator.clipboard.writeText(url).then(function(){k.textContent='Lenke kopiert ✓';setTimeout(function(){k.textContent='Kopier lenke'},2000)});}}
 var d=e.target.closest('[data-del]');if(d&&navigator.share){e.preventDefault();
  navigator.share({title:document.title,url:d.getAttribute('data-del')}).catch(function(){});}
 var l=e.target.closest('[data-lik]');if(l)likKlikk(l);
});
/* ---- Leserrangering: skjult poengsum, ingen tall vises ---- */
var LIK_URL='https://kcxlssbzzcjctidpuhid.supabase.co', LIK_ANON='eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImtjeGxzc2J6emNqY3RpZHB1aGlkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTg5MDIxMzIsImV4cCI6MjExNDQ3ODEzMn0.bHQ_BEMrV-2-cYqUccNdy6sqJd96gvhsR-MS0BM_kr8';
function velgerId(){var v=null;try{v=localStorage.getItem('atferdsviter-velger')}catch(e){}
 if(!v){v=(crypto.randomUUID?crypto.randomUUID():'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g,function(c){var r=Math.random()*16|0;return (c=='x'?r:(r&0x3|0x8)).toString(16)}));
  try{localStorage.setItem('atferdsviter-velger',v)}catch(e){}}return v;}
function liktSett(){try{return new Set(JSON.parse(localStorage.getItem('atferdsviter-likt')||'[]'))}catch(e){return new Set()}}
function lagreLikt(sett){try{localStorage.setItem('atferdsviter-likt',JSON.stringify([...sett]))}catch(e){}}
function likTilstand(b,pa){b.setAttribute('aria-pressed',pa?'true':'false');b.textContent=pa?'👍 Likt':'👍 Lik';}
window.__likInit=function(){var sett=liktSett();
 document.querySelectorAll('[data-lik]').forEach(function(b){
  if(!LIK_URL){b.style.display='none';return;}
  likTilstand(b,sett.has(b.getAttribute('data-lik')));});};
function likKlikk(b){if(!LIK_URL||b.disabled)return;
 var slug=b.getAttribute('data-lik'),sett=liktSett(),varPa=sett.has(slug);
 likTilstand(b,!varPa);b.disabled=true;
 fetch(LIK_URL+'/rest/v1/rpc/stemme',{method:'POST',
  headers:{'Content-Type':'application/json','apikey':LIK_ANON,'Authorization':'Bearer '+LIK_ANON},
  body:JSON.stringify({p_slug:slug,p_velger:velgerId()})})
 .then(function(r){if(!r.ok)throw new Error(r.status);return r.json();})
 .then(function(pa){if(pa)sett.add(slug);else sett.delete(slug);lagreLikt(sett);likTilstand(b,!!pa);})
 .catch(function(){likTilstand(b,varPa);})
 .finally(function(){b.disabled=false;});}
/* ---- Lydopptak: lagret base64 i repoet (connectoren pusher bare
   UTF-8-tekst), dekodes til Blob i nettleseren ved avspilling ---- */
window.__lydInit=function(){
 function mediaSession(a){
  if(!('mediaSession' in navigator))return;
  try{navigator.mediaSession.metadata=new MediaMetadata({
   title:a.getAttribute('data-lyd-tittel')||document.title,
   artist:a.getAttribute('data-lyd-artist')||'Arild Karlsen',album:'Atferdsviter'});}catch(e){}
  function handler(navn,fn){try{navigator.mediaSession.setActionHandler(navn,fn);}catch(e){}}
  handler('play',function(){a.play();});
  handler('pause',function(){a.pause();});
  handler('seekbackward',function(d){a.currentTime=Math.max(0,a.currentTime-((d&&d.seekOffset)||10));});
  handler('seekforward',function(d){a.currentTime=Math.min(a.duration||Infinity,a.currentTime+((d&&d.seekOffset)||10));});
  handler('seekto',function(d){if(d&&d.seekTime!=null)a.currentTime=d.seekTime;});
  function posisjon(){try{if(a.duration&&isFinite(a.duration))
   navigator.mediaSession.setPositionState({duration:a.duration,
    playbackRate:a.playbackRate||1,position:a.currentTime});}catch(e){}}
  a.addEventListener('loadedmetadata',posisjon);
  a.addEventListener('timeupdate',posisjon);
  a.addEventListener('play',function(){try{navigator.mediaSession.playbackState='playing';}catch(e){}posisjon();});
  a.addEventListener('pause',function(){try{navigator.mediaSession.playbackState='paused';}catch(e){}posisjon();});
 }
 document.querySelectorAll('audio[data-lyd]').forEach(function(a){
  if(a.dataset.lydKlar)return;a.dataset.lydKlar='1';mediaSession(a);
  var lastet=false;
  function last(){if(lastet)return;lastet=true;
   fetch(a.getAttribute('data-lyd')).then(function(r){return r.text()})
   .then(function(b64){var bin=atob(b64.replace(/\\s/g,''));
    var bytes=new Uint8Array(bin.length);
    for(var i=0;i<bin.length;i++)bytes[i]=bin.charCodeAt(i);
    a.src=URL.createObjectURL(new Blob([bytes],{type:a.getAttribute('data-lyd-format')||'audio/mpeg'}));
    a.play().catch(function(){});})
   .catch(function(){lastet=false;});}
  a.addEventListener('play',function(e){if(!a.src){e.preventDefault();last();}});
  a.addEventListener('click',function(){if(!a.src)last();});
 });};
function lastToppTi(){var el=document.getElementById('toppti');if(!el)return;
 if(!LIK_URL){el.innerHTML='<li>Listen er ikke klar ennå.</li>';return;}
 fetch(LIK_URL+'/rest/v1/rpc/topp_ti',{method:'POST',
  headers:{'Content-Type':'application/json','apikey':LIK_ANON,'Authorization':'Bearer '+LIK_ANON},
  body:'{}'})
 .then(function(r){if(!r.ok)throw new Error(r.status);return r.json();})
 .then(function(rader){var t=window.__TITLER||{};
  var html=rader.filter(function(r){return t[r.slug]}).map(function(r,i){
   var sm=t[r.slug][2]||'';var lyd=t[r.slug][3]||null;
   return '<li><span class="plass">'+(i+1)+'.</span><a href="/tekst/'+r.slug+'.html">'
    +t[r.slug][0].replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</a> '
    +'<span class="meta">'+t[r.slug][1]+'</span>'
    +(sm?'<p><strong class="sammendrag-etikett">Sammendrag:</strong> '+sm.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</p>':'')
    +(lyd?'<div class="lyd"><p class="lyd-merking">'+(lyd.merking||'Lytt til teksten')+'</p><audio controls preload="none" data-lyd="'+lyd.fil+'" data-lyd-format="'+(lyd.format||'audio/mpeg')+'" data-lyd-tittel="'+t[r.slug][0].replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;')+'" data-lyd-artist="'+(lyd.artist||'Arild Karlsen').replace(/"/g,'&quot;')+'"></audio></div>':'')
    +'<p class="leshele"><a href="/tekst/'+r.slug+'.html">Les hele teksten →</a></p>'
    +'</li>';}).join('');
  el.innerHTML=html||'<li>Ingen tekster ennå.</li>';window.__lydInit();})
 .catch(function(){el.innerHTML='<li>Listen kunne ikke lastes.</li>';});}
document.addEventListener('DOMContentLoaded',function(){window.__likInit();window.__lydInit();lastToppTi();});
})();
"""

HEAD_TEMA_SCRIPT = """<script>(function(){try{if(matchMedia('(prefers-color-scheme: dark)').matches)document.documentElement.setAttribute('data-theme','dark')}catch(e){}})();</script>"""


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


def deling(url, title, slug=None):
    lik = (f'<button type="button" class="lik" data-lik="{esc(slug)}" '
           f'aria-pressed="false">👍 Lik</button>') if slug else ""
    return f"""<div class="deling">
<button type="button" data-kopier="{esc(url)}">Kopier lenke</button>{lik}</div>"""


def lyd_spiller(info, tittel=""):
    if not info:
        return ""
    return (f'\n<div class="lyd"><p class="lyd-merking">'
            f'{esc(info.get("merking") or "Lytt til teksten")}</p>'
            f'<audio controls preload="none" data-lyd="{esc(info["fil"])}" '
            f'data-lyd-format="{esc(info.get("format") or "audio/mpeg")}" '
            f'data-lyd-tittel="{esc(tittel)}" '
            f'data-lyd-artist="{esc(info.get("artist") or "Arild Karlsen")}"></audio></div>')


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

    # Facebook-mention-markup (@[id:2048:Navn]) skal aldri vises:
    # rens alle viste tekstfelt før noe bygges, så arkivdata, kort,
    # tekstsider, tema-sider og beste-listen alle får bare navnet.
    for d in D:
        for felt in ("title", "summary", "text", "tema"):
            if isinstance(d.get(felt), str):
                d[felt] = fjern_mention(d[felt])
        for b in d.get("images") or []:
            if isinstance(b, dict):
                for felt in ("media_summary", "media_ocr", "header_text", "alt"):
                    if isinstance(b.get(felt), str):
                        b[felt] = fjern_mention(b[felt])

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

    # Poengsammendrag: håndskrevne oppsummeringer av viktigste poeng,
    # slug -> tekst i data/poengsammendrag.json (utvides etter hvert).
    poeng_fil = out / "data" / "poengsammendrag.json"
    poeng = {}
    if poeng_fil.exists():
        poeng = json.loads(poeng_fil.read_text(encoding="utf-8"))
    for d in D:
        if poeng.get(d["slug"]):
            d["poeng"] = fjern_mention(poeng[d["slug"]])
        else:
            d.pop("poeng", None)

    # Lydopptak: slug -> {fil, format, merking, artist} i data/lyd.json.
    # Selve lydfilen ligger base64-kodet som tekst i lyd/ (GitHub-
    # connectoren pusher bare UTF-8); spilleren i felles.js dekoder.
    lyd_fil = out / "data" / "lyd.json"
    lyd = {}
    if lyd_fil.exists():
        lyd = json.loads(lyd_fil.read_text(encoding="utf-8"))
    for d in D:
        d.pop("lyd", None)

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
                f'<li><span class="meta">{norsk_dato(x["date"])}</span> '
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
<div class="topbar"><nav><a href="/">← Arkivet</a></nav></div>
<article>
<div class="meta">{norsk_dato(d['date'])} · {lesetid(d['text'])} min lesetid</div>
<h1>{esc(d['title'])}</h1>{lyd_spiller(lyd.get(d['slug']), d['title'])}
{('<div class="ingress"><strong>Om teksten:</strong> ' + esc(d.get('poeng') or d['summary']) + '</div>') if (d.get('poeng') or d.get('summary')) else ''}
{bilde_note(d)}
<div class="tekstbody">
{paragraphs(d['text'])}
</div>
{('<p>' + tema_badges + '</p>') if tema_badges else ''}
<p><a href="{esc(d['link'])}" target="_blank" rel="noopener">Originalen på Facebook →</a></p>
{deling(url, d['title'], d['slug'])}
</article>
{related_html}
<footer>Tekst av {AUTHOR}, først publisert på Facebook {norsk_dato(d['date'])}. <a href="/">Tilbake til arkivet</a></footer>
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
                badge = f'<span class="meta">· {lesetid(d["text"])} min lesetid</span>'
            else:
                link = f"/#oppforing-{d['slug']}"
                badge = '<span class="badge">Fulltekst kommer</span>'
            lik = (f'<button type="button" class="lik" data-lik="{esc(d["slug"])}" '
                   f'aria-pressed="false">👍 Lik</button>') if d.get("text") else ""
            items.append(f'<li><span class="meta">{norsk_dato(d["date"])}</span> '
                         f'<a href="{link}">{esc(d["title"])}</a> {badge}{lik}</li>')
        page = head(f"{t} – Arild Karlsens tekster – Atferdsviter", desc, url)
        page += f"""<body><main>
<div class="topbar"><nav><a href="/">← Arkivet</a></nav></div>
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
<div class="topbar"><h1>Atferdsviter</h1></div>
<div class="sok"><input id="q" aria-label="Søk i tittel, tema, oppsummering eller hele teksten" placeholder="Søk i arkivet …"></div>
<div class="knapper"><a href="/topp-ti.html">De beste tekstene</a><button type="button" id="temaknapp" aria-expanded="false" aria-controls="temapanel">Temaer</button><button type="button" id="filterknapp" aria-expanded="false" aria-controls="filterpanel">Filtrer</button></div>
<div id="temapanel" hidden><div class="temaliste">{tema_links}</div></div>
<div id="filterpanel" hidden><div class="controls"><select id="theme" aria-label="Tema"><option value="">Alle temaer</option></select><select id="year" aria-label="År"><option value="">Alle år</option></select><select id="source" aria-label="Kilde"><option value="">Profil og grupper</option><option>Profil</option><option>Gruppe</option></select><select id="rel" aria-label="Relevans"><option value="">All relevans</option><option>kjerne</option><option>grensetilfelle</option><option>uklar</option></select><button type="button" id="reset">Nullstill</button></div></div>
<p class="note" id="temanote"></p>
<section id="list"></section><button type="button" id="more">Vis flere</button>
<details class="omarkivet"><summary>Arild Karlsens tekster 2010–2026 · Om arkivet</summary><p class="sub">{AUTHOR}s atferdsanalytiske tekster fra Facebook, 2010–2026: {len(D)} oppføringer, {len(full)} med hele teksten, {sum(1 for d in D if d["source"]=="Profil")} fra profilen og {sum(1 for d in D if d["source"]!="Profil")} fra grupper. Der hele teksten er hentet, kan den leses her; lenken til originalen på Facebook står alltid ved. Oppføringer uten hele teksten har foreløpig bare tittel, dato og lenke. Nye innlegg legges til hver dag. Temaene er satt med nøkkelordmatching; en oppføring kan ha flere temaer.</p></details>
<footer>Tekster av {AUTHOR}.</footer>
</main>
{arkivdata_scripts}
<script>const D={arkivdata_expr};
const THEME_SLUG={json.dumps(theme_slug, ensure_ascii=False)};
{ARKIV_JS}
</script></body></html>"""
    (out / "index.html").write_text(index, encoding="utf-8")

    # ---- De beste tekstene (skjult rangering; ingen tall i HTML) ----
    titler = {d["slug"]: [d["title"][:110], norsk_dato(d["date"]),
                          sammendrag(d), lyd.get(d["slug"])] for d in full}
    tt_url = f"{BASE}/topp-ti.html"
    tt = head("De beste tekstene – Atferdsviter", "De beste tekstene fra arkivet.", tt_url)
    tt += f"""<body><main>
<div class="topbar"><nav><a href="/">← Arkivet</a></nav></div>
<h1>De beste tekstene</h1>
<ol class="toppti" id="toppti"><li>Laster …</li></ol>
<footer><a href="/">Tilbake til arkivet</a></footer>
</main>
<script>window.__TITLER={json.dumps(titler, ensure_ascii=False)};</script>
</body></html>"""
    (out / "topp-ti.html").write_text(tt, encoding="utf-8")

    # ---- Sitemap + robots ----
    urls = [(BASE + "/", max(d["date"] for d in D)), (f"{BASE}/topp-ti.html", max(d["date"] for d in D))]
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
for(const [knapp,panel] of [['temaknapp','temapanel'],['filterknapp','filterpanel']]){
  const b=document.getElementById(knapp),p=document.getElementById(panel);
  if(b&&p)b.onclick=()=>{const apne=p.hidden;p.hidden=!apne;b.setAttribute('aria-expanded',apne?'true':'false');};}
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
const MANEDER=['jan.','feb.','mars','apr.','mai','juni','juli','aug.','sep.','okt.','nov.','des.'];
function ndato(iso){const p=(iso||'').split('-');return p.length===3?parseInt(p[2],10)+'. '+MANEDER[parseInt(p[1],10)-1]+' '+p[0]:iso}
function ryddTekst(s){return (s||'').replace(/@\[\d+(?::\d+)?:((?:\\.|[^\]])+)\]/g,(m,n)=>n.replace(/\\:/g,':').replace(/\\\]/g,']')).replace(/\*\*/g,'').replace(/\s+/g,' ').trim();}
function kutt(s,max){if(s.length<=max)return s;const k=s.slice(0,max);const i=k.lastIndexOf(' ');return (i>40?k.slice(0,i):k)+'…';}
function sammendrag(x){
  if(x.poeng&&x.poeng.trim())return ryddTekst(x.poeng);
  if(x.summary&&x.summary.trim())return ryddTekst(x.summary);
  if(!x.text)return '';
  const tekst=ryddTekst(x.text),tittel=ryddTekst(x.title);
  const avkortet=/…$/.test(tittel);
  const tittelRen=tittel.replace(/…$/,'').trim();
  if(tittelRen&&tekst.toLowerCase().startsWith(tittelRen.toLowerCase())){
    let rest=tekst.slice(tittelRen.length).trim();
    if(avkortet){
      const i=rest.indexOf(' ');rest=i>=0?rest.slice(i+1):'';
      if(rest.length>=80)return '… '+kutt(rest,260);
    }else if(rest.length>=80){
      return kutt(rest.replace(/^[.,;:!?]\s*/,''),260);
    }
    if(tekst.length<=tittelRen.length+2)return '';
    return kutt(tekst,260);
  }
  return kutt(tekst,260);
}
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
  if(single)$('temanote').innerHTML='Viser én oppføring. <a href="/">Vis hele arkivet</a>';
  const th=$('theme').value;
  if(!single)$('temanote').innerHTML=(th&&THEME_SLUG[th])?'<a href="/tema/'+THEME_SLUG[th]+'.html">Les om temaet '+esc(th)+' →</a>':'';
  $('list').innerHTML=f.slice(0,shown).map(r=>{const x=r.x;const sm=sammendrag(x);
    const fast=x.text?'/tekst/'+x.slug+'.html':'/#oppforing-'+x.slug;
    const fastAbs='https://atferdsviter.no'+fast;
    return `<article id="oppforing-${x.slug}"><div class="meta">${NYESTE.has(x)?'<span class="badge ny">Ny</span> ':''}${ndato(x.date)}${x.text?' · '+x._min+' min lesetid':''}</div>`
    +`<h2>${x.text?'<a href="'+fast+'">'+esc(x.title)+'</a>':esc(x.title)}</h2>`
    +(sm?`<p><strong class="sammendrag-etikett">Sammendrag:</strong> ${esc(sm)}</p>`:'')
    +excerpt(x,r.matched)
    +(x.text?`<details><summary>Les hele teksten</summary><div class="fulltekst">${esc(x.text)}</div></details>`
            :'<p class="kommer">Fulltekst kommer – foreløpig bare tittel, dato og lenke.</p>')
    +((x.themes||[]).length?`<p>${x.themes.map(t=>`<a class="badge" href="/tema/${THEME_SLUG[t]}.html" title="Tema-side">${esc(t)}</a>`).join('')}</p>`:'')
    +`<p><a href="${x.link}" target="_blank" rel="noopener">Originalen på Facebook →</a></p>`
    +`<div class="deling"><button type="button" data-kopier="${fastAbs}">Kopier lenke</button>${x.text?'<button type="button" class="lik" data-lik="'+x.slug+'" aria-pressed="false">👍 Lik</button>':''}</div>`
    +`</article>`;}).join('');
  $('more').style.display=shown<f.length?'':'none';
  if(window.__likInit)window.__likInit();}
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
