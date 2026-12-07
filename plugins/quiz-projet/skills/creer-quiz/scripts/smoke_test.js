#!/usr/bin/env node
/* Test automatique de la page de quiz construite, dans un vrai navigateur (Playwright + Chromium).

   Usage : node smoke_test.js quiz.html [--screenshots dossier]

   Ce que ca verifie :
   - la page se charge sans aucune erreur JavaScript ;
   - chaque question de chaque type (qcm, vf, trou, saisie, ordre) peut etre repondue correctement ET le verdict est « Bonne reponse » ;
   - un choix volontairement faux sur un QCM donne bien « Pas tout a fait » ;
   - les extraits de code du projet s'affichent apres chaque reponse (et toujours pour les vrai/faux) ;
   - l'ecran de fin et la liste « A revoir » fonctionnent ;
   - pas de defilement horizontal sur un ecran de telephone (390 px).

   Playwright doit etre installe (npm i -g playwright, ou NODE_PATH vers son dossier). Si Chromium est deja
   present ailleurs, indique son chemin avec la variable CHROMIUM_PATH. Code de sortie : 0 = tout va bien. */
'use strict';
const fs = require('fs');
const path = require('path');
const os = require('os');

function loadPlaywright() {
  const tries = ['playwright', '/opt/node22/lib/node_modules/playwright', path.join(process.env.NODE_PATH || '', 'playwright')];
  for (const t of tries) { try { return require(t); } catch (e) { /* suivant */ } }
  console.error('Playwright est introuvable. Installe-le : npm i -g playwright && npx playwright install chromium');
  process.exit(2);
}

(async () => {
  const args = process.argv.slice(2);
  const file = args[0];
  if (!file || !fs.existsSync(file)) { console.error('Usage : node smoke_test.js quiz.html [--screenshots dossier]'); process.exit(2); }
  const shotIdx = args.indexOf('--screenshots');
  const shotDir = shotIdx >= 0 ? args[shotIdx + 1] : null;
  if (shotDir) fs.mkdirSync(shotDir, { recursive: true });

  // la page publiee n'a pas de <html>/<body> : on l'enveloppe comme le fait la plateforme
  const wrapped = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'quiz-smoke-')), 'page.html');
  fs.writeFileSync(wrapped, '<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head><body>' + fs.readFileSync(file, 'utf8') + '</body></html>');

  const { chromium } = loadPlaywright();
  const opts = { args: ['--no-sandbox'] };
  if (process.env.CHROMIUM_PATH) opts.executablePath = process.env.CHROMIUM_PATH;
  const browser = await chromium.launch(opts);
  const failures = [];
  const fail = (m) => failures.push(m);

  const page = await browser.newPage({ viewport: { width: 1000, height: 900 } });
  page.on('pageerror', (e) => fail('erreur JavaScript : ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') fail('console.error : ' + m.text()); });
  await page.goto('file://' + wrapped);

  const tabs = await page.$$eval('.tab', (els) => els.map((e) => e.textContent));
  console.log('Onglets :', tabs.join(' | '));
  await page.click('#tab-quiz');
  const total = await page.evaluate(() => QS.length);
  const types = await page.evaluate(() => { const c = {}; QS.forEach((q) => { c[q.type] = (c[q.type] || 0) + 1; }); return c; });
  console.log('Questions :', total, JSON.stringify(types));
  await page.click('#go');

  let good = 0, wrongChecked = 0, noSnippet = 0;
  for (let i = 0; i < total; i++) {
    const q = await page.evaluate(() => run.pool[run.i]);
    // une question QCM sur cinq est ratee volontairement, pour tester le chemin « faux »
    const mustFail = (q.type === 'qcm' && i % 5 === 2);
    if (q.type === 'qcm' || q.type === 'vf') {
      const goodK = q.type === 'vf' ? (q.truth ? 0 : 1) : 0;
      const k = mustFail ? (goodK === 0 ? 1 : 0) : goodK;
      await page.click(`.opt[data-k="${k}"]`);
    } else if (q.type === 'trou') {
      const n = await page.locator('select.gap').count();
      for (let g = 0; g < n; g++) await page.locator('select.gap').nth(g).selectOption({ label: q.blanks[g].options[0] });
      await page.click('#check');
    } else if (q.type === 'saisie') {
      await page.fill('#typed', q.answers[0]);
      await page.click('#check');
    } else if (q.type === 'ordre') {
      for (let k = 0; k < q.items.length; k++) await page.click(`#pool .chip[data-k="${k}"]`);
    }
    const verdict = (await page.textContent('.feedback .verdict')) || '';
    const isGood = verdict.startsWith('Bonne');
    if (mustFail) { wrongChecked++; if (isGood) fail(`${q.id} : un mauvais choix a ete accepte`); }
    else if (!isGood) fail(`${q.id} (${q.type}) : la bonne reponse a ete refusee`);
    else good++;
    const snips = await page.locator('.feedback .snip').count();
    if (q.snippets && q.snippets.length) { if (snips !== q.snippets.length) fail(`${q.id} : ${snips} extrait(s) affiche(s) sur ${q.snippets.length}`); }
    else { noSnippet++; if (q.type === 'vf') fail(`${q.id} : question vrai/faux sans extrait de code`); }
    if (shotDir && i === Math.min(5, total - 1)) await page.screenshot({ path: path.join(shotDir, 'question.png'), fullPage: true });
    await page.click('#nextq');
  }
  console.log(`Reponses correctes acceptees : ${good} | mauvais choix refuses : ${wrongChecked} | questions sans extrait de code : ${noSnippet}`);
  const score = await page.textContent('.score');
  const toReview = await page.locator('details').count();
  console.log('Ecran de fin :', score.trim(), '| a revoir :', toReview, '(attendu :', wrongChecked + ')');
  if (toReview !== wrongChecked) fail(`la liste « A revoir » contient ${toReview} question(s), attendu ${wrongChecked}`);
  if (shotDir) await page.screenshot({ path: path.join(shotDir, 'fin.png'), fullPage: true });

  // telephone
  const phone = await browser.newPage({ viewport: { width: 390, height: 800 } });
  phone.on('pageerror', (e) => fail('(telephone) erreur JavaScript : ' + e.message));
  await phone.goto('file://' + wrapped);
  for (const t of tabs.map((_, i) => i)) {
    await phone.locator('.tab').nth(t).click();
    const o = await phone.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    if (o.sw > o.cw) fail(`(telephone) defilement horizontal sur l'onglet « ${tabs[t]} » : ${o.sw} px pour ${o.cw} px`);
  }
  if (shotDir) await phone.screenshot({ path: path.join(shotDir, 'telephone.png'), fullPage: true });
  await browser.close();

  if (failures.length) {
    console.log('\nECHECS (' + failures.length + ') :');
    failures.slice(0, 25).forEach((f) => console.log('  x', f));
    process.exit(1);
  }
  console.log('\nTout est bon : aucune erreur, toutes les questions fonctionnent.');
})();
