import React,{useState} from 'react';
import {api} from './auth';

export default function ScanResults({job}){
  const [data,setData]=useState(null),[open,setOpen]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const [severity,setSeverity]=useState('all');
  async function show(){
    setOpen(true);if(data)return;
    setBusy(true);setError('');
    try{setData(await api(`/scans/${job.id}/results`));}catch(e){setError(e.message);}finally{setBusy(false);}
  }
  const findings=data?.findings||job.findings||[];
  const coverageGaps=data?.coverageGaps||[];
  return <div className="scan-results">
    {!open&&<>{findings.map((f,i)=><div className="finding" key={i}><b>{f.severity}</b><span>{f.title}</span></div>)}{job.artifactKey&&<button className="subtle" onClick={show}>查看全部结果与报告内容</button>}</>}
    {open&&<>
      <button className="subtle" onClick={()=>setOpen(false)}>收起完整结果</button>
      {busy&&<p role="status">正在读取完整报告…</p>}
      {error&&<div className="failure" role="alert">{error} <button onClick={show}>重试</button></div>}
      {data&&<>
        <p>共 {data.findings.length} 条待核验发现</p>
        {coverageGaps.length>0&&<section>
          <h3>扫描覆盖缺口（{coverageGaps.length} 项）</h3>
          {coverageGaps.map((gap,i)=><p className="failure" key={i}>
            {gap.title&&<><b>{gap.title}</b><br/></>}{gap.detail}
          </p>)}
        </section>}
        <div className="severity-summary">{Object.entries(data.counts).map(([key,n])=><span className="pill" key={key}>{key}: {n}</span>)}</div>
        {data.warnings.map((w,i)=><p className="failure" key={i}>{w}</p>)}
        {data.findings.length>0&&<label>严重性筛选<select value={severity} onChange={e=>setSeverity(e.target.value)}><option value="all">全部</option>{Object.keys(data.counts).map(s=><option key={s}>{s}</option>)}</select></label>}
        {data.findings.filter(f=>severity==='all'||String(f?.severity||'unknown').toLowerCase()===severity).map((f,i)=><details className="result-detail" key={i}>
          <summary><b>{f?.severity||'unknown'}</b> {f?.id} · {f?.title||'未命名发现'}</summary>
          {Object.entries(f||{}).map(([key,value])=><div key={key}><h4>{key}</h4><pre>{typeof value==='string'?value:JSON.stringify(value,null,2)}</pre></div>)}
        </details>)}
        {!data.findings.length&&!data.hasFindingList&&<p>归档未提供可解析的漏洞列表。详情见下方报告和日志。</p>}
        <h3>完整报告与原始文件（{data.files.length}）</h3>
        <p>保留文件原文；HTML 和脚本以文本显示。</p>
        {data.files.map((file,i)=><details className="result-detail" key={i}><summary>{file.name}</summary><pre>{file.content}</pre></details>)}
      </>}
    </>}
  </div>;
}
