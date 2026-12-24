import {createGunzip} from 'node:zlib';
import {pipeline} from 'node:stream/promises';
import {Transform} from 'node:stream';
import tar from 'tar-stream';

// Read in memory only; never extract archive paths onto the server filesystem.
export async function readResults(body) {
  const files=[], findings=[], warnings=[], coverageGaps=[];
  let hasFindingList=false;
  let total=0;
  const extract=tar.extract();
  extract.on('entry',(header,stream,next)=>{
    const name=header.name.replace(/^\.\//,'');
    const text=header.type==='file' && /\.(json|md|txt|log|csv|sarif|html|xml|yaml|yml)$/i.test(name);
    const chunks=[];
    stream.on('data',chunk=>{if(text)chunks.push(chunk);});
    stream.on('error',error=>extract.destroy(error));
    stream.on('end',()=>{
      if(text){
        const content=Buffer.concat(chunks).toString('utf8');
        files.push({name,content});
        if(/(^|\/)vulnerabilities\.json$/.test(name)){
          try{
            const rows=JSON.parse(content);
            if(!Array.isArray(rows))throw new Error();
            for(const row of rows)findings.push(row);
            hasFindingList=true;
          }
          catch{warnings.push(`${name} 无法解析为漏洞列表，请查看原始文件。`);}
        }else if(/^strix_runs\/[^/]+\/coverage\.json$/.test(name)){
          try{
            const coverage=JSON.parse(content);
            if(!Array.isArray(coverage?.gaps))throw new Error();
            for(const gap of coverage.gaps){
              if(typeof gap?.detail!=='string'||!gap.detail.trim())continue;
              const title=[gap.risk_area,gap.surface].find(value=>typeof value==='string'&&value.trim());
              coverageGaps.push({title,detail:gap.detail});
            }
          }catch{warnings.push(`${name} 无法解析为扫描覆盖记录，请查看原始文件。`);}
        }
      }else if(header.type==='file'&&!/^strix_runs\/[^/]+\/\.state\/agents\.db$/.test(name)){
        warnings.push(`${name} 为非文本文件，请下载归档查看。`);
      }
      next();
    });
    stream.resume();
  });
  const limit=new Transform({transform(chunk,_encoding,callback){
    total+=chunk.length;
    if(total>64*1024*1024){const error=new Error('报告解压后超过在线查看上限 64 MiB，请下载完整报告。');error.status=413;callback(error);}
    else callback(null,chunk);
  }});
  await pipeline(body,createGunzip(),limit,extract);
  const counts={};
  for(const f of findings){const severity=String(f?.severity||'unknown').toLowerCase();counts[severity]=(counts[severity]||0)+1;}
  return {findings,counts,files,warnings,hasFindingList,coverageGaps};
}
