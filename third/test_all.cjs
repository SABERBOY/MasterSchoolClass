"use strict";
// Use an unpacked Review/output directory or the project phase3 directory.
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const folder=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]);
const portable=fs.existsSync(path.join(folder,'NPC-Phase3.html'));
const cases=[
 ["index","","","check"],["gate","-Gate","","passes"],["decision","-Decision","","checks"],
 ["layers","-Robustness","sensitivity.html","receipt"],["joint","-Joint","joint.html","check"],
 ["arrival","-Arrival","","check"],["service","-Service","","check"]
];
assert(!fs.existsSync(out),'choose an unused output folder');
fs.mkdirSync(out,{recursive:true});
const results=[];
for (const [name,suffix,file,log] of cases){
 const src=path.join(folder,portable?'NPC-Phase3'+suffix+'.html':file);
 const temp=path.join(out,name);
 console.log("BEGIN",name,src);
 const r=spawnSync(process.execPath,[path.join(__dirname,'test_'+name+'.cjs'),src,temp,'--final'],
  {stdio:'inherit',windowsHide:true,timeout:300000});
 if(r.error)throw r.error;
 assert.equal(r.status,0,name);
 const data=JSON.parse(fs.readFileSync(path.join(temp,log+'.json'),'utf8'));
 assert.equal(data.length,4);
 assert.equal(new Set(data.map(x=>x.w)).size,4);
 results.push({name,portable,widths:data.map(x=>x.w)});
}
fs.writeFileSync(path.join(out,'summary.json'),JSON.stringify(results,null,2)+'\n');
console.log("COMPLETE",results.length,"viewers",results.reduce((a,z)=>a+z.widths.length,0),"cases");
