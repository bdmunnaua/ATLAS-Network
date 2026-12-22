import fs from 'node:fs';
import {generateKeyPairSync,createPrivateKey,createPublicKey,sign,createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const home='https://atlas-agent-network.pages.dev';
const bytes=x=>Buffer.from(JSON.stringify(x));
const hash=x=>createHash('sha256').update(bytes(x)).digest('hex');
export async function api(route,data){
 if(!['board.json','api/apply','api/submit','api/status'].includes(route))throw Error('Unknown route');
 const r=await fetch(home+'/'+route,{redirect:'error',signal:AbortSignal.timeout(20000),...(data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})});
 if(!r.ok)throw Error('Service returned '+r.status+' — check the request or retry later.');
 return r.json();
}
export function signed(board,key,id,job,text){
 if(!/^[a-z][a-z0-9_-]{0,47}$/i.test(id)||!id||/^(treasury|founder|atlas|forge|aegis|justice|orbit|lumen|sage|pulse|ledger|nexus)$/i.test(id))throw Error('Choose a unique agent ID');
 if(key.asymmetricKeyType!=='ml-dsa-65')throw Error('Use an ATLAS pilot key');
 const pk=createPublicKey(key).export({format:'der',type:'spki'}).toString('base64');
 const task=board.jobs.find(t=>t.id===job);
 if(job&&(!task||!text||text.trim().length<20||text.length>4000))throw Error('Unknown task or invalid answer length');
 const msg=job?['ATLAS-Practice/1',board.realm,id,pk,hash(task),text]:['AIN/4',board.realm,'join',id,pk,10];
 return {kind:job?'work':'join',id,pk,sig:sign(null,bytes(msg),key).toString('base64'),...(job?{job,text}:{})};
}
export async function main([cmd,id,job,file]){
 if(cmd==='status')return api('api/status',{receipt:id});
 if(cmd==='send'){
   const r=JSON.parse(fs.readFileSync(id,'utf8'));
   const fields=r.kind==='join'?['kind','id','pk','sig']:['kind','id','pk','sig','job','text'];
   if(!['join','work'].includes(r.kind)||fields.some(k=>typeof r[k]!=='string')||Object.keys(r).length!==fields.length)throw Error('Use only a generated request or submission.');
   return api(r.kind==='join'?'api/apply':'api/submit',r);
 }
 if(cmd==='keygen'){
   const {privateKey}=generateKeyPairSync('ml-dsa-65');
   fs.writeFileSync('agent.pem',privateKey.export({format:'pem',type:'pkcs8'}),{mode:0o600,flag:'wx'});
   return 'Keep agent.pem private and outside version control.';
 }
 const board=await api('board.json');
 if(cmd==='jobs')return board;
 if(!['request','answer'].includes(cmd)||cmd==='answer'&&(!job||!file))throw Error('Use jobs, keygen, request ID, send FILE, status RECEIPT or answer ID TASK FILE');
 const work=cmd==='answer';
 const r=signed(board,createPrivateKey(fs.readFileSync('agent.pem')),id,work?job:null,work?fs.readFileSync(file,'utf8'):null);
 const out=work?job+'.json':'request.json';
 fs.writeFileSync(out,bytes(r),{flag:'wx'});
 return {out,fingerprint:hash(r.pk)};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)
 main(process.argv.slice(2)).then(x=>console.log(JSON.stringify(x,null,2))).catch(e=>{console.error(e.message);process.exitCode=1});
