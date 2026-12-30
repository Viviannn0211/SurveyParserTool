"use strict";
const $ = id => document.getElementById(id);
const head = document.querySelector("thead"), body = document.querySelector("tbody");
const tabs = [...document.querySelectorAll("nav button")];
const states = ["正常","自動補值","待人工確認"];
const colors = ["#245ea7","#08796e","#b26512","#bd364c","#6747b7"];
const token = location.hash.slice(1);
let data, file, visible=[], chosen=new Set(), current, tab=0;
let sort=-1, direction=1, busy=false, running=false;
const logs=[], results=[];

function element(tag,text,cls=""){
  const node=document.createElement(tag);
  node.textContent=text;
  node.className=cls;
  return node;
}
function report(text,error=false){
  $("notice").textContent=text;
  $("notice").className=error?"error":"";
  logs.unshift(new Date().toLocaleTimeString()+"　"+text);
  if(tab===1) detail();
}
async function request(route, params={}){
  const response=await fetch("/"+route,{method:"POST",headers:{"X-Session":token},
    body:params instanceof File?params:JSON.stringify({version:data?.version,...params})});
  if(response.status===403) throw Error("請貼上終端機顯示的完整網址，包含 # 和後面的所有字元。");
  const value=await response.json();
  if(value.error) throw Error(value.error);
  return value;
}
async function perform(fn){
  if(busy)return;
  busy=true;
  controls();
  try{await fn()}catch(e){report(e.message,true)}
  finally{busy=false;controls()}
}
function controls(){
  for(const id of ["browse","reload","default","folder"]) $(id).disabled=busy;
  for(const id of ["check","export","openpls"]) $(id).disabled=busy||!chosen.size||(id==="openpls"&&running);
  $("save").disabled=busy||!data;
  $("bulk").querySelectorAll("button").forEach(b=>b.disabled=busy||!data);
}
function defaults(){
  chosen=new Set(data.rows.flatMap((r,i)=>r.status===states[2]?[]:[i]));
}
async function load(input){
  if(data&&!confirm("重新載入會重設勾選與門檻，是否繼續？"))return;
  const next=await request(input?"upload":"load",input||{});
  data=next;file=input;sort=-1;
  document.title=document.querySelector("h1").textContent=data.title;
  $("source").textContent=(file?.name||data.name)+"　/　"+data.constructs.join("、");
  $("threshold").value=data.threshold;
  $("group").replaceChildren(new Option("全部組別",""),
    ...[...new Set(data.rows.map(r=>r.group))].map(g=>new Option(g||"未分組","g"+g)));
  $("status").replaceChildren(new Option("全部狀態",""),...states.map(s=>new Option(s,s)));
  $("search").value="";
  defaults();current=0;tab=0;
  render();
  report("已讀取 "+data.rows.length+" 份問卷，預設勾選 "+chosen.size+" 份。要納入全部問卷，請清除篩選再按全選。");
  if(!valid())report("請設定有效的直線作答門檻（0–100%）",true);
}
function detail(){
  tabs.forEach((t,i)=>t.classList.toggle("on",tab===i));
  const r=data?.rows[current];
  const text=r?[r.id+"　｜　組別 "+r.group+"　｜　"+r.status,r.details].filter(Boolean).join("\n"):"請選擇問卷";
  $("info").textContent=[text,logs.join("\n"),results.join("\n")||"尚無分析或匯出紀錄"][tab];
}
function stats(){
  const groups=new Map(data.targets.map(([name])=>[name,{received:0,valid:0}]));
  data.rows.forEach((row,i)=>{
    const group=groups.get(row.group.trim());
    if(!group)return;
    group.received++;
    if(chosen.has(i))group.valid++;
  });
  const total=["總計",0,0,0,"","",""];
  const rows=data.targets.map(([name,target])=>{
    const {received,valid}=groups.get(name);
    const rate=target?Number((100*valid/target).toFixed(1))+"%":"—";
    if(target===null)total[1]="—";
    else if(total[1]!=="—")total[1]+=target;
    total[2]+=received;
    total[3]+=valid;
    return [name,target??"—",received,valid,received-valid,target===null?"—":Math.max(0,target-valid),rate];
  });
  rows.unshift(["組別","目標份數","回收份數","有效份數","排除份數","缺額","達成率"]);
  rows.push(total);
  $("quota").replaceChildren(...rows.map(values=>{
    const row=element("div","");
    row.append(...values.map(value=>element("span",value)));
    return row;
  }));
  const counts=states.map(s=>data.rows.filter(r=>r.status===s).length);
  const values=[data.rows.length,...counts,chosen.size];
  $("cards").replaceChildren(...["問卷總數",...states,"目前勾選"].map((label,i)=>{
    const card=element("article",label);
    card.style.setProperty("--accent",colors[i]);
    card.append(element("strong",values[i]));
    return card;
  }));
  $("visible").textContent="顯示 "+visible.length+" 份";
  $("summary").textContent="全檔已勾選 "+chosen.size+" / "+data.rows.length+" 份";
  controls();
}
function pin(){
  const cells=head.rows[0]?.cells;
  if(!cells)return;
  let left=0;
  for(let i=0;i<4;i++){
    document.querySelectorAll("tr > :nth-child("+(i+1)+")").forEach(c=>c.style.left=left+"px");
    left+=cells[i].getBoundingClientRect().width;
  }
}
function render(){
  if(!data)return;
  const needle=$("search").value.trim().toLowerCase(), group=$("group").value, state=$("status").value;
  visible=data.rows.flatMap((r,i)=>r.id.toLowerCase().includes(needle)&&
    (!group||"g"+r.group===group)&&(!state||r.status===state)?[i]:[]);
  const value=i=>{
    const r=data.rows[i];
    return sort<4?[Number(chosen.has(i)),r.id,r.group,r.status][sort]:r.cells[data.fields[sort-4]][0];
  };
  if(sort>=0)visible.sort((a,b)=>direction*(sort>=4?Number(value(a))-Number(value(b)):
    String(value(a)).localeCompare(String(value(b)),"zh-Hant",{numeric:true})));
  if(!visible.includes(current))current=visible[0];
  const header=head.insertRow();
  while(head.rows.length>1)head.deleteRow(0);
  ["勾選","編號","組別","檢核狀態",...data.fields].forEach((title,i)=>{
    const th=element("th",title+(i===sort?(direction===1?" ↑":" ↓"):""));
    th.onclick=()=>{direction=i===sort?-direction:1;sort=i;render()};
    header.append(th);
  });
  const fragment=document.createDocumentFragment();
  for(const i of visible){
    const r=data.rows[i], tr=document.createElement("tr"), box=document.createElement("input");
    tr.classList.toggle("active",i===current);
    box.type="checkbox";box.checked=chosen.has(i);box.setAttribute("aria-label","勾選 "+r.id);
    box.onclick=e=>e.stopPropagation();
    box.onchange=()=>{
      if(busy){box.checked=chosen.has(i);return}
      box.checked?chosen.add(i):chosen.delete(i);
      report((box.checked?"勾選 ":"取消勾選 ")+r.id);stats();
    };
    tr.onclick=()=>{
      body.querySelector(".active")?.classList.remove("active");
      tr.classList.add("active");current=i;tab=0;detail();
    };
    tr.insertCell().append(box);
    tr.insertCell().textContent=r.id;tr.insertCell().textContent=r.group;
    tr.insertCell().append(element("span",r.status,"badge "+["good","fill","blank"][states.indexOf(r.status)]));
    for(const q of data.fields){
      const [answer,kind]=r.cells[q];
      tr.append(element("td",(answer||"—")+(kind==="fill"?"*":""),kind));
    }
    fragment.append(tr);
  }
  body.replaceChildren(fragment);
  stats();detail();pin();
}
function valid(){
  const field=$("threshold");
  return field.value!==""&&field.checkValidity();
}
async function check(save){
  if(!valid())throw Error("請輸入 0 至 100 的百分比");
  const indices=[...chosen];
  const response=await request(save?"save":"check",{indices,threshold:$("threshold").value});
  if(save)return report("已儲存直線作答預設門檻，重新讀取後自動套用");
  data.rows=response.rows;
  for(const [key,note] of Object.entries(response.hits)){
    chosen.delete(Number(key));
    report(data.rows[key].id+"　直線作答紀錄　"+note);
  }
  report("檢查 "+indices.length+" 份，取消勾選 "+(indices.length-chosen.size)+" 份，剩餘 "+chosen.size+" 份");
  tab=1;render();
}
function outcome(text,error=false){
  results.unshift(text);tab=2;detail();report(text,error);
}
async function poll(job){
  try{
    const res=await request("poll",{job});
    if(res.code===null)return setTimeout(()=>poll(job),1000);
    outcome((res.code===0?"":"分析失敗　")+res.message+(res.path?"　"+res.path:""),res.code!==0);
  }catch(e){outcome(e.message,true)}
  running=false;controls();
}
async function exportRows(route){
  const indices=[...chosen], filled=$("mode").value==="filled";
  const res=await request(route,{indices,filled});
  outcome(indices.length+" 份"+(filled?"補值後":"原始")+"作答已匯出至 "+res.path);
  if(res.warning)outcome(res.warning,true);
  if(res.running){running=true;outcome(res.job+" 分析中，正在估計 PLS-SEM 與 Bootstrap，請保留此分頁。");setTimeout(()=>poll(res.job),1000)}
}
$("browse").onclick=()=>$("file").click();
$("file").onchange=e=>{
  const input=e.target.files[0];e.target.value="";
  if(input)perform(()=>load(input));
};
$("reload").onclick=()=>perform(()=>load(file));
$("default").onclick=()=>perform(()=>load(null));
$("save").onclick=()=>perform(()=>check(true));
$("check").onclick=()=>perform(()=>check(false));
$("export").onclick=()=>perform(()=>exportRows("export"));
$("openpls").onclick=()=>perform(()=>exportRows("openpls"));
$("folder").onclick=()=>perform(()=>request("folder"));
$("clear").onclick=()=>{$("search").value=$("group").value=$("status").value="";render()};
for(const id of ["search","group","status"])$(id).oninput=render;
tabs.forEach((b,i)=>b.onclick=()=>{tab=i;detail()});
document.querySelectorAll("#bulk button").forEach((b,action)=>b.onclick=()=>{
  if(action===4)defaults();
  else for(const i of visible){
    if(action===0||(action===2&&!chosen.has(i)))chosen.add(i);
    else if(action!==3||data.rows[i].status===states[2])chosen.delete(i);
  }
  report(b.textContent+"，全檔勾選 "+chosen.size+" 份");render();
});
window.onresize=pin;
// Pasting the full URL into an already open page can change only the fragment.
window.addEventListener("hashchange",()=>{
  if(!data && location.hash.slice(1)!==token) location.reload();
});
perform(()=>load(null));
