const fs=require('fs'),path=require('path');
const dir=process.argv[2];let bad=0,n=0,thrown=0;
const dec=s=>s.replace(/&#x([0-9a-f]+);/gi,(m,h)=>String.fromCharCode(parseInt(h,16))).replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
const body=JSON.stringify({run_id:"run-1",items:[{account_id:"a1",user_principal_name:"r@x",sign_in_allowed:false}],data:[{exit_id:"EX1",employee_name:"Rahul",notice_period_completed:true}],
 result:[{sys_id:"s1",number:"RITM1",state:"approved",install_status:"6",comments:"SF-DEMO: Laptop",asset_tag:"SFD-10482-1"}],value:[{id:"d1",deviceName:"LT",managedDeviceOwnerType:"company"}],
 holds:[{hold_id:"H1"}],has_active_hold:true,resources:[{resource_id:"m1",preservation_state:"VERIFIED"}],all_verified:true,final_payment_status:"PAID",payment_stage:"PAID",settlement_amount:"123456.5",currency:"INR",
 access_token:"t",clearance:{clearance_id:"C1"},Employee_ID:"EMP-10482",Ticket_Number:"RITM1",Security_Summary:{a:1},task_id:"h1",status:"APPROVED",title:"T",role:"HR"});
const vars={P_Case_ID:"OFF-1",P_Employee_ID:"EMP-10482",P_Exit_ID:"EX1",P_Orchestrator_BaseURL:"http://o/",P_SN_Instance_URL:"https://sn/",P_SN_Ticket_Table:"sc_req_item",SF_Current_Stage:"W2_S1_Security_Containment",P_Checkpoint:"3",P_Template_ID:"T4_DEVICE_HANDOVER_PENDING",P_Once_Key:"T4_Sent_For",P_Once_Value:"Laptop"};
for(const f of fs.readdirSync(dir).filter(f=>f.endsWith('.psw'))){
  const x=fs.readFileSync(path.join(dir,f),'utf8');
  const re=/<step><name>([^<]*)<\/name><type>ScriptValueMod<\/type>[\s\S]*?<jsScript_script>([\s\S]*?)<\/jsScript_script><\/jsScript><\/jsScripts><fields>([\s\S]*?)<\/fields>/g;let m;
  while((m=re.exec(x))){n++;const src=dec(m[2]),name=dec(m[1]);
    const outs=[...m[3].matchAll(/<name>([^<]*)<\/name>/g)].map(a=>dec(a[1]));
    const scope=new Proxy({getVariable:(k,d)=>vars[k]??d,getPSVariable:(k,d)=>k=="SF_Security_Summary"?'{"a":1}':(k=="SF_Stage_Failed"?"N":"x"),
      JSON,parseInt,parseFloat,String,encodeURIComponent,eval,Array,Object,Math},{has:(t,k)=>!(typeof k==='string'&&k.startsWith('__')),get:(t,k)=>{if(k in t)return t[k];if(k===Symbol.unscopables)return undefined;
        const s=String(k);if(/_status$/.test(s))return "200";if(/_body$/.test(s))return body;if(s.startsWith('f_'))return "v";return globalThis[k];}});
    const out={};
    try{ (new Function('scope','__o',`with(scope){ ${src}\n; ${outs.map(o=>`__o[${JSON.stringify(o)}]=(typeof ${o}==="undefined")?undefined:${o};`).join('')} }`))(scope,out);}
    catch(e){thrown++;console.log('THROW',f,name,String(e).slice(0,120));continue;}
    for(const o of outs){const v=out[o];if(/^f_(evt|body_|ctx_[a-z]|result)/.test(o)&&v!=null){try{JSON.parse(v)}catch(e){bad++;console.log('BADJSON',f,name,o,String(v).slice(0,80))}}}
  }}
console.log('scripts',n,'threw',thrown,'bad json',bad);
