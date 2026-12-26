'use strict';
// Deterministic local build. No third-party dependency or runtime eval.
const fs=require('node:fs');
const path=require('node:path');
const base=path.resolve(__dirname,'..');
const files=['index.cjs',...fs.readdirSync(path.join(base,'src')).filter(x=>x.endsWith('.cjs'))
  .sort().map(x=>'src/'+x),'examples/demo.cjs','examples/discovery.cjs','examples/organization.cjs','examples/budget.cjs'];
const parts=files.map(file=>{
  const source=fs.readFileSync(path.join(base,file),'utf8').replace(/require\('(\.[^']*)'\)/g,(_,spec)=>{
    let id=path.posix.normalize(path.posix.join(path.posix.dirname(file),spec));
    if(id==='.') id='index.cjs';
    if(!files.includes(id)) throw Error(id);
    return 'internal('+JSON.stringify(id)+')';
  }).replaceAll('require.main===module','require.main===entry');
  return JSON.stringify(file)+':function(module,internal,entry){\n'+source+'\n}';
});
const output=["'use strict';",
  '// IDDCD 3.0.0-alpha.4 | Node.js | run directly for demo or require for API.',
  '// Dynamics derived from IDDCD 2.1. See the source package for tests and experimental boundaries.',
  'const factories={'+parts.join(',\n')+'};','const cache=new Map();',
  'function internal(id){',
  '  if(!cache.has(id)){',
  '    const unit={exports:{}};',
  '    cache.set(id,unit);',
  '    factories[id](unit,internal,module);',
  '  }',
  '  return cache.get(id).exports;',
  '}',
  "module.exports=internal('index.cjs');",
  "if(require.main===module)internal('examples/budget.cjs');",''].join('\n');
const out=process.argv[2]||path.join(base,'dist','IDDCD-3.0-alpha.4.cjs');
fs.mkdirSync(path.dirname(out),{recursive:true});
fs.writeFileSync(out,output);
