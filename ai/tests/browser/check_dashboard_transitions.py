"""Optional local browser checks; requires Playwright, Chromium and Zircon on port 11200."""
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[3]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
 page=b.new_page(viewport={'width':1512,'height':1100}); errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.route('**/offline/viewer/**',lambda route: route.fulfill(status=200,body='<html></html>',content_type='text/html'))
 page.goto('http://127.0.0.1:11200/')
 page.set_content('<intellithings-live></intellithings-live>')
 page.add_script_tag(path=str(root/'ai/deployment/dashboard/intellithings-live.js'))
 page.evaluate('''() => {const e=document.querySelector('intellithings-live');e.setConfig({zircon_url:'http://127.0.0.1:11200/offline/viewer/?group=4eWQQeKTkgoW&project=QVlZelQ8Xb7m#vpr&id=intellithings-demo-overview'});
 e.hass={states:{'sensor.ai_summary_overall':{entity_id:'sensor.ai_summary_overall',state:'The home is comfortable. Kitchen ventilation is increasing to clear cooking fumes.',attributes:{ts:new Date().toISOString()}},'sensor.intellithings_action_history':{entity_id:'sensor.intellithings_action_history',state:'now',attributes:{entries:[{room:'kitchen',text:'AI actions · Kitchen fan: off → on',ts:new Date().toISOString()},{room:'office',text:'AI actions · Office light: on → off',ts:new Date().toISOString()}]}}}};}''')
 assert page.locator('intellithings-live #assessment').inner_text().startswith('The home')
 assert page.locator('intellithings-live .activity-item').count()==2
 assert page.locator('intellithings-live .room').count()==8
 assert page.locator('intellithings-live .kpis').count()==0
 page.wait_for_timeout(1000)
 page.set_viewport_size({'width':390,'height':844})
 assert page.locator('intellithings-live').evaluate('e=>e.shadowRoot.querySelector(".shell").scrollWidth') <= 390
 assert not errors,errors
 # Exercise the animation with real requestAnimationFrame timing and interruption.
 page.goto('http://127.0.0.1:11200/offline/viewer/test',wait_until='domcontentloaded')
 page.add_script_tag(path=str(root/'ai/deployment/zircon/demo-orbit.js'))
 page.evaluate('''() => {window.invalidations=0;window.intellithingsInvalidate=()=>invalidations++;const tex=v=>({image:{data:new Float32Array([1,2,3,v])},addEventListener(){}});window.a=tex(20);window.b=tex(30);intellithingsHeatmapTransition(a,b);}''')
 assert page.evaluate('b.image.data[3]') < 22
 page.wait_for_timeout(650)
 value=page.evaluate('b.image.data[3]');assert 21<value<29,value
 page.evaluate('''() => {window.c={image:{data:new Float32Array([1,2,3,15])},addEventListener(){}};intellithingsHeatmapTransition(b,c);}''')
 assert abs(page.evaluate('c.image.data[3]')-value)<1
 page.wait_for_timeout(1700)
 assert page.evaluate('c.image.data[3]')==15
 assert page.evaluate('invalidations')>20
 page.emulate_media(reduced_motion='reduce')
 page.evaluate('''() => {window.d={image:{data:new Float32Array([1,2,3,25])},addEventListener(){}};intellithingsHeatmapTransition(c,d);}''')
 assert page.evaluate('d.image.data[3]')==25
 print('HA desktop/mobile layout and heatmap blend/retarget/reduced-motion checks passed.')
 b.close()
