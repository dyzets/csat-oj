/* Refresh reusable Portal sections. OJ owns composition/hero/team/footer.
 * Usage: node scripts/import-portal-about.cjs <path-to-Portal>
 * Development only; OJ has no React runtime dependency.
 */
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');
const { execFileSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const portal = path.resolve(process.argv[2] || '../CtyGiaDinhCSAT');
const root = path.resolve(__dirname, '..');
const portalRequire = createRequire(path.join(portal, 'package.json'));
const ts = portalRequire('typescript');
const React = portalRequire('react');
const { renderToStaticMarkup } = portalRequire('react-dom/server');
const cache = new Map(), loaded = new Set();
function load(file) {
    if (cache.has(file)) return cache.get(file).exports;
    const module = { exports: {} };
    cache.set(file, module);
    loaded.add(path.relative(portal, file).replaceAll('\\', '/'));
    const source = ts.transpileModule(fs.readFileSync(file, 'utf8'), {
        compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
    }).outputText;
    const localRequire = name => {
        if (name.endsWith('.css')) return {};
        if (name === 'next/link') return { __esModule: true, default: ({ children, ...props }) => React.createElement('a', props, children) };
        if (name === 'next/image') return { __esModule: true, default: ({ unoptimized, priority, ...props }) => React.createElement('img', props) };
        if (name.startsWith('.')) {
            const base = path.resolve(path.dirname(file), name);
            return load(['.tsx', '.ts', '.js'].map(ext => base + ext).find(f => fs.existsSync(f)) || base);
        }
        return portalRequire(name);
    };
    new Function('require', 'module', 'exports', source)(localRequire, module, module.exports);
    return module.exports;
}
const { HomeExperience } = load(path.join(portal, 'components/marketing/HomeExperience.tsx'));
const html = renderToStaticMarkup(React.createElement(HomeExperience));
const sections = new Map();
let depth = 0, start = 0, sectionClass = '';
for (const tag of html.matchAll(/<\/?section\b[^>]*>/g)) {
    if (tag[0].startsWith('</')) {
        if (--depth === 0) sections.set(sectionClass, html.slice(start, tag.index + tag[0].length));
    } else if (depth++ === 0) {
        start = tag.index;
        sectionClass = /class="([^" ]+)/.exec(tag[0])?.[1];
    }
}
const selected = ['home-values', 'home-why', 'home-courses', 'home-parents', 'home-final'];
if (depth || selected.some(name => !sections.has(name))) throw new Error('Portal section structure changed; review import before refreshing.');
const assets = new Set(['haidang.webp', 'tutor-tuan-hiep.webp', 'tutor-dang-quang.webp', 'tutor-bao-toan.webp']);
function prepare(section) {
    return section.replace(/<link\b[^>]*rel="preload"[^>]*>/g, '').replace(/src="\/images\/site\/([^"]+)"/g, (_, asset) => {
        assets.add(asset);
        return `src="{{ static('csat-public/images/${asset}') }}"`;
    }).replace(/href="\/(?!\/)([^"#]*)/g, (_, target) => `href="https://portal.csatoj.vn/${target}`);
}
// Validate all transformations before writing any output.
const generated = selected.map(name => {
    let section = prepare(sections.get(name));
    if (name === 'home-final') {
        const description = '<p>Bạn đang học đến đâu, muốn hiểu thêm điều gì?<br/>Cùng CSAT tìm một hướng đi phù hợp.</p>';
        if (!section.includes(description)) throw new Error('Portal final description changed; review OJ adaptation.');
        section = section.replace(description, '');
    }
    if (name === 'home-why') {
        const marker = '<div class="why-branch-code" aria-hidden="true"><span>↳</span>connect.parent(tutor);</div>';
        if (!section.includes(marker)) throw new Error('Portal parent branch changed; review CTA placement.');
        section = section.replace(marker, '<a class="btn secondary why-parent-link" href="https://portal.csatoj.vn/parents">Theo dõi quá trình của con</a>' + marker);
    }
    return [name, section];
});
const styles = ['public-design.css', 'home-experience.css', 'why-csat.css', 'public-density.css'];
const generatedStyles = styles.map(name => [name,
    fs.readFileSync(path.join(portal, 'components/marketing', name), 'utf8')
        .replaceAll('.dark .csat-public', 'body[data-theme="dark"] .csat-public')
        .replace(/url\((['"]?)\/images\/site\/([^)'"\s]+)\1\)/g, (_, quote, asset) => {
            assets.add(asset);
            return `url("images/${asset}")`;
        }),
]);
for (const asset of assets) {
    if (!fs.existsSync(path.join(portal, 'public/images/site', asset))) throw new Error(`Missing Portal asset: ${asset}`);
}
const output = path.join(root, 'templates/public/portal-sections');
fs.mkdirSync(output, { recursive: true });
fs.mkdirSync(path.join(root, 'resources/csat-public/images'), { recursive: true });
for (const [name, section] of generated) fs.writeFileSync(path.join(output, name + '.html'),
    '{# Generated by scripts/import-portal-about.cjs; OJ composition lives outside portal-sections/. #}\n' + section + '\n');
for (const asset of assets) fs.copyFileSync(path.join(portal, 'public/images/site', asset), path.join(root, 'resources/csat-public/images', asset));
for (const [name, source] of generatedStyles) fs.writeFileSync(path.join(root, 'resources/csat-public', name), source);
const revision = execFileSync('git', ['-C', portal, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
const sourceFiles = [...loaded].sort();
const checksums = Object.fromEntries([...sourceFiles, ...styles.map(name => 'components/marketing/' + name), ...[...assets].map(name => 'public/images/site/' + name)].map(file =>
    [file, createHash('sha256').update(fs.readFileSync(path.join(portal, file))).digest('hex')]));
fs.writeFileSync(path.join(root, 'resources/csat-public/source.json'), JSON.stringify({
    repository: 'CtyGiaDinhCSAT', revision, files: sourceFiles, styles, images: [...assets].sort(),
    sections: selected, checksums,
    adaptations: ['Absolute Portal URLs', 'CSS image URLs relative to bundled styles', 'Parents CTA in ecosystem', 'OJ-owned hero, four-tutor team and footer; no lesson timeline', 'OJ final CTA omits the introductory question/description'],
}, null, 2) + '\n');
console.log(`Imported ${selected.length} Portal sections, ${assets.size} images, revision ${revision}`);
