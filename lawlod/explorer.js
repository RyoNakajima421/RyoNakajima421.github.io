'use strict';
(()=>{
const records=[...document.querySelectorAll('.record')],search=document.querySelector('#search'),scope=document.querySelector('#scope'),session=document.querySelector('#session'),count=document.querySelector('#count'),message=document.querySelector('#message'),box=document.querySelector('#comparison'),section=document.querySelector('#compare-section'),empty=document.querySelector('#empty'),selected=new Set();
function norm(x){return x.normalize('NFKC').toLocaleLowerCase()}
function filter(){const words=norm(search.value).trim().split(/\s+/).filter(Boolean);let n=0;for(const r of records){r.hidden=!!((scope.value&&scope.value!==r.dataset.scope)||(session.value&&session.value!==r.dataset.session)||!words.every(w=>norm(r.dataset.search).includes(w)));if(!r.hidden)n++}count.textContent=n+'件（全'+records.length+'件）';empty.hidden=n!==0;message.textContent=selected.size+'件選択中（最大2件）'}
function invalidate(){section.hidden=true;box.replaceChildren()}
function setInitial(){const fragment=new URLSearchParams(location.hash.slice(1));const q=fragment.has('q')?fragment.get('q'):new URLSearchParams(location.search).get('q');if(q!==null){search.value=q;try{history.replaceState(null,'',location.pathname)}catch(e){}}}
search.addEventListener('input',filter);scope.addEventListener('change',filter);session.addEventListener('change',filter);document.querySelector('#search-button').addEventListener('click',filter);search.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();filter()}});
for(const r of records)r.querySelector('.pick').addEventListener('change',e=>{if(e.target.checked){if(selected.size>=2){e.target.checked=false;message.textContent='3件目は選択できません。先に1件解除してください。';return}selected.add(r.dataset.id)}else selected.delete(r.dataset.id);invalidate();filter()});
document.querySelector('#reset').addEventListener('click',()=>{search.value='';scope.value='';session.value='';selected.clear();for(const r of records)r.querySelector('.pick').checked=false;invalidate();filter();search.focus()});
document.querySelector('#compare').addEventListener('click',()=>{if(selected.size!==2){message.textContent='比較する2件を選択してください。';return}box.replaceChildren();for(const i of selected){const r=records.find(r=>r.dataset.id===i),a=document.createElement('article');a.append(r.querySelector('.record-content').cloneNode(true));box.append(a)}section.hidden=false;document.querySelector('#comparison-title').focus();message.textContent='2件を比較表示しました。'});
document.querySelector('#close-compare').addEventListener('click',()=>{invalidate();document.querySelector('#compare').focus()});
setInitial();filter();
})();
