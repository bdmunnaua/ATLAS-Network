'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const assert=require('node:assert/strict');
const pilot=require('./pilot.cjs');
const {openLedger}=require('./atlas-owner.cjs');
const root=process.cwd(),tmp=fs.mkdtempSync(path.join(os.tmpdir(),'pilot-tests-'));
try{
  process.chdir(tmp);
  const file='atlas-v4.sqlite';
  assert.throws(()=>pilot.board());
  assert.throws(()=>openLedger(file,[],{existingOnly:true}));
  assert(!fs.existsSync(file));
  openLedger(file,[]).close();
  const b=pilot.board(),key=require('node:crypto').generateKeyPairSync('ml-dsa-65').privateKey;
  const r=pilot.sign(b,key,'Example'),fp=require('node:crypto').createHash('sha256').update(JSON.stringify(r.pk)).digest('hex');
  const work=pilot.sign(b,key,r.id,b.jobs[0].id,'Practice submission for enrollment tests');
  assert.throws(()=>pilot.receive(work),/Enrollment required/);
  assert.throws(()=>pilot.verify({...r,id:'Other'}));
  assert.throws(()=>pilot.verify(pilot.sign({...b,realm:'other'},key,r.id)));
  assert.throws(()=>pilot.accept(r,r.id,'wrong'));
  pilot.accept(r,r.id,fp);
  assert.throws(()=>pilot.accept(r,r.id,fp),/already enrolled/);
  assert.throws(()=>pilot.receive({...work,text:'Modified practice report'}));
  pilot.receive(work);
  assert.throws(()=>pilot.receive(work),/EEXIST/);
  const l=openLedger(file,[],{existingOnly:true});
  assert.equal(l.status().enrolled,1);
  assert.equal(l.balances().find(x=>x.id===r.id).locked,10);
  l.close();
  console.log('PASS offline enrollment and signed submissions');
}finally{
  process.chdir(root);
  fs.rmSync(tmp,{recursive:true});
}
