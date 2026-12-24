// render a .drawio file with mxGraph in headless Chromium -> PDF + PNG
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
(async () => {
  const [inp, outPdf, outPng] = process.argv.slice(2);
  const xml = fs.readFileSync(inp, 'utf8');
  const mx = path.resolve(__dirname, 'node_modules/mxgraph/javascript/mxClient.js');
  const b = await chromium.launch(); const p = await b.newPage();
  await p.setContent(`<html><head><style>body{margin:0;background:#fff}</style>
   <script>mxBasePath='${path.dirname(mx)}/src';mxLoadResources=false;mxLoadStylesheet=false;</script>
   <script src="file://${mx}"></script></head><body><div id="g" style="position:absolute;left:0;top:0"></div></body></html>`);
  await p.addScriptTag({ path: mx });
  const box = await p.evaluate((xml) => {
    const doc = mxUtils.parseXml(xml);
    const m = doc.getElementsByTagName('mxGraphModel')[0];
    const c = document.getElementById('g');
    const g = new mxGraph(c); g.setHtmlLabels(true); g.setEnabled(false);
    new mxCodec(m.ownerDocument).decode(m, g.getModel());
    const bb = g.getGraphBounds(); const pad = 6;
    g.view.setTranslate(-bb.x + pad, -bb.y + pad);
    const w = Math.ceil(bb.width + 2 * pad), h = Math.ceil(bb.height + 2 * pad);
    c.style.width = w + 'px'; c.style.height = h + 'px';
    return { w, h };
  }, xml);
  await p.setViewportSize({ width: box.w, height: box.h });
  await p.pdf({ path: outPdf, width: box.w + 'px', height: box.h + 'px', printBackground: true, pageRanges: '1' });
  console.log(JSON.stringify(box)); await b.close();
})();
