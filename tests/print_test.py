"""Print regression test with headless Chrome, on the single-file build students open from eLearning.

Loads a saved plate that reproduces the iPad report of 2026-12-01 (rice + fried cashew with no
energy value + 100 g iodized salt), prints to PDF, and checks:
  - the print is short (shop not printed),
  - summary table keeps its last column (ผลตรวจ),
  - no %E above 100, and the 100 g salt is flagged.
Usage: python3 tests/print_test.py [path-to-chrome]
"""
import json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
chrome = (sys.argv[1:] or [None])[0] or next((shutil.which(c) for c in ['google-chrome', 'chromium', 'chromium-browser'] if shutil.which(c)), None)
if not chrome:
    print('SKIP print test: no Chrome'); sys.exit(0)

html = open(os.path.join(ROOT, 'dist', 'Thai_Nutrition_Plate_Offline.html'), encoding='utf-8').read()
state = {"cat": "adult", "sex": "F", "band": "a19", "groupId": "F-a19", "base": "a19", "mode": "table", "meal": "m1",
         "meals": {"m1": [{"id": "US169757", "value": 100, "mode": "unit"}, {"id": "DRI0418", "value": 100, "mode": "unit"},
                          {"id": "CLASS_SALT", "value": 100, "mode": "unit"}], "m2": [], "m3": []}, "checked": True, "answer": {}}
html = html.replace('<script>window.TNP_BUNDLE', "<script>localStorage.setItem('tnp-state-v2',%s);</script>" % json.dumps(json.dumps(state)) + '<script>window.TNP_BUNDLE', 1)
html = html.replace("wire(); go(1);", "wire(); go(1); go(2); document.getElementById('practice').checked=false;", 1)
assert 'go(2);' in html, 'init hook moved; update the test'

d = tempfile.mkdtemp()
page, pdf = os.path.join(d, 't.html'), os.path.join(d, 't.pdf')
open(page, 'w', encoding='utf-8').write(html)
subprocess.run([chrome, '--headless=new', '--no-sandbox', '--disable-gpu', '--virtual-time-budget=5000',
                '--no-pdf-header-footer', f'--print-to-pdf={pdf}', 'file://' + page], check=True, capture_output=True, timeout=120)
pages = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout).group(1))
text = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True).stdout

problems = []
if pages > 6: problems.append(f'{pages} pages (shop printed?)')
if 'ใส่จาน' in text: problems.append('ingredient shop is in the print')
if 'ผลตรวจ' not in text: problems.append('summary table cut off (no ผลตรวจ column)')
if 'ตรวจปริมาณ' not in text: problems.append('100 g salt not flagged')
for v in re.findall(r'(\d+(?:\.\d+)?)%†?\s', text):
    if float(v) > 100: problems.append(f'%E {v} > 100')
print(f'print: {pages} pages')
if problems:
    print('FAIL', *problems, sep='\n  '); sys.exit(1)
print('PASS print')
