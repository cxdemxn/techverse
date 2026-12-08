import fs from 'node:fs/promises';
import { chromium } from '/home/cxdemxn/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
import { probe, app } from '/home/cxdemxn/.codex/skills/design-taste-frontend/scripts/lib/probe.mjs';
import { judge, judgeApp, APP_SKIP } from '/home/cxdemxn/.codex/skills/design-taste-frontend/scripts/lib/rules.mjs';
const base=process.env.BASE_URL||'http://127.0.0.1:8011';
const credentials=JSON.parse(await fs.readFile(process.env.CREDENTIALS_FILE||'/tmp/techverse-redesign-data/demo-credentials.json','utf8'));
const output='test-results/design';await fs.mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true});const errors=[],results=[];
try {
 for(const width of [1440,768,390]){
  const context=await browser.newContext({viewport:{width,height:900},reducedMotion:'reduce',serviceWorkers:'block'});const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
  for(const [product,routes] of [['techverse-global',['home','resources','about','products','services','community','events','contact']],['tg-housing',['home','properties','apartments','events','portal','requests']]]){
   for(const route of routes){await page.goto(`${base}/${product}/#${route}`);await page.locator('main').waitFor();await page.evaluate(()=>document.fonts.ready);await page.waitForTimeout(80);const check=await page.evaluate(()=>({overflow:document.documentElement.scrollWidth>innerWidth,h1:document.querySelectorAll('main h1').length,broken:[...document.images].filter(i=>i.complete&&!i.naturalWidth).map(i=>i.src)}));results.push({product,route,width,...check});if(['home','resources','properties','contact'].includes(route))await page.screenshot({path:`${output}/${product}-${route}-${width}.png`,fullPage:true});}
  }
  await page.goto(base+'/tg-management/');const c=credentials.find(c=>c.email==='admin1@techverse.local');await page.getByLabel('Email address',{exact:true}).fill(c.email);await page.getByLabel('Password',{exact:true}).fill(c.password);await page.locator('#management-login button[type=submit]').click();await page.locator('.workspace-content h1').waitFor();
  for(const route of ['home','transactions','properties','events','tasks','reports','insights','audit','settings']){await page.goto(base+'/tg-management/#'+route);await page.locator('.workspace-content h1').waitFor();await page.evaluate(()=>document.fonts.ready);await page.waitForTimeout(100);const metrics=await page.evaluate(probe),appMetrics=await page.evaluate(app);const findings=[...judge(metrics,{width}).filter(f=>!APP_SKIP.has(f.id)),...judgeApp(appMetrics,metrics,{width})];results.push({product:'tg-management',route,width,overflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),findings});await page.screenshot({path:`${output}/management-${route}-${width}.png`,fullPage:true});}
  await page.goto(base+'/tg-housing/#admin');await page.locator('main h1').waitFor();results.push({product:'housing-admin',width,overflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)});await page.screenshot({path:`${output}/housing-admin-${width}.png`,fullPage:true});
  await page.goto(base+'/tg-management/');await page.locator('.workspace-content h1').waitFor();await page.locator('#theme-toggle').click();await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:`${output}/management-dark-${width}.png`,fullPage:true});
  await context.close();
 }
 await fs.writeFile(output+'/report.json',JSON.stringify({results,errors},null,2));
 const broken=results.filter(r=>r.overflow||r.h1===0||r.broken?.length);console.log(JSON.stringify({screens:results.length,broken,errors,appFailures:results.flatMap(r=>(r.findings||[]).filter(f=>f.level==='FAIL').map(f=>({route:r.route,width:r.width,id:f.id,message:f.message})))},null,2));
 if(broken.length||errors.length)process.exitCode=1;
}finally{await browser.close()}
