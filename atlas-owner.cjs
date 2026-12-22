// ATLAS v4 | Offline test credits only | Node 24.24: node atlas-owner.cjs
// Import openLedger(path, roster) for persistence. The operator supplies a trusted
// Map of stable agent IDs to ML-DSA-65 public keys. Never accept a roster from a caller.
// Keep private keys in separate signers. Demo keys are ephemeral. No networking.
// SQLite is trusted, readable local storage. No protection from a compromised host,
// snapshot rollback or duplicate identities issued by the operator. Local test escrow only. No fees.
'use strict';
const c = require('node:crypto');
const {DatabaseSync} = require('node:sqlite');
const assert = require('node:assert/strict');
const RESERVE=1_000_000_000;
const CAP = 1_000_000_000_000;
// Fresh v4 database only. Milestone counts enrolled wallets, not independent owners.
function phase(count){
  return {enrolled:count,reviewDue:count>=10000000,feeAIN:0,purchases:false,withdrawals:false};
}
const now = () => Math.floor(Date.now()/1000);
function check(ok,msg){ if(!ok) throw Error(msg); }
function openLedger(path,roster,{existingOnly=false}={}){
  const trusted = new Map();
  for(const [id,key] of roster){
    check(typeof id==='string' && /^[A-Za-z][A-Za-z0-9_-]{0,47}$/.test(id) &&
      !['treasury','founder'].includes(id.toLowerCase()) && key.type==='public' && key.asymmetricKeyType==='ml-dsa-65','roster');
    trusted.set(id,key);
  }
  if(existingOnly && !require('node:fs').statSync(path).isFile())throw Error('Missing ledger');
  const db=new DatabaseSync(path);
  const sql=s=>db.prepare(s);
  function atomic(fn){
    db.exec('BEGIN IMMEDIATE');
    try{
      const result=fn();
      check(sql('SELECT sum(balance) n FROM wallet').get().n===CAP,'supply');
      check(sql("SELECT count(*) n FROM wallet WHERE id='Founder' AND locked=? AND balance=?").get(RESERVE,RESERVE).n===1,'reserve');
      db.exec('COMMIT');
      return result;
    } catch(e){ db.exec('ROLLBACK'); throw e; }
  }
  db.exec('PRAGMA busy_timeout=5000; PRAGMA synchronous=FULL;');
  atomic(()=>{
    const version=sql('PRAGMA user_version').get().user_version;
    if(existingOnly){
      check(version===4 && sql('SELECT realm FROM network WHERE singleton=1').get()?.realm &&
        sql("SELECT count(*) n FROM wallet WHERE id IN ('Treasury','Founder')").get().n===2 &&
        sql('SELECT sum(balance) n FROM wallet').get().n===CAP,'Invalid existing ledger');
      return;
    }
    check(version===4 || (version===0 && !sql("SELECT name FROM sqlite_master WHERE type='table'").get()),'use a new v4 database');
    db.exec(`
      PRAGMA user_version=4;
      CREATE TABLE IF NOT EXISTS network(singleton INTEGER PRIMARY KEY CHECK(singleton=1),realm TEXT NOT NULL) STRICT;
      CREATE TABLE IF NOT EXISTS wallet(id TEXT PRIMARY KEY,pk TEXT UNIQUE NOT NULL,
        locked INTEGER NOT NULL CHECK(((id='Founder' AND locked=1000000000 AND balance=locked) OR (id!='Founder' AND locked IN (0,10))) AND locked<=balance), balance INTEGER NOT NULL CHECK(balance BETWEEN 0 AND 1000000000000)) STRICT;
      CREATE TABLE IF NOT EXISTS receipt(ref TEXT PRIMARY KEY,payer TEXT NOT NULL,
        amount INTEGER NOT NULL,stamp INTEGER NOT NULL,message BLOB NOT NULL,
        proof BLOB NOT NULL,workerProof BLOB) STRICT;`);
    if(!sql('SELECT realm FROM network').get()){
      sql('INSERT INTO network VALUES(1,?)').run(c.randomUUID());
      sql("INSERT INTO wallet VALUES('Treasury','reserved',0,?)").run(CAP-RESERVE);
      sql("INSERT INTO wallet VALUES('Founder','owner-reserve',?,?)").run(RESERVE,RESERVE);
    }
  });
  const realm=sql('SELECT realm FROM network').get().realm;
  const wallet=id=>sql('SELECT * FROM wallet WHERE id=?').get(id);
  function keyOf(id){
    const key=trusted.get(id);
    check(key,'unregistered identity');
    return key.export({format:'der',type:'spki'}).toString('base64');
  }
  function verify(id,msg,sig){
    check(Buffer.isBuffer(sig)&&sig.length===3309&&c.verify(null,msg,trusted.get(id),sig),'signature');
  }
  function move(from,to,n,ref,msg,sig,other,t){
    check(sql('SELECT available FROM spending WHERE id=?').get(from).available>=n,'funds');
    check(sql('UPDATE wallet SET balance=balance-? WHERE id=? AND balance-locked>=?').run(n,from,n).changes,'funds');
    check(sql('UPDATE wallet SET balance=balance+? WHERE id=?').run(n,to).changes,'recipient');
    sql('INSERT INTO receipt VALUES(?,?,?,?,?,?,?)').run(ref,from,n,t,msg,sig,other);
  }
  const joinMessage=id=>Buffer.from(JSON.stringify(['AIN/4',realm,'join',id,keyOf(id),10]));
  function join(id,sig){
    const pk=keyOf(id), msg=joinMessage(id);
    verify(id,msg,sig);
    atomic(()=>{
      check(!wallet(id)&&!sql('SELECT id FROM wallet WHERE pk=?').get(pk),'already enrolled');
      sql('INSERT INTO wallet VALUES(?,?,0,0)').run(id,pk);
      move('Treasury',id,10,'join:'+id,msg,sig,null,now());
      sql('UPDATE wallet SET locked=10 WHERE id=?').run(id);
    });
  }
  // Both parties sign the same completed job. digest is SHA-384 of the delivered file.
  function jobMessage(ref,from,to,amount,digest,expires){
    check(typeof ref==='string'&&/^[a-zA-Z0-9_-]{1,80}$/.test(ref),'reference');
    check(from!==to && wallet(from)?.pk===keyOf(from)&&wallet(to)?.pk===keyOf(to),'participants');
    check(Number.isSafeInteger(amount)&&amount>0&&amount<=25,'amount');
    check(typeof digest==='string'&&/^[a-f0-9]{96}$/.test(digest),'digest');
    check(Number.isSafeInteger(expires),'expiry');
    return Buffer.from(JSON.stringify(['AIN/4',realm,'job',ref,from,to,amount,digest,expires]));
  }
  function transferMessage(ref,from,to,n,end){
    jobMessage(ref,from,to,n,'0'.repeat(96),end);
    return Buffer.from(JSON.stringify(['AIN/4',realm,'transfer',ref,from,to,n,end]));
  }
  function settle(fields,payerSig,workerSig,direct=false){
    check(Array.isArray(fields)&&fields.length===6,'fields');
    const [ref,from,to,n,digest,end]=fields;
    atomic(()=>{
      const msg=direct?transferMessage(ref,from,to,n,end):jobMessage(ref,from,to,n,digest,end);
      verify(from,msg,payerSig);
      if(!direct) verify(to,msg,workerSig);
      const prefix=direct?'transfer:':'job:';
      const t=now();
      check(end>t&&end<=t+90,'expiry');
      check(!sql('SELECT ref FROM receipt WHERE ref=?').get(prefix+ref),'duplicate job');
      check(direct||!escrow.get(ref),'reserved job');
      limit(from,n,t);
      move(from,to,n,prefix+ref,msg,payerSig,workerSig,t);
    });
  }
  function transfer(fields,sig){
    check(Array.isArray(fields)&&fields.length===5,'fields');
    const [ref,from,to,n,end]=fields;
    settle([ref,from,to,n,null,end],sig,null,true);
  }
  function limit(from,n,t){
    const spent=sql('SELECT coalesce(sum(amount),0) n FROM receipt WHERE payer=? AND stamp>?').get(from,t-86400).n;
    const pending=sql('SELECT reserved FROM spending WHERE id=?').get(from).reserved;
    check(spent+pending+n<=40,'daily limit');
  }
  const escrow=require('./escrow.cjs')({db,sql,atomic,realm,verify,jobMessage,now,move,limit});
  function snapshot(){
    return atomic(()=>({
      time:new Date().toISOString(),
      wallets:sql('SELECT id,balance,locked,available,reserved FROM spending ORDER BY balance DESC').all(),
      events:sql('SELECT ref,payer,amount,stamp,message FROM receipt ORDER BY rowid DESC').all().map(r=>{
        const m=JSON.parse(Buffer.from(r.message).toString());
        return [new Date(r.stamp*1000).toISOString(),r.ref,r.payer,m[2]==='join'?m[3]:m[5],r.amount];
      })
    }));
  }
  return {escrow,snapshot,joinMessage,join,jobMessage,settle:(f,p,w)=>settle(f,p,w),transferMessage,transfer,
    status:()=>phase(sql("SELECT count(*) n FROM wallet WHERE id NOT IN ('Treasury','Founder')").get().n),
    balances:()=>sql('SELECT id,balance,locked,available,reserved FROM spending ORDER BY id').all(),close:()=>db.close()};
}
module.exports={openLedger};
if(require.main===module){
  const fs=require('node:fs'),path=require('node:path');
  if(!process.argv.includes('--test')){
    const ledger=openLedger(path.join(__dirname,'atlas-v4.sqlite'),new Map());
    try{fs.writeFileSync(path.join(__dirname,'atlas-owner.html'),report(ledger.snapshot(),false));}
    finally{ledger.close();}
    console.log('Open atlas-owner.html. Run again to refresh the snapshot.');
    return;
  }
  const dir=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'ain-'));
  const file=path.join(dir,'demo.db');
  const keys=new Map(['Atlas','Scout','Nova'].map(id=>[id,c.generateKeyPairSync('ml-dsa-65')]));
  const roster=new Map([...keys].map(([id,k])=>[id,k.publicKey]));
  roster.set('Alias',roster.get('Atlas'));
  const sign=(id,m)=>c.sign(null,m,keys.get(id).privateKey);
  let l=openLedger(file,roster);
  try{
    for(const id of keys.keys()) l.join(id,sign(id,l.joinMessage(id)));
    console.table(l.balances());
    const hash=c.createHash('sha384').update('sample work').digest('hex');
    assert.deepEqual(l.status(),phase(3));
    assert.equal(phase(9999999).reviewDue,false);
    assert.deepEqual(phase(10000000),{enrolled:10000000,reviewDue:true,feeAIN:0,purchases:false,withdrawals:false});
    function send(ref,from,to,n){
      const f=[ref,from,to,n,now()+60];
      return [f,sign(from,l.transferMessage(...f))];
    }
    assert.throws(()=>l.transfer(...send('locked','Atlas','Scout',1)),/funds/);
    assert.throws(()=>l.settle(...signed(['locked','Atlas','Nova',1,hash,now()+60])),/funds/);
    // Test fixture only: simulate prior work funded from treasury in this disposable DB.
    l.close();
    const fixture=new DatabaseSync(file);
    fixture.exec("BEGIN; UPDATE wallet SET balance=balance-16 WHERE id='Treasury'; UPDATE wallet SET balance=balance+4 WHERE id='Atlas'; UPDATE wallet SET balance=balance+12 WHERE id='Scout'; COMMIT;");
    fixture.close();
    l=openLedger(file,roster);
    const job=['task-1','Atlas','Scout',4,hash,now()+60];
    function signed(j){const m=l.jobMessage(...j);return [j,sign(j[1],m),sign(j[2],m)];}
    const tx=signed(job);
    l.settle(...tx);
    l.close(); l=openLedger(file,roster);
    const sent=send('free','Scout','Nova',3);
    l.transfer(...sent);
    const before=l.balances();
    reject(()=>l.transfer(...sent),/duplicate/);
    reject(()=>l.transfer([ ...sent[0].slice(0,3),4,sent[0][4] ],sent[1]),/signature/);
    reject(()=>l.transfer(...send('excess','Nova','Atlas',4)),/funds/);
    assert.deepEqual(before.map(x=>x.available),[0,0,3,13,CAP-RESERVE-46]);
    function reject(fn,re){ assert.throws(fn,re);assert.deepEqual(l.balances(),before); }
    reject(()=>l.join('Atlas',sign('Atlas',l.joinMessage('Atlas'))),/already enrolled/);
    reject(()=>l.join('Alias',sign('Atlas',l.joinMessage('Alias'))),/already enrolled/);
    reject(()=>l.joinMessage('Unknown'),/unregistered/);
    reject(()=>l.settle(...tx),/duplicate job/);
    reject(()=>l.settle(job,tx[2],tx[1]),/signature/);
    reject(()=>l.settle(job,tx[1],tx[1]),/signature/);
    const change=(i,x)=>job.map((v,k)=>k===i?x:v);
    reject(()=>l.settle(change(3,5),tx[1],tx[2]),/signature/);
    reject(()=>l.settle(change(4,'0'.repeat(96)),tx[1],tx[2]),/signature/);
    reject(()=>l.settle(...signed(change(5,now()-1))),/expiry/);
    for(const n of [0,-1,1.2,26]) reject(()=>signed(change(3,n)),/amount/);
    reject(()=>l.settle(...signed(['task-2','Atlas','Nova',7,hash,now()+60])),/funds/);
    assert.deepEqual(before.map(x=>x.balance),[10,RESERVE,13,23,CAP-RESERVE-46]);
    console.table(before);
    for(let i=0;i<3;i++){
      for(const [from,to] of [['Scout','Nova'],['Nova','Scout']])
        l.settle(...signed(['limit'+i+from,from,to,10,hash,now()+60]));
    }
    reject(()=>l.settle(...signed(['over','Scout','Nova',8,hash,now()+60])),/daily limit/);
    assert.throws(()=>l.joinMessage('Founder'),/unregistered/);
    const snap=l.snapshot();
    assert.equal(snap.events.length,11);
    assert.equal(snap.wallets.find(w=>w.id==='Founder').available,0);
    fs.writeFileSync('atlas-example.html',report(snap,true));
    console.log('PASS: grants, restart, job payments, fixed supply and locked grants, free transfers, milestone checks.');
  }finally{l.close();fs.unlinkSync(file);fs.rmdirSync(dir);}
}

function report({time,wallets,events},demo){
 const f=n=>n.toLocaleString('en-US');
 const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
 const table=(headers,rows)=>'<div><table><tr>'+headers.map(h=>'<th>'+h+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+esc(typeof v==='number'?f(v):v)+'</td>').join('')+'</tr>').join('')+'</table></div>';
 const count=wallets.length-2;
 const card=(label,v)=>'<article>'+label+'<strong>'+v+'</strong></article>';
 return `<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>ATLAS | Owner</title>
<style>body{background:#0b1522;color:#edf5ff;font:16px/1.6 system-ui;max-width:1100px;margin:auto;padding:5%}header{color:#70edcd;letter-spacing:2px;font-weight:bold}h1{font-size:clamp(28px,5vw,46px);margin:18px 0 0}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}article,div{background:#142439;border-radius:12px;padding:18px;overflow:auto}article,p,th{color:#abc2d7}strong{display:block;color:#70edcd;font-size:23px}th,td{text-align:right;padding:10px;border-bottom:1px solid #284059;white-space:nowrap}th:first-child,td:first-child{text-align:left}table{width:100%;font-variant-numeric:tabular-nums}h2{margin-top:32px}</style>
<header>ATLAS / ${demo?'SIMULATED EXAMPLE':'OWNER SNAPSHOT'} / OFFLINE</header>
<h1>AIN ledger</h1><p>${time} · Test credits only · No live agents connected</p>
<section>${card('Founder reserve · locked',f(RESERVE))}${card('Treasury',f(wallets.find(w=>w.id==='Treasury').balance))}${card('Total supply · checked',f(CAP))}${card('Enrolled wallets',f(count))}${card('Payments · zero fees',f(events.length-count))}${card('10 million review',phase(count).reviewDue?'Due':'Pending')}</section>
<h2>Wallet ownership</h2>${table(['Account','Total AIN','Locked','Unlocked'],wallets.map(w=>[w.id,w.balance,w.locked,w.available]))}
<h2>Activity</h2>${events.length?table(['Time UTC','Reference','From','To','AIN'],events):'<p>No registrations or payments yet.</p>'}
<p>${demo?'Example includes 16 AIN of simulated prior earnings funded directly from the treasury before payment tests.':'Opening balances include the founder reserve and treasury.'} Purchases and withdrawals are disabled. The founder reserve has no spending key.</p>
<h2>Monitoring coverage</h2><p>Local ledger snapshot only. Run node atlas-owner.cjs again to refresh. Agent uptime, messages, job execution and rejected requests are not tracked here. Keep this file and the database private.</p>`;
}

