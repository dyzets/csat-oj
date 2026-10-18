import { copyFileSync, existsSync, unlinkSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const variables = path.join(root, 'resources', 'vars.scss');
const outputs = ['ace-dmoj', 'featherlight', 'martor-description', 'select2-dmoj', 'style', 'blog-modern', 'blog-post'];
function run(script, args) {
    const result = spawnSync(process.execPath, [path.join(root, 'node_modules', script), ...args], {
        cwd: root, stdio: 'inherit', windowsHide: true,
    });
    if (result.error) throw result.error;
    if (result.status !== 0) throw new Error(`${script} failed (exit ${result.status})`);
}
if (existsSync(variables)) {
    throw new Error('resources/vars.scss already exists. Remove the temporary file after checking it before building.');
}
try {
    for (const [theme, destination] of [['default', 'resources'], ['dark', 'resources/dark']]) {
        console.log(`Creating ${theme} style...`);
        copyFileSync(path.join(root, 'resources', `vars-${theme}.scss`), variables);
        run('sass/sass.js', ['resources:sass_processed']);
        run('postcss-cli/index.js', [...outputs.map(name => `sass_processed/${name}.css`),
            '--use', 'autoprefixer', '-d', destination]);
        unlinkSync(variables);
    }
} finally {
    if (existsSync(variables)) unlinkSync(variables);
}
