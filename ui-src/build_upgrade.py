from pathlib import Path
import json,hashlib,shutil,base64
R=Path(__file__).resolve().parents[1];S=R/'site-v2';U=R/'ui-src'
if S.exists():shutil.rmtree(S)
S.mkdir()
seals=json.loads((R/'experiments/source-review-v2/original-file-seals.json').read_text())
for name in seals['files']:
 if not name.startswith('website/') or name.startswith('website/qa/') or name=='website/template.html':continue
 target=S/'original'/name.removeprefix('website/');target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((R/name).read_bytes())
shutil.copytree(S/'original/fonts',S/'fonts')
c=(R/'website/data/cases.json').read_bytes();data={'cases':json.loads(c),'summary':json.loads((R/'website/data/summary.json').read_text()),'cases_sha256':hashlib.sha256(c).hexdigest(),'protocol_sha256':hashlib.sha256((R/'PROTOCOL.md').read_bytes()).hexdigest()};raw=(json.dumps(data,separators=(',',':'))+'\n').encode();(S/'data.json').write_bytes(raw)
js=(U/'review.mjs').read_bytes();html=(U/'template.html').read_text().replace('<!--CSS-->',(R/'website/styles.css').read_text()+(U/'review.css').read_text()).replace('<!--EDITOR-->',(R/'website/page-tools.html').read_text()).replace('EVIDENCE_SHA',hashlib.sha256(raw).hexdigest()).replace('REVIEW_INTEGRITY','sha256-'+base64.b64encode(hashlib.sha256(js).digest()).decode());(S/'index.html').write_text(html)
for f in ['review.mjs','review-model.mjs']:shutil.copy(U/f,S/f)
shutil.copy(R/'website/page-tools.js',S/'page-tools.js')
print('Built source review; original runtime retained.')
