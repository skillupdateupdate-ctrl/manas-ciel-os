// Shared across the teaching labs. Only numeric scores and streaks are retained.
function scoreCard(name, label, path, size) {
  const key='manas.quiz.'+name+'.v1';
  const badge=document.getElementById('badge'), share=document.getElementById('shareScore'), note=document.getElementById('shareNote');
  let state={best:0,streak:0,longest:0,rounds:0},saved=true;
  try {
    const record=JSON.parse(localStorage.getItem(key));
    if(record)for(const field of Object.keys(state)){
      const n=record[field];
      if(Number.isSafeInteger(n)&&n>=0&&(field!=='best'||n<=size))state[field]=n;
    }
  } catch { saved=false }
  function render(){
    const title=!state.rounds?'First round':state.best===size?'Perfect round':state.best>=size*.8?'Sharp eye':'In practice';
    badge.textContent='✦ '+title+'   ·   Best '+state.best+'/'+size+'   ·   Streak '+state.streak+'   ·   Longest '+state.longest;
    share.disabled=!state.rounds;
    note.textContent=saved?'Streak counts consecutive correct answers on this browser.':'Session only · browser storage unavailable.';
  }
  share.onclick=async()=>{
    const msg='My '+label+' best is '+state.best+'/'+size+' with a longest streak of '+state.longest+'. Can you match it? https://skillupdateupdate-ctrl.github.io/manas-ciel-os/'+path;
    try {await navigator.clipboard.writeText(msg);note.textContent='Challenge copied. Share it with your study group.'}
    catch {
      const area=document.createElement('textarea');area.readOnly=true;area.value=msg;area.style.width='100%';area.rows=4;
      note.replaceChildren(area);area.select();
      try{if(document.execCommand('copy'))note.textContent='Challenge copied.'}catch{area.focus()}
    }
  };
  render();
  return (right,total,last)=>{
    state.streak=right?state.streak+1:0;
    state.longest=Math.max(state.streak,state.longest);
    if(last){state.best=Math.max(total,state.best);state.rounds++}
    try{localStorage.setItem(key,JSON.stringify(state));saved=true}catch{saved=false}
    render()
  };
}
