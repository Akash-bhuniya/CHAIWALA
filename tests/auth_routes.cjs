const assert=require('node:assert/strict');
const ts=require('typescript'),fs=require('fs'),vm=require('vm');
const exportsObj={};vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/authRoutes.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText,{exports:exportsObj});
const {readAuthRoute,authPath,dashboardPath}=exportsObj;
for(const role of ['Public','Chaiwala','Admin']){for(const register of [false,true]){const r=readAuthRoute(authPath(role,register));assert.equal(r.role,role);assert.equal(r.page,'form');assert.equal(r.register,register&&role!=='Admin');}assert.equal(readAuthRoute(dashboardPath(role)).role,role);}
assert.equal(readAuthRoute('/business').page,'form');assert.equal(readAuthRoute('/business/').role,'Chaiwala');assert.equal(readAuthRoute('/').page,'welcome');for(let i=1;i<=4;i++)assert.equal(readAuthRoute('/onboarding/'+i).slide,i-1);console.log('Auth route assertions passed');
