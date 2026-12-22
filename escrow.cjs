'use strict';
// Trusted local SQLite. The operator supplies only enrolled public keys.
// A hold encumbers the payer's balance until one final outcome.
module.exports=function escrow({db,sql,atomic,realm,verify,jobMessage,now,move,limit}){
  db.exec(`CREATE TABLE IF NOT EXISTS escrow(
    ref TEXT PRIMARY KEY, buyer TEXT NOT NULL, worker TEXT NOT NULL,
    amount INTEGER NOT NULL CHECK(amount BETWEEN 1 AND 25), terms TEXT NOT NULL,
    deadline INTEGER NOT NULL, created INTEGER NOT NULL, delivery TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK(status IN ('held','submitted','disputed','paid','refunded')));
    CREATE TABLE IF NOT EXISTS escrow_log(
      ref TEXT, action TEXT, stamp INTEGER, message BLOB, sig BLOB, other BLOB,
      PRIMARY KEY(ref,action));
    CREATE VIEW IF NOT EXISTS spending AS
      SELECT w.*,coalesce(h.n,0) reserved,w.balance-w.locked-coalesce(h.n,0) available
      FROM wallet w LEFT JOIN (SELECT buyer,sum(amount) n FROM escrow
      WHERE status IN ('held','submitted','disputed') GROUP BY buyer) h ON w.id=h.buyer;`);
  const get=ref=>sql('SELECT * FROM escrow WHERE ref=?').get(ref);
  function check(ok,why){if(!ok)throw Error(why)}
  function holdMessage(ref,buyer,worker,amount,terms,deadline,expires){
    jobMessage(ref,buyer,worker,amount,terms,expires);
    check(Number.isSafeInteger(deadline),'deadline');
    return Buffer.from(JSON.stringify(['AIN/4',realm,'hold',ref,buyer,worker,amount,terms,deadline,expires]));
  }
  function log(ref,action,t,msg,a,b=null){
    sql('INSERT INTO escrow_log VALUES(?,?,?,?,?,?)').run(ref,action,t,msg,a,b);
  }
  function hold(fields,b,w){
    check(Array.isArray(fields)&&fields.length===7,'fields');
    atomic(()=>{
      const msg=holdMessage(...fields),[ref,buyer,worker,n,terms,due,end]=fields,t=now();
      verify(buyer,msg,b);verify(worker,msg,w);
      check(t<end&&end<=t+90&&due>t&&due<=t+2592000,'deadline');
      check(!get(ref)&&!sql('SELECT ref FROM receipt WHERE ref=?').get('job:'+ref),'duplicate job');
      limit(buyer,n,t);
      check(sql('SELECT available FROM spending WHERE id=?').get(buyer).available>=n,'funds');
      sql('INSERT INTO escrow(ref,buyer,worker,amount,terms,deadline,created,status) VALUES(?,?,?,?,?,?,?,?)').run(ref,buyer,worker,n,terms,due,t,'held');
      log(ref,'hold',t,msg,b,w);
    });
  }
  function message(ref,op,actor,digest,end){
    const r=get(ref);
    check(r&&[r.buyer,r.worker].includes(actor),'participant');
    jobMessage(ref,r.buyer,r.worker,r.amount,r.terms,end);
    check(['submit','revise','resubmit','cancel','dispute','release','refund','expire'].includes(op),'operation');
    check(typeof digest==='string' && (['submit','resubmit','revise'].includes(op)?/^[0-9a-f]{96}$/.test(digest):digest===''),'digest');
    const revision=sql("SELECT message FROM escrow_log WHERE ref=? AND action='revise'").get(ref);
    const context=revision?[Buffer.from(revision.message).toString('base64')]:[];
    return Buffer.from(JSON.stringify(['AIN/4',realm,'escrow',ref,r.buyer,r.worker,r.amount,r.terms,r.deadline,r.status,r.delivery,op,actor,digest,end,...context]));
  }
  function act(fields,sig,other=null){
    check(Array.isArray(fields)&&fields.length===5,'fields');
    atomic(()=>{
      const msg=message(...fields),[ref,op,who,digest,end]=fields,r=get(ref),t=now();
      check(end>t&&end<=t+90,'expiry');
      verify(who,msg,sig);
      const buyer=who===r.buyer;
      check(!['paid','refunded'].includes(r.status),'closed');
      let state;
      if(op==='submit'){
        check(!buyer&&r.status==='held'&&!r.delivery&&t<r.deadline,'submission');
        state='submitted';
      }else if(op==='cancel'){
        check(r.status==='held','cancellation');
        verify(buyer?r.worker:r.buyer,msg,other);
        state='refunded';
      }else if(op==='revise'){
        check(buyer&&r.status==='submitted'&&t<r.deadline,'revision');
        check(!sql("SELECT 1 FROM escrow_log WHERE ref=? AND action='revise'").get(ref),'revision limit');
        state='held';
      }else if(op==='resubmit'){
        check(!buyer&&r.status==='held'&&r.delivery&&digest!==r.delivery&&t<r.deadline,'resubmission');
        state='submitted';
      }else if(op==='dispute'){
        check(r.status==='submitted'||(r.status==='held'&&r.delivery),'dispute');
        state='disputed';
      }else if(op==='expire'){
        check(r.status==='held'&&t>=r.deadline,'deadline');
        state='refunded';
      }else{
        if(r.status==='disputed')verify(buyer?r.worker:r.buyer,msg,other);
        else check(op==='release'?(buyer&&r.status==='submitted'):!buyer,'approval');
        state=op==='release'?'paid':'refunded';
      }
      sql('UPDATE escrow SET status=?,delivery=? WHERE ref=?').run(state,op==='revise'?r.delivery:digest||r.delivery,ref);
      log(ref,op,t,msg,sig,other);
      if(state==='paid')move(r.buyer,r.worker,r.amount,'job:'+ref,msg,sig,other,t);
    });
  }
  return {holdMessage,hold,message,act,get};
};
