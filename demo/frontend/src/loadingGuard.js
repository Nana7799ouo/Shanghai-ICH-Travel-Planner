// Inlined into HTML: this must work even when the main JS cannot be downloaded.
(function(){
 var state='loading',timer;
 var english=false;
 try{english=localStorage.getItem('ent205_locale')==='en'}catch(e){}
 function render(){
  var panel=document.getElementById('page-load-status');
  if(!panel)return;
  panel.hidden=state==='ready';
  panel.className=state==='failed'?'load-status load-status-failed':'load-status';
  var failed=state==='failed',slow=state==='slow';
  var title=failed?(english?'This page could not be loaded':'页面未能加载'):(english?'Opening your journey…':'正在打开你的旅程…');
  var detail=failed?(english?'Check your connection, then reload. The page may have been updated.':'请检查网络后重新加载，页面也可能刚刚更新。'):(slow?(english?'Loading is taking longer than usual. You can wait or retry.':'加载比平时慢一些，你可以继续等待或重试。'):(english?'Please wait while the page loads.':'正在加载页面，请稍候。'));
  document.getElementById('page-load-title').textContent=title;
  document.getElementById('page-load-detail').textContent=detail;
  document.getElementById('page-load-actions').hidden=!(failed||slow);
  document.getElementById('page-load-retry').textContent=english?'Reload page':'重新加载';
  document.getElementById('page-load-home').textContent=english?'Back to home':'返回首页';
 }
 function fail(){clearTimeout(timer);state='failed';render()}
 window.__ent205Loading={ready:function(){if(state==='failed')return;clearTimeout(timer);state='ready';render()},fail:fail};
 window.addEventListener('DOMContentLoaded',render);
 window.addEventListener('vite:preloadError',function(event){event.preventDefault();fail()});
 window.addEventListener('error',function(event){
  var target=event.target;
  if(target&&((target.tagName==='SCRIPT'&&target.src&&target.src.indexOf(location.origin)===0)||(target.tagName==='LINK'&&target.rel==='stylesheet'&&target.href.indexOf(location.origin)===0)))fail();
  else if(state!=='ready'&&event.error)fail();
 },true);
 window.addEventListener('unhandledrejection',function(event){
  var message=String(event.reason&&event.reason.message||event.reason||'');
  if(/Failed to fetch dynamically imported module|Loading chunk|Importing a module script failed|Unable to preload CSS/i.test(message))fail();
 });
 document.addEventListener('click',function(event){if(event.target&&event.target.id==='page-load-retry')location.reload()});
 timer=setTimeout(function(){if(state==='loading'){state='slow';render()}},12000);
})();
