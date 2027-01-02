(function(){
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
   .then(function(b64){var bin=atob(b64.replace(/\s/g,''));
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
