// Dedicated interpreter. Never evaluate input as Python or request remote packages.
let ready;
async function boot() {
  const root = new URL('./', self.location.href).href;
  importScripts('./pyodide.js');
  const py = await loadPyodide({indexURL: root, stdout() {}, stderr() {}});
  await py.loadPackage(['jsonschema', 'sqlite3', 'cryptography']);
  const response = await fetch('./native.zip');
  if (!response.ok) throw Error('Installation incomplete');
  py.unpackArchive(await response.arrayBuffer(), 'zip', {extractDir:'/lab'});
  py.runPython(`
import sys, os
os.chdir('/lab')
sys.path[:0] = ['/lab/src', '/lab/mobile']
# Browser builds cannot publish, lock or administer provider files.
# Permit the transitive module import only. No lock operation can succeed.
import types
if sys.platform == 'emscripten':
    for unavailable in ('fcntl', 'resource', 'pwd', 'grp'):
        sys.modules[unavailable] = types.ModuleType(unavailable)
from bridge import call
`);
  return py.globals.get('call');
}
self.onmessage = async ({data}) => {
  let readyForData=false;
  try {
    ready ||= boot();
    const invoke = await ready;
    readyForData=true;
    const value = JSON.parse(invoke(JSON.stringify(data)));
    postMessage(value);
  } catch (problem) {
    if (!readyForData) console.error('Engine installation',String(problem).slice(-512));
    postMessage({error:'RESTART'});
  }
};
