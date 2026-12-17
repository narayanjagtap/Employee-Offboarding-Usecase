const fs=require('fs'),path=require('path');
const dir=process.argv[2];let bad=0,n=0;
const dec=s=>s.replace(/&#x([0-9a-f]+);/gi,(m,h)=>String.fromCharCode(parseInt(h,16))).replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
for(const f of fs.readdirSync(dir).filter(f=>f.endsWith('.psw'))){
  const x=fs.readFileSync(path.join(dir,f),'utf8');
  const re=/<step><name>([^<]*)<\/name><type>ScriptValueMod<\/type>[\s\S]*?<jsScript_script>([\s\S]*?)<\/jsScript_script>/g;let m;
  while((m=re.exec(x))){n++;const src=dec(m[2]);try{new Function(src);}catch(e){bad++;console.log(f,dec(m[1]),e.message);}}
}
console.log('scripts',n,'syntax errors',bad);
