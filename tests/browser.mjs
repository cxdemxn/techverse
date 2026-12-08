import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
let chromium;
try{({chromium}=require('playwright'))}catch{({chromium}=await import(process.env.PLAYWRIGHT_MODULE||'/home/cxdemxn/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'))}
const base=process.env.BASE_URL||'http://127.0.0.1:8000';
const credentials=JSON.parse(await fs.readFile(process.env.CREDENTIALS_FILE||'shared/data/demo-credentials.json','utf8'));
const output=path.resolve('test-results');await fs.mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true});
const errors=[];
function assert(condition,message){if(!condition)throw new Error(message)}
async function makePage(viewport={width:1440,height:1000}){const page=await browser.newPage({viewport});page.on('pageerror',e=>errors.push(e.message));return page}
async function signIn(page,email,management=false){const c=credentials.find(c=>c.email===email);if(!management)await page.getByRole('button',{name:'Sign in',exact:true}).first().click();await page.getByLabel('Email address',{exact:true}).fill(c.email);await page.getByLabel('Password',{exact:true}).fill(c.password);await page.locator(management?'#management-login':'#auth-form').getByRole('button',{name:management?'Sign in to Management':'Sign in',exact:true}).click();await page.waitForTimeout(500)}
async function noOverflow(page,name){assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),name+' has horizontal overflow')}
try{
 const global=await makePage();await global.goto(base+'/techverse-global/');await global.getByRole('heading',{name:/Build with/}).waitFor();await global.screenshot({path:output+'/global-desktop.png',fullPage:true});
 await global.goto(base+'/techverse-global/#resources');await global.getByPlaceholder('Search by title').count();await global.locator('#search').fill('solar');assert(await global.locator('.resource-card').count()===1,'Resource search did not filter');await global.locator('#search').fill('no-matching-result');await global.getByRole('heading',{name:'No matching resources'}).waitFor();
 const housing=await makePage();await housing.goto(base+'/tg-housing/');await housing.getByRole('heading',{name:/Find your place/}).waitFor();await housing.screenshot({path:output+'/housing-desktop.png',fullPage:true});
 await housing.goto(base+'/tg-housing/#properties');await housing.locator('.property-card').first().waitFor();await housing.locator('[data-save="prop-1"]').click();await housing.locator('[data-save="prop-2"]').click();await housing.getByText('2 spaces in your shortlist').waitFor();await housing.locator('[data-detail="prop-3"]').click();await housing.getByRole('heading',{name:'Room availability'}).waitFor();await housing.getByRole('button',{name:'Close dialog'}).click();
 await signIn(housing,'amara@example.test');await housing.goto(base+'/tg-housing/#portal');await housing.getByRole('heading',{name:'Your home, Amara'}).waitFor();assert(!(await housing.locator('body').innerText()).includes('Kofi Mensah'),'Another tenant leaked into portal');await housing.screenshot({path:output+'/tenant-desktop.png',fullPage:true});
 const admin=await makePage();await admin.goto(base+'/tg-management/');await signIn(admin,'admin1@techverse.local',true);await admin.getByRole('heading',{name:/Overview/}).waitFor();await admin.screenshot({path:output+'/management-desktop.png',fullPage:true});
 for(const section of ['transactions','properties','events','tasks','reports','insights','audit','settings']){await admin.goto(base+'/tg-management/#'+section);await admin.locator('.workspace-content h1').waitFor();await noOverflow(admin,'Management '+section)}
 await admin.goto(base+'/tg-management/#transactions');await admin.locator('[data-transaction]').first().click();await admin.getByRole('heading',{name:'Transaction details'}).waitFor();await admin.getByRole('button',{name:'Close dialog'}).click();
 await admin.goto(base+'/tg-housing/#admin');await admin.getByRole('heading',{name:'Housing workspace'}).waitFor();
 // Exercise the real browser payment form, approval, and tenant receipt download.
 await housing.goto(base+'/tg-housing/#portal');await housing.getByRole('button',{name:'Submit a payment'}).click();
 const reference='BROWSER-'+Date.now();await housing.getByLabel('Payment reference').fill(reference);
 await housing.locator('input[name="evidence"]').setInputFiles({name:'test-evidence.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4\nBrowser workflow evidence')});
 await housing.getByRole('button',{name:'Submit for verification'}).click();await housing.getByText(reference,{exact:true}).waitFor();
 await admin.goto(base+'/tg-management/#transactions');await admin.locator('#tx-search').fill(reference);await admin.locator('[data-transaction]').click();await admin.getByRole('button',{name:'Approve payment',exact:true}).click();await admin.getByRole('checkbox').check();await admin.getByRole('button',{name:'Approve & issue receipt'}).click();await admin.getByRole('heading',{name:'Transactions'}).waitFor();
 await housing.reload();await housing.getByRole('heading',{name:'Your home, Amara'}).waitFor();const paymentRow=housing.getByRole('row').filter({hasText:reference});await paymentRow.getByText('Approved',{exact:true}).waitFor();
 const downloadPromise=housing.waitForEvent('download');await paymentRow.getByRole('link',{name:'Download'}).click();const receipt=await downloadPromise;await receipt.saveAs(output+'/verified-receipt.pdf');
 await admin.goto(base+'/tg-housing/#admin');await admin.getByRole('heading',{name:'Housing workspace'}).waitFor();const qrPromise=admin.waitForEvent('download');await admin.getByRole('link',{name:'Onboarding QR PDF'}).first().click();const qr=await qrPromise;await qr.saveAs(output+'/onboarding-qr.pdf');
 // A creator sees only their event workflow and cannot navigate into management.
 const creator=await makePage();await creator.goto(base+'/tg-housing/');await signIn(creator,'events1@techverse.local');await creator.goto(base+'/tg-housing/#admin');await creator.getByRole('heading',{name:'Event workspace'}).waitFor();assert(await creator.getByRole('heading',{name:'Properties & rooms'}).count()===0,'Creator sees housing administration');await creator.goto(base+'/tg-management/');await creator.getByText('This workspace requires a management account.',{exact:false}).waitFor();
 const mobile=await makePage({width:390,height:844});for(const app of ['techverse-global','tg-housing']){await mobile.goto(base+'/'+app+'/');await mobile.locator('.hero h1').waitFor();await noOverflow(mobile,app+' mobile');await mobile.screenshot({path:output+'/'+app+'-mobile.png',fullPage:true});await mobile.getByRole('button',{name:'Toggle navigation'}).click();assert(await mobile.locator('.desktop-nav.open').count()===1,'Mobile menu failed')}
 await mobile.goto(base+'/tg-management/');await signIn(mobile,'admin2@techverse.local',true);await mobile.locator('.workspace-content h1').waitFor();await noOverflow(mobile,'Management mobile');await mobile.screenshot({path:output+'/management-mobile.png',fullPage:true});await mobile.getByRole('button',{name:'Toggle sidebar'}).click();await mobile.locator('.side-nav').getByRole('link',{name:'Transactions'}).click();await mobile.getByRole('heading',{name:'Transactions'}).waitFor();await noOverflow(mobile,'Ledger mobile');
 assert(errors.length===0,'Browser errors: '+errors.join('\n'));console.log('PASS: three desktop apps, mobile layouts/navigation, search, basket, tenant isolation, management routes, creator boundaries; payment submission → admin approval → receipt download, QR PDF download; zero browser exceptions.');
}finally{await browser.close()}
