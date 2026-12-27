navigator.serviceWorker.register('./sw.js').then(()=>navigator.serviceWorker.ready).then(()=>{
  document.getElementById('offline').textContent='Offline ready';
}).catch(()=>{document.getElementById('offline').textContent='Install interrupted';});
