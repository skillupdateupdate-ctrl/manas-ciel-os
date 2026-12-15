const {JSDOM}=require('jsdom'),fs=require('node:fs'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/index.html','utf8');
function openPage(src){
const {window}=new JSDOM(src,{runScripts:'dangerously'});
const $=id=>window.document.getElementById(id);
return {window,$}
}
const {window,$}=openPage(html);
const input=(id,v)=>{$(id).value=v;$(id).dispatchEvent(new window.Event('input',{bubbles:true}))};
for(const s of [0.12,3,3.4,6.5,28,299.999]){
 input('duration',s);$('plan').click();assert(!$('review').hidden);
 const rows=[...$('edl').rows];assert(rows.length);
 assert(rows.at(-1).cells[0].textContent.endsWith(new Date(s*1000).toISOString().slice(14,23)));
}
input('lang','English');input('colors','Amber');input('cta','Follow');input('consent','yes');$('approve').click();
assert(!/Plan approved/.test($('status').textContent));input('consent','Proceed');$('approve').click();
assert.match($('status').textContent,/Plan approved/);input('colors','Red');assert.equal($('consent').value,'');
for(const id of ['brand','problem','before','after'])input(id,'PersonalInputXYZ');
$('pitch').click();assert.match($('pitchText').textContent,/PersonalInputXYZ/);
const offline=window.eval('clean');assert(!offline.includes('PersonalInputXYZ'));
const next=openPage(offline);next.$('duration').value=8;next.$('plan').click();assert.equal(next.$('edl').rows.length,3);
for(let n=0;n<101;n++)assert.equal(window.allocate(101,n).reduce((x,y)=>x+y,0),101);
console.log('EDL, approval reset, ledger, bilingual pitch and offline copy passed');
const privateText='నా క్యాప్షన్ · private';
$('edl').querySelector('textarea').value=privateText;
input('offlineLines','తెలుగు\nEnglish');
assert.match(window.quickSubtitles(),/00:00:04,000 --> 00:00:08,000/);
input('colors','Amber');input('consent','Proceed');$('approve').click();
const draft=JSON.parse(JSON.stringify(window.snapshot()));
assert(!JSON.stringify(draft).includes('Proceed'));
next.window.restore(draft);
assert.equal(next.$('edl').querySelector('textarea').value,privateText);
assert.equal(next.$('consent').value,'');
assert(!next.window.eval('clean').includes(privateText));
assert.throws(()=>next.window.restore({...draft,points:[Infinity]}));
assert.equal(next.$('edl').querySelector('textarea').value,privateText);
assert.equal(next.$('toolLang').options.length,5);
for(const opt of next.$('toolLang').options){
 next.$('toolLang').value=opt.value;next.window.localize();
 assert.equal(next.$('utility').options.length,10);
 for(let i=0;i<10;i++){
  next.$('utility').selectedIndex=i;next.window.mount();
  const box=next.$('toolBox'),form=box.querySelector('form');
  if(i===7)box.querySelector('textarea').value='తెలుగు భాష';
  if(i===8){const [a,b,c]=box.querySelectorAll('input');a.value='demo';b.value='safe';c.value='https://example.org/'}
  form.onsubmit({preventDefault(){}});
  const value=box.querySelector('pre').textContent;
  assert(value.length>0&&value!==next.window.eval('catalog[val("toolLang")][1][4]'),form.id+': '+value);
 }
}
console.log('Project roundtrip, rejection of corrupt data, subtitles and 50 localized tools passed');
