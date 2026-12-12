"""Optional browser regression: requires Playwright and /usr/bin/chromium."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[3]
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1512,'height':982})
 names=['Master bedroom','Second bedroom','Living room','Kitchen','Bathroom','Garage','Office','Laundry']
 page.set_content('<style>body{margin:0}.anchor{position:absolute;width:240px}.css-lq8mad{height:80px}</style>'+''.join(f'<div class="anchor" id="room-{i}" style="left:{400+i%2*400}px;top:{170+i*65}px"><div class="css-lq8mad"><div>AI requests · {name} fan: off → on</div></div></div>' for i,name in enumerate(names)))
 page.add_style_tag(path=str(root/'ai/deployment/zircon/demo-cards.css'))
 page.add_script_tag(path=str(root/'ai/deployment/zircon/demo-cards.js'))
 page.wait_for_timeout(600)
 def inspect():
  return page.evaluate('''() => {
   const paths=[...document.querySelectorAll('.demo-callout-lines g')].filter(g=>g.style.display!=='none').map(g=>g.querySelector('path'));
   const lines=paths.map(path=>{const length=path.getTotalLength();return Array.from({length:65},(_,i)=>{const p=path.getPointAtLength(length*i/64);return [p.x,p.y]})});
   const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
   let crossings=0;
   for(let i=0;i<lines.length;i++)for(let j=i+1;j<lines.length;j++){
    for(let k=1;k<lines[i].length;k++)for(let l=1;l<lines[j].length;l++){
     const [a,b,c,d]=[lines[i][k-1],lines[i][k],lines[j][l-1],lines[j][l]];
     if(cross(a,b,c)*cross(a,b,d)<0&&cross(c,d,a)*cross(c,d,b)<0)crossings++;
    }
   }
   const logo=document.querySelector('.demo-brand').getBoundingClientRect();
   const overlap=[...document.querySelectorAll('.demo-compact')].some(e=>{const r=e.getBoundingClientRect();return r.left<logo.right&&r.right>logo.left&&r.top<logo.bottom&&r.bottom>logo.top});

   return {cards:[...document.querySelectorAll('.demo-compact')].filter(e=>e.getBoundingClientRect().height).length,lines:lines.length,crossings,overlap,curved:paths.every(p=>p.getAttribute("d").includes(" C "))};
  }''')
 for angle in [0,90,180,270]:
  page.evaluate('''angle => {document.querySelectorAll('.anchor').forEach((e,i)=>{const t=(i*45+angle)*Math.PI/180;e.style.left=(636+270*Math.cos(t))+'px';e.style.top=(400+220*Math.sin(t))+'px';})}''',angle)
  page.wait_for_timeout(600)
  result=inspect()
  print(angle,result,flush=True)
  assert result['cards']==8 and result['crossings']==0 and not result['overlap'] and result['curved']
 page.set_viewport_size({'width':390,'height':844})
 page.wait_for_timeout(600)
 print('Narrow layout:',inspect(),flush=True)
 assert not inspect()['overlap']
 assert inspect()['crossings']==0
 page.locator('#room-0 .css-lq8mad > div').evaluate("e=>e.textContent='AI actions · Master bedroom temperature: 24°C → 22°C'")
 page.wait_for_timeout(100)
 assert page.locator('.demo-card-dock[data-room=master-bedroom] .demo-action-icon').get_attribute('src') == 'icons/speed.svg'
 assert 'requested' not in page.locator('.demo-card-dock[data-room=master-bedroom] .demo-compact').inner_text().lower()
 # Updating text must create a fade; reduced-motion must suppress it.
 page.locator('#room-0 .css-lq8mad > div').evaluate("e=>e.textContent='AI requests · Master bedroom fan: on → off'")
 page.wait_for_timeout(50)
 assert page.locator('.demo-card-dock[data-room=master-bedroom] .demo-compact').evaluate('e=>e.getAnimations().length') > 0
 page.wait_for_timeout(550)
 page.emulate_media(reduced_motion='reduce')
 page.locator('#room-0 .css-lq8mad > div').evaluate("e=>e.textContent='AI requests · Master bedroom fan: off → on'")
 page.wait_for_timeout(50)
 assert page.locator('.demo-card-dock[data-room=master-bedroom] .demo-compact').evaluate('e=>e.getAnimations().length') == 0
 assert page.locator('.demo-details-hint').count() == 0
 # Source projection jitter must not move the docked card or write source transforms.
 page.set_viewport_size({'width':1512,'height':982})
 page.wait_for_timeout(600)
 before=page.locator('.demo-card-dock[data-room=master-bedroom]').bounding_box()
 for offset in [1,-1,1,-1]:
  page.locator('#room-0').evaluate('(e,dx)=>e.style.left=(parseFloat(e.style.left)+dx)+"px"',offset)
  page.wait_for_timeout(50)
 after=page.locator('.demo-card-dock[data-room=master-bedroom]').bounding_box()
 assert abs(before['x']-after['x']) < 1 and abs(before['y']-after['y']) < 1
 assert page.locator('#room-0').evaluate('e=>e.style.translate') == ''
 # Inactive and removed native anchors leave a stationary, fading exit overlay.
 page.emulate_media(reduced_motion='no-preference')
 page.locator('#room-0 .css-lq8mad > div').evaluate("e=>e.textContent='No active alert'")
 page.wait_for_timeout(50)
 assert page.locator('.demo-card-exit').count() == 1
 start=page.locator('.demo-card-exit').bounding_box()
 page.wait_for_timeout(80)
 end=page.locator('.demo-card-exit').bounding_box()
 assert abs(start['x']-end['x']) < 1 and abs(start['y']-end['y']) < 1
 page.wait_for_timeout(300)
 assert page.locator('.demo-card-exit').count() == 0
 page.locator('#room-1').evaluate('e=>e.remove()')
 page.wait_for_timeout(50)
 assert page.locator('.demo-card-exit').count() == 1
 page.wait_for_timeout(300)
 assert page.locator('.demo-card-exit').count() == 0
 browser.close()
