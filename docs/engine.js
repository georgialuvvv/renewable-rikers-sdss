// Browser equivalent of engine.py for Lab 12 Pattern A.
(function(root){
const uses=['wrrf','wetland','bess','osw','visitor','solar_pv','community','meadow'];
function validate(p){
 for(const k of ['wrrf','wetland','visitor']) if(typeof p[k]!=='boolean')throw Error(k+' must be boolean');
 if(![0,2000,4000].includes(p.osw_mw))throw Error('OSW must be 0, 2000 or 4000 MW');
 for(const [k,lo,hi,min] of [['bess_acres',4,412,4],['solar_acres',0,413,3],['community_acres',0,413,1],['meadow_acres',0,413,.5]]){
  const v=p[k];if(!Number.isFinite(v)||v<lo||v>hi||(v>0&&v<min))throw Error('Invalid '+k+' (active minimum '+min+' acres)');
 }
 if(Math.abs(p.bess_acres/4-Math.round(p.bess_acres/4))>1e-6)throw Error('BESS must be a multiple of 4 acres');
 const active=Object.entries({osw:p.osw_mw>0,bess:p.bess_acres>4,solar_pv:p.solar_acres>0,meadow:p.meadow_acres>0,community:p.community_acres>0,visitor:p.visitor}).filter(x=>x[1]).map(x=>x[0]);
 for(const u of ['osw','bess','solar_pv','meadow','community','visitor'])if(!Number.isInteger(p.ranks[u])||p.ranks[u]<1||p.ranks[u]>6)throw Error('Ranks must be integers 1–6');
 if(new Set(active.map(u=>p.ranks[u])).size!==active.length)throw Error('Active discretionary uses need distinct priority ranks');
 return active;
}
function allocate(p,fc){
 const active=validate(p), order=active.slice().sort((a,b)=>p.ranks[a]-p.ranks[b]);
 const eps=1e-6,tol=.001, cells=new Map(fc.features.map(f=>[f.properties.cell_id,f.properties]));
 const ids=[...cells.keys()], get=i=>cells.get(i), area=i=>get(i).area_acres, score=(i,u)=>get(i)[u]??0;
 const allocations=new Map(ids.map(i=>[i,new Set(get(i).wrrf_allocated?['wrrf']:[])]));
 const allowed=new Set(['solar_pv','meadow','community']);
 function eligible(i,u){const a=allocations.get(i);return score(i,u)>0&&!a.has('wrrf')&&!a.has(u)&&(a.size===0||(allowed.has(u)&&[...a].every(x=>allowed.has(x))));}
 function compare(a,b,u){return score(b,u)-score(a,u)||Number(allocations.get(b).size>0)-Number(allocations.get(a).size>0)||a-b;}
 const best=(group,u)=>[...group].reduce((a,b)=>compare(a,b,u)<=0?a:b);
 const sum=group=>[...group].reduce((a,i)=>a+area(i),0);
 function block(u,target,minimum,partial=false){
  const remaining=new Set(ids.filter(i=>eligible(i,u))), comps=[];
  while(remaining.size){
   const seed=Math.min(...remaining),group=new Set([seed]),stack=[seed];remaining.delete(seed);
   while(stack.length){for(const j of get(stack.pop()).neighbors){if(remaining.has(j)){remaining.delete(j);group.add(j);stack.push(j);}}}
   const size=sum([...group].sort((a,b)=>a-b));if(size+tol>=minimum)comps.push({group,size});
  }
  const full=comps.filter(x=>x.size+tol>=target);let pick,goal;
  if(full.length){pick=full.reduce((a,b)=>compare(best(a.group,u),best(b.group,u),u)<=0?a:b);goal=target;}
  else if(partial&&comps.length){pick=comps.reduce((a,b)=>a.size>=b.size?a:b);goal=Math.min(target,pick.size);}
  else return new Set();
  const seed=best(pick.group,u), chosen=new Set([seed]);let total=area(seed);
  const frontier=new Set(get(seed).neighbors.filter(j=>pick.group.has(j)));
  while(total+tol<goal&&frontier.size){const i=best(frontier,u);frontier.delete(i);chosen.add(i);total+=area(i);for(const j of get(i).neighbors)if(pick.group.has(j)&&!chosen.has(j))frontier.add(j);}
  return total+tol<minimum?new Set():chosen;
 }
 const commit=(u,b)=>{for(const i of b)allocations.get(i).add(u);};
 const count=u=>sum(ids.filter(i=>allocations.get(i).has(u)));
 function modules(u,n,size){let done=0;for(let j=0;j<n;j++){const b=block(u,size,size);if(!b.size)break;commit(u,b);done++;}return done;}
 if(p.wetland)commit('wetland',ids.filter(i=>Math.abs(score(i,'wetland')-1)<=eps&&eligible(i,'wetland')));
 let nb=modules('bess',1,4),no=0;
 const targets={solar_pv:[p.solar_acres,3],community:[p.community_acres,1],meadow:[p.meadow_acres,.5]};
 for(const u of order){
  if(u==='osw')no=modules(u,p.osw_mw/2000,13.6);
  else if(u==='bess'){if(nb===1)nb+=modules(u,Math.round(p.bess_acres/4)-1,4);}
  else if(u==='visitor')commit(u,block(u,.5,.5));
  else commit(u,block(u,...targets[u],true));
 }
 const actual=Object.fromEntries(uses.map(u=>[u,count(u)]));
 const request={wrrf:actual.wrrf>0?275:0,wetland:null,bess:p.bess_acres,osw:p.osw_mw/2000*13.6,visitor:p.visitor?.5:0,solar_pv:p.solar_acres,community:p.community_acres,meadow:p.meadow_acres};
 const summary=uses.map(u=>{let q=request[u], gap=q===null?null:Math.max(0,q-actual[u]);if(u==='bess')gap=Math.max(0,p.bess_acres-nb*4);if(u==='osw')gap=Math.max(0,q-no*13.6);if(gap!==null&&gap<=tol)gap=0;
 return {land_use:u,user_rank:active.includes(u)?p.ranks[u]:null,requested_acres:q,allocated_acres:actual[u],shortfall_acres:gap,capacity_mw:({bess:nb*120,osw:no*2000,solar_pv:actual.solar_pv/3})[u]??null,storage_mwh:u==='bess'?nb*480:null};});
 const footprint=sum(ids.filter(i=>allocations.get(i).size)),shared=sum(ids.filter(i=>allocations.get(i).size>1));
 return {summary,footprint,shared,unallocated:sum(ids)-footprint,allocations:Object.fromEntries(ids.map(i=>[i,uses.filter(u=>allocations.get(i).has(u)).join(' + ')||'unallocated']))};
}
root.RikersEngine={allocate,validate};
if(typeof module!=='undefined')module.exports=root.RikersEngine;
})(typeof window==='undefined'?globalThis:window);
