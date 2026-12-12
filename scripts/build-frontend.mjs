import { build } from 'esbuild';
await build({entryPoints:['frontend/neon.js'],bundle:true,format:'iife',globalName:'SignalCutCloud',outfile:'static/neon.bundle.js',minify:true,target:['es2022']});
console.log('Built Neon browser integration');
