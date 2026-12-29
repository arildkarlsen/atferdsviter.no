(function(){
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
