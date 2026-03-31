import fs from 'fs';
import path from 'path';
import { transformSync } from '@babel/core';

const DIRS = ['app', 'components', 'lib', 'services', 'types.ts', 'App.tsx', 'index.tsx'];

function processDir(dir) {
  if (!fs.existsSync(dir)) return;
  const stat = fs.statSync(dir);
  if (stat.isFile()) {
    processFile(dir);
    return;
  }
  const files = fs.readdirSync(dir);
  for (const file of files) {
    const fullPath = path.join(dir, file);
    if (fs.statSync(fullPath).isDirectory()) {
      processDir(fullPath);
    } else {
      processFile(fullPath);
    }
  }
}

function processFile(filePath) {
  if (!filePath.match(/\.(ts|tsx|js|jsx)$/)) return;
  if (filePath.includes('node_modules') || filePath.includes('.next')) return;
  
  console.log(`Processing ${filePath}...`);
  try {
    const isTSX = filePath.endsWith('.tsx') || filePath.endsWith('.jsx');
    const source = fs.readFileSync(filePath, 'utf8');
    
    // Transform using babel to strip types
    const result = transformSync(source, {
      filename: filePath,
      presets: [
        ['@babel/preset-typescript', { isTSX, allExtensions: true }]
      ],
      plugins: ['@babel/plugin-syntax-jsx'],
      retainLines: true,
      generatorOpts: { jsescOption: { minimal: true } }
    });
    
    // Determine new extension
    let newPath = filePath.replace(/\.tsx?$/, isTSX ? '.jsx' : '.js');
    if (newPath.endsWith('types.js')) {
      // we might just delete types.ts later, but for now compile it
    }

    fs.writeFileSync(newPath, result.code, 'utf8');
    if (filePath !== newPath) {
      fs.unlinkSync(filePath);
    }
  } catch (e) {
    console.error(`Failed to process ${filePath}:`, e);
  }
}

DIRS.forEach(processDir);
