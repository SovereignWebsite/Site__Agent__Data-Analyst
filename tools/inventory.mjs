// Prints the live repository inventory from an IaC clone: node inventory.mjs <iac-clone>
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const iac = resolve(process.argv[2]);
const m = await import(pathToFileURL(`${iac}/build/requests.mjs`).href);
process.chdir(iac);
const { requests } = m.load('requests');
const out = m.live(requests).map((r) => ({
  folder: r.folder, repo: m.repoName(r), group: r.group || null, provider: r.provider || null, label: r.label,
  kind: r.kind, title: r.title, keeper: r.keeper || null, agent: r.agent || null, pages: m.hasPages(r),
  home: r.home ? { role: r.home.role, provider: r.home.provider, number: r.home.number } : null,
}));
console.log(JSON.stringify(out, null, 1));
