/* Import approved content only. OJ templates/styles are never overwritten. */
const fs = require('node:fs');
const path = require('node:path');
const {createRequire} = require('node:module');
const {createHash} = require('node:crypto');
const portal = path.resolve(process.argv[2] || '../CtyGiaDinhCSAT');
const root = path.resolve(__dirname, '..');
const ts = createRequire(path.join(portal, 'package.json'))('typescript');
const source = fs.readFileSync(path.join(portal, 'lib/public-courses.ts'), 'utf8');
const compiled = ts.transpileModule(source, {compilerOptions: {module: ts.ModuleKind.CommonJS}}).outputText;
const moduleData = {exports: {}};
new Function('exports', 'module', compiled)(moduleData.exports, moduleData);
const courses = moduleData.exports.publicCourses;
if (courses.map(c => c.code).join(',') !== 'A,B,C,E,K') throw new Error('Review changed Portal course catalog');
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const assets = new Map();
for (const course of courses) {
    if (!/^[a-z0-9-]+$/.test(course.image)) throw new Error('Invalid image');
    const name = course.image + '.webp';
    assets.set(name, fs.readFileSync(path.join(portal, 'public/images/site', name)));
}
const destination = path.join(root, 'resources/csat-public/courses');
fs.mkdirSync(destination, {recursive: true});
for (const [name, bytes] of assets) fs.writeFileSync(path.join(destination, name), bytes);
fs.writeFileSync(path.join(destination, 'catalog.json'), JSON.stringify(courses, null, 2) + '\n');
fs.writeFileSync(path.join(destination, 'source.json'), JSON.stringify({
    source: 'CSAT Portal/lib/public-courses.ts', sha256: digest(source),
    designSources: Object.fromEntries(['EnrollmentExperience.tsx', 'enrollment.css', 'course-e-theme.css',
        'CoursePosterPreview.tsx'].map(name => [name, digest(fs.readFileSync(path.join(portal, 'components/marketing', name)))])),
    images: Object.fromEntries([...assets].map(([name, bytes]) => [name, digest(bytes)]))
}, null, 2) + '\n');
console.log(`Imported ${courses.length} courses and ${assets.size} posters.`);
