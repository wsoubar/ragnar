const fs = require('node:fs')
const path = require('node:path')

const version = process.env.npm_package_version
if (!version || !/^\d+\.\d+\.\d+$/.test(version)) {
  throw new Error('A versão deve seguir o formato major.minor.patch.')
}

const root = path.resolve(__dirname, '../..')
const updates = [
  ['pyproject.toml', /^(version\s*=\s*")[^"]+("\s*)$/m],
  ['src/ragnar/api.py', /(app = FastAPI\(title="Ragnar", version=")[^"]+("\s*,)/],
].map(([file, pattern]) => {
  const filename = path.join(root, file)
  const content = fs.readFileSync(filename, 'utf8')
  if (!pattern.test(content)) throw new Error(`Versão não encontrada em ${file}.`)
  return [filename, content.replace(pattern, (_, before, after) => before + version + after)]
})

for (const [filename, content] of updates) fs.writeFileSync(filename, content)
