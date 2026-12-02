'use strict';
const D=JSON.parse(document.getElementById('payload').textContent);
const byId=Object.fromEntries(D.atlas.map(a=>[a.id,a]));
const el=id=>document.getElementById(id);
function n(tag,text,cls){const x=document.createElement(tag);if(text!==undefined)x.textContent=text;if(cls)x.className=cls;return x;}
function btn(label,fn,cls){const b=n('button',label,cls);b.type='button';b.addEventListener('click',fn);return b;}
function opt(s,key,label){const o=n('option',label);o.value=key;s.append(o);}
const tag=a=>(a.kind==='figure'?'图 ':'表 ')+a.number;
const labels={fig6:'单人绕障与换路',fig7:'单向 UTurn',fig8:'双向 UTurn',fig9:'Circle 对穿',fig10:'分步计算耗时',table1:'单向 UTurn',table2:'双向 UTurn',table3:'引导双向 UTurn'};
const verdicts={fig6:'到达结局相同',fig7:'分布相似 · 用时反向',fig8:'同向改善 · 幅度不同',fig9:'全员到达未重现',fig10:'计时仅部分可比'};
const facts={
 fig6:['CA-Only、Standard 受阻；Standard+2.0 到达。两图均有 4 次换路。','原图前三次换路在左侧；复现左、右各两次，主角在 90.4 s 到达。','历史解盲消融：关掉备用规划，22.2 s 的改道消失，主角仍到达。原场景尺度与配角运动未完全披露。','同一主角 · 初始计划、实走轨迹、换路位置',['demo','route','check','matched/draw.py@fig6','history6']],
 fig7:['CA-Only 都在入口堆积；Standard 贴内缘，增强后人流分散。','面板 (a) 原图堆积更高、更宽，本轮更贴内壁。Standard → Standard+2.0：原文缩短 13.17 s，复现延长 14.47 s。','论文规定每秒入场 3 人，未披露逐人起点与种子。本轮入口带、重叠排队和接触力均为重建选择；哪项造成堆积形状差异仍未隔离。','同一时刻 · CA-Only / Standard / Standard+2.0',['geometry','follow','check','matched/draw.py@uturn']],
 fig8:['Standard 在右端聚集；加入引导后，两股人流在空间上分开。','加策略后合格人数：原文 37 → 532，复现 181 → 276。','原表将 Standard 标为死锁；本地末 30 s 仍有人到达。基线受阻程度不同，接触力、发放方式各自的因果贡献未分离。','同一时刻 · 两色代表相反方向，蓝柱施加引导',['geometry','check','contact','matched/draw.py@uturn']],
 fig9:['无引导的 Standard 比 CA-Only 留下更多未到达者，本轮分别余 6 人、2 人。','原文称增强组全员到达；本轮 Standard+0.5 为 75/80。引导 Standard 的 80/80 是本地结果。','原图取最后一名未受阻者到达，本地取最后一次已记录到达。历史解盲试验延长至 600 s 仍未补齐；原始逐人布局未知。','80 人 · 同一面板顺序，各面板独立取帧',['circle','observation','convert','matched/draw.py@fig9','history9']],
 fig10:['均先按当帧在场人数归一化，再对 50–300 s 的帧求均值。','原文十二步总计 16.85–18.15；本轮十项小计 8.84–26.50 μs/人帧。','原程序每实例四线程，本轮单线程；本地步骤 2、3 未单独计时，可见性查询并入步骤 4。无法计算同口径加速比。','九种配置 · 颜色表示步骤，缺项与零耗时分开',['tick','sense','matched/draw.py@fig10']]
};
const tableFacts={
 table1:['CA-Only 合格数均为 0。','七个增强变体的平均用时效应全反向。','各变体各自对其基线；Complete+Strict 对 Standard。'],
 table2:['Standard+2.0 的合格人数两边都上升。','原文增加 495 人，本轮增加 95 人。','灰底是作者的死锁标记。本地末 30 s 全场停滞代理口径不同，不对单元格仿照着色。'],
 table3:['引导提升 Standard 通行人数：原文 37 → 569，本轮 181 → 370。','原文 Standard 最快（59.69 s）；本轮三个 Standard+ 的平均用时都更短。','同一引导场景内比较。原文未列跨种子区间。']
};
let current=null,mode='paper',returnTo=null;
function modal(){if(!el('dialog').open){returnTo=document.activeElement;el('dialog').showModal();}el('dialog').scrollTop=0;}
function resetZoom(){el('zoomarea').classList.remove('zoom');el('zoom').textContent='放大';el('zoomarea').scrollTop=el('zoomarea').scrollLeft=0;}
function show(a,side){
 current=a;mode=side;modal();resetZoom();el('dt').textContent=tag(a)+' · '+(labels[a.id]||a.title);el('imgtools').hidden=false;el('zoomarea').hidden=false;el('codearea').hidden=true;
 el('viewLocal').hidden=!a.rerun;el('viewLocal').textContent=a.number<=5&&a.kind==='figure'?'原理重绘':'本轮复现';
 el('viewPaper').setAttribute('aria-pressed',String(side==='paper'));el('viewLocal').setAttribute('aria-pressed',String(side==='local'));
 el('big').src=side==='paper'?a.full:a.rerun;el('big').alt=el('dt').textContent+' · '+(side==='paper'?'原文':'重绘');
 el('caption').textContent=side==='paper'?('PDF 第 '+a.page+' 页 · '+a.title):(a.kind==='table'?'本轮合格者 · 均值 [样本标准差]':a.number<=5?a.comparison.unknown:facts[a.id][3]);
}
function openCode(key){const c=D.code[key];if(!c)throw Error('Missing code '+key);modal();el('dt').textContent=c.name;el('imgtools').hidden=true;el('zoomarea').hidden=true;el('codearea').hidden=false;el('codepath').textContent=c.file+' · 第 '+c.line+' 行起';el('source').textContent=c.body;el('caption').textContent='';}
function codeButtons(keys){const out=n('div',undefined,'trail');out.append(n('small','方法与代码　'));for(const k of keys){const b=btn(D.code[k].name,()=>openCode(k),'codeBtn');b.dataset.key=k;out.append(b);}return out;}
el('close').onclick=()=>el('dialog').close();el('dialog').addEventListener('close',()=>{if(returnTo?.isConnected)returnTo.focus({preventScroll:true});});el('viewPaper').onclick=()=>show(current,'paper');el('viewLocal').onclick=()=>show(current,'local');el('zoom').onclick=()=>{el('zoom').textContent=el('zoomarea').classList.toggle('zoom')?'适合宽度':'放大';};
function heading(a,status){const d=n('div',undefined,'platehead');const names=n('div',undefined,'namegroup');names.append(n('span',tag(a),'figid'),n('h3',labels[a.id]||a.title));d.append(names,n('span',status,'status'));return d;}
function figure(a,side){const f=n('figure'),local=side==='local';const title=local?(a.number<=5&&a.kind==='figure'?'原理重绘':'本轮复现'):(a.kind==='table'?'论文原表':'论文原图');
 const lb=btn('',()=>show(a,side),'paperline'+(local?' repro':''));lb.append(n('i',undefined,'marker'),document.createTextNode(title+(['fig7','fig8'].includes(a.id)?' · 模拟 120 s 快照':'')+(a.id==='fig10'?(local?' · 0–30 μs/人帧':' · 0–20 μs/人帧'):'')));
 const b=btn('',()=>show(a,side),'imgbutton');b.dataset.side=side;b.dataset.item=a.id;const img=n('img');img.src=local?a.rerun:(a.display||a.full);img.alt=title+' · '+tag(a)+' '+a.title;img.loading=a.id==='fig6'?'eager':'lazy';b.append(img);f.append(lb,b);return f;}
function definition(keys,vals){const dl=n('dl');keys.forEach((k,i)=>dl.append(n('dt',k,i===1?'diff':''),n('dd',vals[i])));return dl;}
for(let i=6;i<=10;i++){
 const a=byId['fig'+i],r=facts[a.id],art=n('article',undefined,'plate');art.id=a.id;
 art.append(heading(a,verdicts[a.id]));const layout=n('div',undefined,'platelayout'),pair=n('div',undefined,'pairarea'),aside=n('aside',undefined,'evidence');
 pair.append(figure(a,'paper'),figure(a,'local'));
 const chain={6:'初始全局路径 → 局部冲突 → 冷却后重规划',7:'固定发放 → 局部避碰 → 取 120 s 在场者',8:'双向交替发放 → 指定绕柱侧 → 取 120 s 在场者',9:'圆环对径目标 → 碰撞规避 → 逐人末次位置',10:'步骤耗时 ÷ 帧初人数 → 逐帧平均 → 堆叠'};
 aside.append(definition(['复现路径','一致','差异','原因与边界'],[chain[i],...r.slice(0,3)]),codeButtons(r[4]));
 const obs=D.observations[i], strip=n('div',undefined,'meters');
 const cells=i===6?D.demo.map(row=>[D.variants[row.variant][0],(row.arrived==='1'?'到达 ':'截尾 ')+row.end+' s']):
   (i===7||i===8)?Object.entries(obs.active_agents).map(([k,v],j)=>['('+String.fromCharCode(97+j)+') 在场',v+' 人']):
   i===9?Object.values(obs.panels).map((v,j)=>['('+String.fromCharCode(97+j)+') 到达',v.arrived+' / 80']):[];
 for(const [h,t] of cells){const c=n('div');c.append(n('small',h),n('b',t));strip.append(c);}
 if(cells.length)pair.append(strip);
 const meta=n('details');meta.append(n('summary','面板与数据'),n('p',r[3]+'。'+a.reading,'notes'),n('p',a.comparison.sources.filter(s=>s.includes('/results/')).map(x=>x.split('/').slice(-2).join('/')).join(' · '),'path'));
 if(i===9)meta.append(n('p','本轮四个观察时刻分别为 72.2、89.4、100.6、73.6 s。圆盘取每人末次记录位置，到达者原地保留作绘图。','notes'));
 if(i===7||i===8)meta.append(n('p','为对齐面板，UTurn 外框按原图 2:1 展示；计算仍使用重建的 40 × 24 m 米制几何。画面不可作等比例尺量测。','notes'));
 aside.append(meta);layout.append(pair,aside);art.append(layout);el('resultPlates').append(art);
}
for(let i=1;i<=3;i++){const a=byId['table'+i],art=n('article',undefined,'compareTable');art.id=a.id;art.append(heading(a,'均值 [标准差]'));
 const pair=n('div',undefined,'tablespair');pair.append(figure(a,'paper'),figure(a,'local'));art.append(pair);
 const r=tableFacts[a.id],s=n('div',undefined,'strip');s.append(n('b','一致'),document.createTextNode(r[0]),n('b','差异','mismatch'),document.createTextNode(r[1]));art.append(s);
 const note=n('p',r[2]+(i===1?' 星号为各自的双侧 t 检验 p < 0.001。':''),'notes');
 const strip=n('div',undefined,'strip');strip.append(note,codeButtons(['eligible','stats',...(i===1?['tests']:[]),'draw_tables.py@draw']));art.append(strip);el('tablePlates').append(art);}
function numbers(){
 const scene=el('scene').value,k=el('metric').value,digits=k==='N'?0:k==='AvgSpeed'?3:2;el('numbers').replaceChildren();
 const show=(v,sd)=>v===null?'—':v.toFixed(digits)+(sd===null?'':' ± '+sd.toFixed(digits));
 for(const r of D.rows.filter(r=>r.scene===scene)){const [p,b,ps,bs]=r[k],tr=n('tr');[D.variants[r.variant][0],show(p,ps),show(b,bs),p===null||b===null?'—':(b-p>0?'+':'')+(b-p).toFixed(digits)].forEach(t=>tr.append(n('td',t)));el('numbers').append(tr);}
}
el('scene').onchange=numbers;el('metric').onchange=numbers;numbers();
el('diagnosticCharts').className='diaggrid';
for(const f of D.diagnostics){const art=n('article',undefined,'diagnosis');const img=n('img');img.src=f.src;img.alt=f.title;img.loading='lazy';const area=n('figure');area.append(img,n('figcaption',f.caption));art.append(area,codeButtons([{'table1_time':'contrast/make_figures.py@table1','speed_cost':'contrast/make_figures.py@speed_cost','two_way_arrivals':'contrast/make_figures.py@crowd_flow'}[f.id]]));el('diagnosticCharts').append(art);}
function methodFig(i){
 const a=byId['fig'+i],r=a.comparison,art=n('article',undefined,'plate');art.id='principle'+i;art.append(heading(a,'示意输入'));
 const pair=n('div',undefined,'smallpair');pair.append(figure(a,'paper'),figure(a,'local'));art.append(pair);const info=n('div',undefined,'inside');info.append(n('p',r.retained),n('p',r.unknown,'notes'),codeButtons([['check','convert','route','route','convert'][i-1],'method_plates/redraw.py@fig'+i]));art.append(info);
 el('methodPair').replaceChildren(art);[...el('methodPlatesNav').children].forEach((b,j)=>b.setAttribute('aria-pressed',String(j===i-1)));
}
['冲突','网格','对象策略','路径策略','速度策略'].forEach((t,i)=>el('methodPlatesNav').append(btn('图 '+(i+1)+' · '+t,()=>methodFig(i+1),'principleBtn')));methodFig(1);
function method(i){const m=D.methods[i];[...el('methodnav').children].forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));const l=n('ol');m.steps.forEach(t=>l.append(n('li',t)));const f=byId[m.fig];el('methodbody').replaceChildren(n('small',m.ref),n('h3',m.question),l,btn('相关'+tag(f),()=>show(f,'paper'),'tiny'),codeButtons([['convert','route','sense','follow','convert','streams','cost','check','contact','stats'][i]]));}
D.methods.forEach((m,i)=>el('methodnav').append(btn(m.name,()=>method(i),'meth')));method(0);
Object.entries(D.variants).forEach(([id,v])=>opt(el('variantPick'),id,v[0]));el('variantPick').onchange=()=>el('variantText').textContent=D.variants[el('variantPick').value][1];el('variantPick').value='std20';el('variantPick').onchange();
const sym=byId.table4;el('symbols').className='inside symbolcells';el('symbols').append(figure(sym,'paper'));const st=n('table');
[['原文符号','本地实现'],['Aⱼ，p，v','Agent · id / p / v'],['D，S，=c','Strategy · consistent'],['τ','horizon()'],['π，Sɢ','Route · plan()'],['v_pref，Sꜰ','pref · sf'],['v_adj，Sᴀ','adj · sa'],['v_new，Sᴄ','next · sc'],['π′，v′adj，v′new','备用路径 candidate、回退至 pref、受约束速度 constrained.v'],['Tᴿ','cooldown × dt，两次重算的最短秒数'],['Check_A，Check_C','check_a / check_c 分别控制调整层、避碰层'],['Strict_A，Strict_C','当前十种配置在启用的层共用 config.strict'],['Lᵢ，Pᵢ，Sᵢ','导航层、层输出、该层策略'],['P′k(i)','上层备选：alternate() 受当前策略约束重搜路径'],['P′ᵢ','当前层备选：调整层回退到 pref，避碰层重采样相容速度']].forEach((r,i)=>{const tr=n('tr');r.forEach(t=>tr.append(n(i?'td':'th',t)));st.append(tr);});const symgroup=n('div');symgroup.append(st,n('small','本地补充：本组配置取 W=∞；Strict 按正文与附录 A.1 的逐步规则实现。'));el('symbols').append(symgroup);
D.audit.forEach(([h,t])=>{const d=n('div',undefined,'auditline');d.append(n('b',h),n('p',t));el('auditLog').append(d);});
function condition(key){const [s,v]=key.split('__');return {ut_one:'单向',ut_two:'双向',ut_guide:'引导双向'}[s]+' '+D.variants[v][0];}
for(const r of D.ci.checks){const tr=n('tr');[condition(r.enhanced)+' − '+condition(r.baseline),r.operator+' 0 '+(r.unit==='s'?'s':'人'),r.candidate.toFixed(r.unit==='s'?2:0),r.rerun.toFixed(r.unit==='s'?2:0),r.passed?'通过':'未通过'].forEach(t=>tr.append(n('td',t)));el('checks').append(tr);}

