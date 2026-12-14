'use strict';
(()=>{
 const records=[...document.querySelectorAll('.record')], search=document.querySelector('#search'), scope=document.querySelector('#scope'), count=document.querySelector('#count'), message=document.querySelector('#message'), box=document.querySelector('#comparison'), section=document.querySelector('#compare-section');
 const selected=new Set();
 function filter(){
  const words=search.value.normalize('NFKC').toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  let n=0;
  for(const r of records){const s=r.dataset.search.normalize('NFKC').toLocaleLowerCase();r.hidden=(!(!scope.value||scope.value===r.dataset.scope)||!words.every(w=>s.includes(w)));if(!r.hidden)n++}
  count.textContent=n+'件（全95件）';message.textContent=selected.size+'件選択中（最大2件）';
 }
 function invalidate(){section.hidden=true;box.replaceChildren()}
 search.addEventListener('input',filter);scope.addEventListener('change',filter);
 for(const r of records)r.querySelector('.pick').addEventListener('change',e=>{
  if(e.target.checked){if(selected.size>=2){e.target.checked=false;message.textContent='3件目を選択できません。先に1件解除してください。';return}selected.add(r.dataset.id)}else selected.delete(r.dataset.id);
  invalidate();filter();
 });
 document.querySelector('#reset').addEventListener('click',()=>{search.value='';scope.value='';selected.clear();for(const r of records)r.querySelector('.pick').checked=false;invalidate();filter();search.focus()});
 document.querySelector('#compare').addEventListener('click',()=>{
  if(selected.size!==2){message.textContent='比較する2件を選択してください。';return}
  box.replaceChildren();for(const i of selected){const r=records.find(r=>r.dataset.id===i),a=document.createElement('article');a.append(r.querySelector('.record-content').cloneNode(true));box.append(a)}
  section.hidden=false;section.scrollIntoView({block:'start'});message.textContent='2件を比較表示しました。';
 });
 filter();
})();