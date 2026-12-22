"""Offline integration tests for the two static Creator Studio pages."""
import html
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1] / "creator_studio"
STUDIO = (ROOT / "sixfold.html").read_text("utf-8")
EDITOR = (ROOT / "index.html").read_text("utf-8")


def test_studio_zip_and_timeline(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node 18+ needed for local browser primitives")
    core = STUDIO.split("<script>", 1)[1].split("// Decorative artwork", 1)[0]
    beats = EDITOR[EDITOR.index("function beats"):EDITOR.index("$('plan').onclick")]
    logic = tmp_path / "logic.cjs"
    logic.write_text(core + "\n" + beats + r"""

const verify=(ok,n)=>{if(!ok)throw Error(n)};
let min=999,max=0;
for(let i=0;i<stories.length;i++){
 for(const edition of ['en','te']){
  let p=project(i,edition),b=build(p);verify(b.valid && b.n===10 && b.end===34500 && b.rows.every(r=>r.visual),'Invalid template '+i+edition);
  const f=files(p,b,'9:16');verify(Object.keys(f).length===7,'pack');
  let ed=JSON.parse(f['06-MANAS.json']);verify(ed.edits.length===b.rows.length*4 && ed.fields.duration==='34.5','manas fields');
  verify(!Object.keys(ed).includes('approval') && ed.notes.length===0 && ed.amounts.every(a=>a==='0'),'not private');
  verify(subtitles(b).includes('00:00:31,000 --> 00:00:34,500') && subtitles(b).includes(b.rows[9].line),'timing');
  verify(!f['READ-ME.txt'].includes('\\n'),'readme');
  max=Math.max(max,Math.max(...linesOf(p).map(x=>x.length)));
  min=Math.min(min,Math.min(...linesOf(p).map(x=>x.length)));
 }
}
for(let n=1;n<=85;n++){
 const p=project(-1);p.en.title='Test';p.en.lines=Array(n).fill('ఆకులు').join('\n');let b=build(p);const cuts=beats(b.end,[]);
 verify(b.valid&&cuts.length===n&&cuts.every(([a,z],i)=>b.rows[i].start===a&&b.rows[i].end===z),'planner timing mismatch '+n);
 p.en.lines='<invalid>';verify(!build(p).valid,'unsafe markup');
 p.en.lines=Array(86).fill('test').join('\n');verify(!build(p).valid,'too many lines');
}
const w=workDefaults(),q=quote(w,false);verify(q.net===29900&&q.txt.includes('299.00'),'pilot estimate');
verify(quote({...w,fee:'400.25',cost:'1.99',qty:'2'},true).net===79851,'paise');
verify(quote({...w,fee:'-1'},true)===null&&quote({...w,hours:'0'},false)===null,'invalid inputs');
verify(calendar({...w,start:'2028-02-10',posts:'30'}).at(-1)==='2028-03-10','leap schedule');
verify(calendar({...w,start:'2028-02-31'}).length===0,'bad date');
verify(results({...w,watch:'3.5',views:'210',paid:'650',spent:'50'}).time===60,'watch');
verify(results({...w,watch:'3.5',views:'210',paid:'650',spent:'50'}).net===60000,'profit');
verify(results(w).per===null,'divisor');
let session=fresh();session.notes.push({name:'evidence',body:'mobile viewport'}, {name:'నీరు',body:'నీరు వర్షం'});
verify(matchNotes('నీరు',session.notes)[0].i===1,'telugu');verify(!modelPrompt(session.current,'నీరు',session.notes).includes('viewport'),'no spurious references');
verify(!modelPrompt(session.current,'Sun',session.notes).includes('mobile'),'no-match');
verify(JSON.stringify(verifyState(JSON.parse(JSON.stringify(session))))===JSON.stringify(session),'backup');
let rejected=false;try{verifyState({...session,history:[{at:'bad'}]})}catch{rejected=true}verify(rejected,'corrupt');
verify(library.every(l=>/^https:\/\//.test(l[2])),'links');


const sample=project(2,'te');
const out=zip(files(sample,build(sample),'9:16'));
out.arrayBuffer().then(b=>require('node:fs').writeFileSync('draft.zip',new Uint8Array(b)));
""", encoding="utf-8")
    subprocess.run([node, str(logic)], cwd=tmp_path, check=True, timeout=30)
    with ZipFile(tmp_path / "draft.zip") as z:
        assert z.testzip() is None and len(z.infolist()) == 7
        assert "ఎనామెల్" in z.read("02-captions.srt").decode("utf-8")
        assert json.loads(z.read("06-MANAS.json"))["fields"]["duration"] == "34.5"


def test_offline_pages(tmp_path):
    """Launch a fresh local profile. Subframes set real CSS widths below browser minima."""
    chrome = next((p for n in ("google-chrome", "chromium", "chromium-browser")
                   if (p := shutil.which(n))), None)
    if not chrome:
        pytest.skip("Desktop Chromium needed")
    runner = tmp_path / "runner.html"
    runner.write_text('<!doctype html><html><head><meta charset="utf-8"></head><body>'
                      + '<iframe id="studio" srcdoc="' + html.escape(STUDIO) + '"></iframe>'
                      + '<iframe id="editor" srcdoc="' + html.escape(EDITOR) + '"></iframe>'
                      + r"""
<output id="out">starting</output>
<script>
window.onload=()=>{
 const out=document.getElementById('out'),ok=(v,l)=>{if(!v)throw Error(l)};
 try{
 const frame=document.getElementById('studio'),w=frame.contentWindow,d=w.document,editor=document.getElementById('editor').contentWindow;
 const get=id=>d.getElementById(id),change=(id,val)=>{get(id).value=val;get(id).dispatchEvent(new w.Event('input',{bubbles:true}))};
 const fit=what=>ok(d.documentElement.scrollWidth<=d.documentElement.clientWidth+1,'overflow '+what+' '+d.documentElement.scrollWidth+'>'+d.documentElement.clientWidth);
 ok(get('heroTitle').textContent==='The last sunrise','initial render');
 ok(get('gates').children.length===6,'check navigation');
 get('gates').children[3].click();ok(get('rights').open,'source button');
 const libraryCards=[...d.querySelectorAll('#toolsList article')];
 ok(libraryCards.filter(card=>!card.querySelector('#mayankTool')).length===36,'original tool library');
 ok(libraryCards.filter(card=>card.querySelector('#mayankTool')).length===1,'Mayankshah reference');
 const videoURL='https://www.youtube.com/watch?v=HKQzWF_iY48';
 w.nav('tools');change('toolSearch','HKQzWF_iY48');
 ok(get('toolsList').children.length===1 && get('toolsList').querySelector('a').href===videoURL,'video search');
 get('mayankTool').click();ok(!get('notes').hidden && get('mayankOpen').href===videoURL,'video notes');
 change('mayankTime','1:67');change('mayankNote','పరిశీలన');get('mayankSave').click();
 ok(get('mayankJump').hidden,'reject invalid timestamp');
 change('mayankTime','1:23');get('mayankSave').click();
 ok(get('mayankJump').href===videoURL+'&t=83s','revisit timestamp');
 get('mayankBrief').click();
 ok(get('prompt').textContent.includes('పరిశీలన') && get('prompt').textContent.includes('Unverified YouTube headline'),'video brief uses notes and labels the claim');
 change('toolSearch','');w.nav('story');
 for(const edition of ['en','te']){
   if(edition==='te')get('language').click();
   for(const size of [320,390,1280]){
    frame.width=size;frame.height=844;
    for(const tab of d.querySelectorAll('[data-page]')){
      tab.click();fit(tab.dataset.page+edition+size);
      ok(!get(tab.dataset.page).hidden,'nav '+tab.dataset.page);
    }
    w.nav('story');get('choose').click();ok(get('choices').children.length===9,'choices');get('close').click();
    get('cue').click();fit('timeline');get('shots').open=false;
    const cards=[...get('gates').children].map(n=>n.getBoundingClientRect());
    for(const [i,a] of cards.entries())for(const b of cards.slice(i+1)){
     ok(Math.min(a.right,b.right)-Math.max(a.left,b.left)<1||Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)<1,'review targets overlap');
    }
   }
 }
 get('edition').value='te';get('edition').dispatchEvent(new w.Event('change'));
 ok(get('lines').value.includes('సూర్యోదయమే'),'Telugu edition');
 change('title','Test');
 change('lines','Hello world\nతెలుగు క్యాప్షన్');
 get('cue').click();
 ok(get('shotList').children.length===2,'shot count');
 const p=w.project(3,'te'),b=w.build(p),pack=w.manas(p,b);
 editor.restore(pack);
 ok(editor.document.querySelectorAll('#edl tr').length===10,'10 beats restored');
 ok(editor.document.querySelector('#edl tr').cells[2].querySelector('textarea').value===b.rows[0].line,'Telugu round trip');
 ok(!editor.document.getElementById('consent').value,'no approval');
 get('saveVersion').click();w.nav('notes');ok(get('versions').firstChild.textContent.includes('Test'),'version');
 change('noteName','Draft');change('noteBody','<b id="unsafe">text</b>');get('addNote').click();
 ok(!get('unsafe')&&get('notebook').textContent.includes('unsafe'),'plain text');
 w.nav('story');get('fact').checked=true;get('rightsOK').checked=true;
 change('title','Another draft');ok(!get('fact').checked&&!get('rightsOK').checked,'reset checks');
 w.nav('tools');change('toolSearch','FireVoice');ok(get('toolsList').children.length===1,'tool filtering');
 w.nav('story');get('choose').click();get('choices').children[1].click();
 ok(get('clinical').checked&&get('clinical').disabled&&!get('medlabel').hidden,'health review');
 const g={asset:{version:'2.0'},meshes:[{}],animations:[{}]};
 let part=JSON.stringify(g);while(part.length%4)part+=' ';
 const buf=new ArrayBuffer(part.length+20),view=new DataView(buf);
 [0x46546c67,2,buf.byteLength,part.length,0x4e4f534a].forEach((v,i)=>view.setUint32(i*4,v,true));
 new Uint8Array(buf,20).set(new TextEncoder().encode(part));
 ok(String(w.readGLB(buf,buf.byteLength))==='1,0,1','GLB metadata');
 let rejected=false;try{w.readGLB(buf,8)}catch{rejected=true}ok(rejected,'truncated GLB');
 w.nav('work');change('service','3');ok(get('quoteText').textContent.includes('2,000.00'),'package');
 change('qty','-1');ok(get('copyQuote').disabled,'bad quantity');
 w.nav('story');change('lines','<invalid>');ok(get('pack').disabled,'invalid script');
 out.textContent='PASS'
 }catch(e){out.textContent='FAIL '+String(e)+' '+(e.stack||'').slice(0,400)}
};
</script></body></html>""", encoding="utf-8")
    result = subprocess.run(
        [chrome, "--headless", "--disable-gpu", "--disable-background-networking",
         "--no-first-run", f"--user-data-dir={tmp_path / 'chrome'}",
         "--virtual-time-budget=6000", "--dump-dom", runner.as_uri()],
        cwd=tmp_path, capture_output=True, text=True, timeout=65,
    )
    status = re.search(r'<output id="out">(.*?)</output>', result.stdout, re.DOTALL)
    assert status, result.stderr[-700:]
    assert status.group(1) == "PASS", html.unescape(status.group(1))
