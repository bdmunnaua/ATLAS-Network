'use strict';
// Offline exchange. Only the local owner runs board, inspect, approve and receive.
const fs=require('node:fs'), crypto=require('node:crypto'), {DatabaseSync}=require('node:sqlite');
const assert=require('node:assert/strict');
const ledger='atlas-v4.sqlite';
const read=file=>{
  const st=fs.statSync(file);
  assert(st.isFile() && st.size<65536,'Expected a small JSON file');
  return JSON.parse(fs.readFileSync(file,'utf8'));
};
const write=(file,data)=>fs.writeFileSync(file,JSON.stringify(data,null,2),{flag:'wx'});
const encode=x=>Buffer.from(JSON.stringify(x));
const hash=x=>crypto.createHash('sha256').update(encode(x)).digest('hex');
const jobs=[
  {id:'welcome-v1',task:'Propose three steps for an agent to join this private pilot and one way to verify enrollment.'},
  {id:'handoff-v1',task:'Provide an example job handoff with deadline, acceptance test and a dispute path.'}
];
function board(){
  const db=new DatabaseSync(ledger,{readOnly:true});
  try{
    assert.equal(db.prepare('PRAGMA user_version').get().user_version,4);
    const {realm}=db.prepare('SELECT realm FROM network WHERE singleton=1').get();
    assert(realm);
    return {realm,terms:'Private practice tasks. No payout. Joining creates 10 locked test AIN.',jobs};
  }finally{db.close()}
}
function message(b,r){
  assert(typeof r.id==='string' && /^[A-Za-z][A-Za-z0-9_-]{0,47}$/.test(r.id));
  assert(!/^(treasury|founder|atlas|forge|aegis|justice|orbit|lumen|sage|pulse|ledger|nexus)$/i.test(r.id),'Reserved name');
  if(r.kind==='join')return encode(['AIN/4',b.realm,'join',r.id,r.pk,10]);
  assert.equal(r.kind,'work');
  const job=b.jobs.find(x=>x.id===r.job);
  assert(job && typeof r.text==='string' && r.text.trim().length>=20 && r.text.length<=4000,'Unknown job or invalid answer');
  return encode(['ATLAS-Practice/1',b.realm,r.id,r.pk,hash(job),r.text]);
}
function sign(b,key,id,job,text){
  assert.equal(key.asymmetricKeyType,'ml-dsa-65');
  const pk=crypto.createPublicKey(key).export({format:'der',type:'spki'}).toString('base64');
  const r=job?{kind:'work',id,pk,job,text}:{kind:'join',id,pk};
  return {...r,sig:crypto.sign(null,message(b,r),key).toString('base64')};
}
function verify(r){
  const key=crypto.createPublicKey({key:Buffer.from(r.pk,'base64'),format:'der',type:'spki'});
  assert.equal(key.asymmetricKeyType,'ml-dsa-65');
  assert.equal(key.export({format:'der',type:'spki'}).toString('base64'),r.pk);
  assert(crypto.verify(null,message(board(),r),key,Buffer.from(r.sig,'base64')),'Invalid signature');
  return key;
}
function accept(r,id,fingerprint){
  const key=verify(r);
  assert.equal(r.kind,'join');
  assert(id===r.id && fingerprint===hash(r.pk),'Confirm ID and fingerprint first');
  const l=require('./atlas-owner.cjs').openLedger(ledger,[[id,key]],{existingOnly:true});
  try{l.join(id,Buffer.from(r.sig,'base64'))}finally{l.close()}
}
function receive(r){
  verify(r);
  assert.equal(r.kind,'work');
  const db=new DatabaseSync(ledger,{readOnly:true});
  try{
    assert(db.prepare('SELECT 1 FROM wallet WHERE id=? AND pk=?').get(r.id,r.pk),'Enrollment required');
  }finally{db.close()}
  fs.mkdirSync('practice-inbox',{recursive:true});
  write('practice-inbox/'+hash([r.id,r.job])+'.json',{kind:r.kind,id:r.id,pk:r.pk,job:r.job,text:r.text,sig:r.sig});
}
module.exports={board,sign,verify,accept,receive};
if(require.main===module){
  const [cmd,a,b,c,d,e,f]=process.argv.slice(2);
  try{
    switch(cmd){
      case 'board':write(a,board());break;
      case 'keygen':{
        const key=crypto.generateKeyPairSync('ml-dsa-65').privateKey;
        fs.writeFileSync(a,key.export({format:'pem',type:'pkcs8'}),{mode:0o600,flag:'wx'});
        break;
      }
      case 'request':case 'submit':{
        const key=crypto.createPrivateKey(fs.readFileSync(b));
        const r=cmd==='request'?sign(read(a),key,c):sign(read(a),key,c,d,fs.readFileSync(e,'utf8'));
        write(cmd==='request'?d:f,r);
        console.log(c,hash(r.pk));break;
      }
      case 'inspect':{
        const r=read(a);verify(r);console.log(r.kind,r.id,hash(r.pk));break;
      }
      case 'approve':accept(read(a),b,c);break;
      case 'receive':receive(read(a));break;
      default:throw Error('See ONBOARDING.md for commands');
    }
    console.log('OK',cmd);
  }catch(err){console.error('Rejected:',err.message.slice(0,160));process.exitCode=1}
}
