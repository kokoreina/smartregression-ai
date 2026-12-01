// Uses Archify's pinned bundled TypeScript compiler; target packages are never loaded.
import fs from 'node:fs'
import ts from '../vendor/archify/analysis/typescript.cjs'
const input = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))
const output = {}
let outputBytes = 0
for (const [path, source] of Object.entries(input)) {
  if (!/\.[cm]?[jt]sx?$/.test(path)) continue
  const file = ts.createSourceFile(path, source, ts.ScriptTarget.Latest, true,
    /\.tsx$/.test(path) ? ts.ScriptKind.TSX : /\.jsx$/.test(path) ? ts.ScriptKind.JSX : /\.ts$/.test(path) ? ts.ScriptKind.TS : ts.ScriptKind.JS)
  const calls = [], imports = [], clients = [], bindings = []
  let jsx = false, partial = false
  function visit(node) {
    if(ts.isJsxElement(node)||ts.isJsxSelfClosingElement(node))jsx=true
    if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
      const start = file.getLineAndCharacterOfPosition(node.getStart(file)).line + 1
      const end = file.getLineAndCharacterOfPosition(node.end).line + 1
      if(calls.length < 2000) calls.push({ callee: node.expression.getText(file).slice(0, 160), kind: ts.isNewExpression(node) ? 'new' : 'call', line: start, end,
        args: (node.arguments ?? []).slice(0, 3).map(arg => ts.isStringLiteralLike(arg) ? arg.text.slice(0, 300) : null) })
      else partial = true
    }
    if (ts.isImportDeclaration(node) && ts.isStringLiteralLike(node.moduleSpecifier)) imports.push(node.moduleSpecifier.text)
    if (ts.isImportDeclaration(node) && ts.isStringLiteralLike(node.moduleSpecifier) && node.importClause?.name) bindings.push({name:node.importClause.name.text,source:node.moduleSpecifier.text})
    if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) && node.initializer && ts.isCallExpression(node.initializer) && /\.create$/.test(node.initializer.expression.getText(file))) {
      const config=node.initializer.arguments[0]
      const base= config && ts.isObjectLiteralExpression(config) ? config.properties.find(p=>ts.isPropertyAssignment(p) && p.name.getText(file)==='baseURL') : null
      const paths=[]
      function literals(n){if(ts.isStringLiteralLike(n) && n.text.startsWith('/')){if(paths.length<100)paths.push(n.text.slice(0,300));else partial=true}ts.forEachChild(n,literals)}
      if(base) literals(base.initializer)
      if(base && ts.isCallExpression(base.initializer) && ts.isIdentifier(base.initializer.expression)) {
        const name=base.initializer.expression.text
        function find(n){if(ts.isVariableDeclaration(n) && n.name.getText(file)===name && n.initializer)literals(n.initializer);ts.forEachChild(n,find)}
        find(file)
      }
      clients.push({name:node.name.text,paths:[...new Set(paths)],line:file.getLineAndCharacterOfPosition(node.getStart(file)).line+1})
    }
    ts.forEachChild(node, visit)
  }
  visit(file)
  const capture = { calls, imports:imports.slice(0,500), clients:clients.slice(0,100), bindings:bindings.slice(0,500), jsx, partial:partial||imports.length>500||clients.length>100||bindings.length>500,
    syntax_errors: file.parseDiagnostics.length, compiler: ts.version, extractor: 'archify-ts-source/1' }
  let bytes=Buffer.byteLength(JSON.stringify(capture))
  while(outputBytes+bytes>5_000_000 && capture.calls.length){capture.calls.splice(Math.floor(capture.calls.length/2));capture.partial=true;bytes=Buffer.byteLength(JSON.stringify(capture))}
  if(outputBytes+bytes>6_000_000){capture.imports=[];capture.clients=[];capture.bindings=[];capture.partial=true;bytes=Buffer.byteLength(JSON.stringify(capture))}
  output[path]=capture;outputBytes+=bytes
}
process.stdout.write(JSON.stringify(output))
