import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { DatabaseSync } from 'node:sqlite'
import { test } from 'node:test'

// Run the real handler and SQL with an in-memory database; no Next.js server required.
const source = readFileSync(new URL('../pages/api/officials/index.js', import.meta.url), 'utf8')
  .replace(/^import .*$/gm, '')
  .replace('export default async function handler', 'return async function handler')
const makeHandler = new Function('getDb', 'slugify', source)
const slugify = (name) => name.toLowerCase().trim().replaceAll(' ', '-')

for (const punctuation of [',', '.']) {
  for (const useAlias of [false, true]) {
    test('latest title with ' + punctuation + (useAlias ? ' and alias' : ' and identical name'), async () => {
      const db = new DatabaseSync(':memory:')
      try {
        db.exec('CREATE TABLE lobbying_records(id INTEGER PRIMARY KEY, period TEXT); CREATE TABLE dpo_entries(person_name TEXT, job_title TEXT, lobbying_record_id INTEGER);')
        const ret = db.prepare('INSERT INTO lobbying_records VALUES(?, ?)')
        ret.run(1, '1 May. 2025 to 31 Aug. 2025')
        ret.run(2, '1 Sep' + punctuation + ' 2025 to 31 Dec' + punctuation + ' 2025')
        const dpo = db.prepare('INSERT INTO dpo_entries VALUES(?, ?, ?)')
        dpo.run('J. Example', 'Former role', 1)
        dpo.run(useAlias ? 'J. Éxample' : 'J. Example', 'New role', 2)
        const handler = makeHandler(() => ({ all: (sql, args) => db.prepare(sql).all(...args) }), slugify)
        let status, body
        const res = { setHeader() {}, status(n) { status = n; return this }, json(x) { body = x } }
        await handler({ query: {} }, res)
        assert.equal(status, 200)
        assert.equal(body.length, 1)
        assert.equal(body[0].job_title, 'New role')
        assert.equal(body[0].return_count, 2)
      } finally {
        db.close()
      }
    })
  }
}
