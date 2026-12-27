// Encrypted snapshots. One compare-and-swap transaction advances the generation.
// No extractable keys, server, background upload, cookies or external storage.
const Vault = (() => {
  const utf8 = new TextEncoder();
  const b64 = data => {
    const bytes = new Uint8Array(data);
    let s = '';
    for(let i=0;i<bytes.length;i+=8192) s+=String.fromCharCode(...bytes.subarray(i,i+8192));
    return btoa(s);
  };
  const decode = str => Uint8Array.from(atob(str), c=>c.charCodeAt(0));
  const random = count => b64(crypto.getRandomValues(new Uint8Array(count)));
  const tag = (salt,id)=>utf8.encode('mtglab/1/'+salt+'/'+id);
  let db;
  async function open() {
    if(db) return;
    db = await new Promise((resolve,reject)=>{
      const req = indexedDB.open('mtglab-private',1);
      req.onupgradeneeded = ()=>req.result.createObjectStore('vault');
      req.onerror = req.onblocked = ()=>reject(Error('STORAGE'));
      req.onsuccess = ()=>resolve(req.result);
    });
    db.onversionchange = ()=>{db.close(); db=null;};
  }
  async function access(save,expected=null,fn=null) {
    await open();
    return new Promise((resolve,reject)=>{
      const tx=db.transaction('vault',save?'readwrite':'readonly');
      const table=tx.objectStore('vault'), get=table.get('active');
      let reason='STORAGE';
      get.onsuccess=()=>{
        if(!save) return;
        if((get.result?.id || null)!==expected) {reason='STALE';tx.abort();return;}
        fn(table,get.result);
      };
      tx.oncomplete=()=>resolve(get.result);
      tx.onabort=()=>reject(Error(reason));
    });
  }
  async function key(password,salt) {
    const raw=await crypto.subtle.importKey('raw',utf8.encode(password),'PBKDF2',false,['deriveKey']);
    return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',salt:decode(salt),iterations:600000},
      raw,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
  }
  async function unlock(password,record) {
    if(!record) {
      if(password.length<12) throw Error('SHORT');
      const salt=random(16);
      return {salt,key:await key(password,salt),id:null};
    }
    try {
      const {salt,id,iv,body,version}=record;
      if(version!==1 || decode(salt).length!==16 || decode(iv).length!==12 ||
          decode(id).length!==16 || body.length>24000000) throw Error();
      const k=await key(password,salt);
      const clear=await crypto.subtle.decrypt({name:'AES-GCM',iv:decode(iv),additionalData:tag(salt,id)},
        k,decode(body));
      const state=JSON.parse(new TextDecoder().decode(clear));
      if(state.schema!==1 || !Array.isArray(state.saved) || !state.library) throw Error();
      return {id,key:k,salt,state};
    } catch {throw Error('LOCKED');}
  }
  async function save(session,state) {
    const {id:old,key,salt}=session, id=random(16), iv=random(12);
    const clear=utf8.encode(JSON.stringify(state));
    if(clear.length>16000000) throw Error('STORAGE');
    const body=b64(await crypto.subtle.encrypt({name:'AES-GCM',iv:decode(iv),
      additionalData:tag(salt,id)},key,clear));
    await access(true,old,(table)=>table.put({id,salt,iv,version:1,body},'active'));
    session.id=id;
    session.state=state;
  }
  return {read:()=>access(false),unlock,save,erase:id=>access(true,id,table=>table.delete('active'))};
})();
