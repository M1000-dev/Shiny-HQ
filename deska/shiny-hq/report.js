/* Pure validator; imported JSON is untrusted, no executable markup or network. */
(function (root) {
  'use strict';
  const text = (v,n) => typeof v === 'string' && v.length <= n;
  function validate(v) {
    if (!v || typeof v !== 'object' || v.schema !== 'shiny-hq-report-v1' || v.status !== 'reviewed_no_blockers' ||
        !text(v.job,32) || !/^[a-f0-9]{32}$/.test(v.job) || !text(v.title,160) || !text(v.deliverable,250000) || !v.deliverable.trim() ||
        !text(v.created,100) || !Number.isSafeInteger(v.elapsed_seconds) || v.elapsed_seconds < 0 ||
        !Array.isArray(v.limitations) || v.limitations.length > 200 || v.limitations.some(x => !text(x,10000)) ||
        !Array.isArray(v.steps) || v.steps.length > 7 || v.steps.some(x => !x || !text(x.department,60) || !text(x.objective,500) || typeof x.done !== 'boolean') ||
        !Array.isArray(v.sources) || v.sources.length > 20 || v.sources.some(x => !x || !text(x.id,80) || !text(x.title,400) || !text(x.url,2048) || (x.url !== '' && !/^https:\/\//.test(x.url)))) {
      throw new Error('El archivo no tiene el formato de un informe revisado de Shiny HQ.');
    }
    return {schema:v.schema, job:v.job, status:v.status, created:v.created, title:v.title, deliverable:v.deliverable,
      limitations:v.limitations.slice(), steps:v.steps.map(x=>({department:x.department,objective:x.objective,done:x.done})),
      sources:v.sources.map(x=>({id:x.id,title:x.title,url:x.url})),elapsed_seconds:v.elapsed_seconds};
  }
  function plain(r) {
    return 'Shiny HQ — Informe importado\n' + r.title + '\n\n' + r.deliverable + '\n\nLimitaciones:\n' + r.limitations.map(x=>'• '+x).join('\n') + '\n\nReferencias:\n' + r.sources.map(x=>'['+x.id+'] '+x.title+(x.url?' — '+x.url:' (local)')).join('\n');
  }
  root.ShinyReport = {validate,plain};
  if (typeof module !== 'undefined') module.exports = root.ShinyReport;
})(typeof globalThis !== 'undefined' ? globalThis : this);
