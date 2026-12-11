"""Optional browser regression for action explanations and hidden redundant overview."""
from pathlib import Path
from playwright.sync_api import sync_playwright
root = Path(__file__).resolve().parents[3]
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium', headless=True, args=['--no-sandbox'])
    page = browser.new_page(viewport={'width':1512, 'height':982}, reduced_motion='reduce')
    page.set_content('''<div style="position:absolute;left:600px;top:300px"><div class="css-lq8mad" id="actions"><div>AI actions · Kitchen fan: off → on</div></div></div>
    <div><div class="css-lq8mad" id="home"><div>Home AI</div><div>The home is comfortable.</div><div>9:01 PM EST</div></div></div>''')
    page.add_style_tag(path=str(root/'ai/deployment/zircon/demo-cards.css'))
    page.add_script_tag(path=str(root/'ai/deployment/zircon/demo-cards.js'))
    page.locator('#actions > div').evaluate('''e => e.dataset.itActions = JSON.stringify([
        {text:'AI actions · Kitchen fan: off → on', reason:'Humidity is 78%; ventilation targets excess moisture.'},
        {text:'AI actions · Kitchen light: on → off', reason:'The room is empty; reduce electricity use.'}
    ])''')
    page.wait_for_timeout(100)
    reasons = page.locator('.demo-action-reason').all_text_contents()
    assert len(reasons) == 2 and reasons[0].startswith('Humidity') and reasons[1].startswith('The room'), reasons
    assert page.locator('.demo-home-summary').count() == 0
    assert not page.locator('#home').is_visible()
    # Attribute-only updates refresh the explanation without a state-text change.
    page.locator('#actions > div').evaluate('''e => e.dataset.itActions=JSON.stringify([{text:'AI actions · Kitchen fan: off → on', reason:'<img src=x onerror=alert(1)> is plain text.'}])''')
    page.wait_for_timeout(100)
    assert page.locator('.demo-action-reason').count() == 1
    assert page.locator('.demo-action-reason img').count() == 0
    page.locator('#actions > div').evaluate("e=>e.dataset.itActions='[]'")
    page.wait_for_timeout(100)
    assert page.locator('.demo-action-reason').count() == 0
    print('Action reason association, attribute updates, safe text and hidden overview checks passed.')
    browser.close()
