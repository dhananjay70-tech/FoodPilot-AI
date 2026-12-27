// Run with: node --test tests/*.test.js
import test from 'node:test'
import assert from 'node:assert/strict'
import { parseBlocks, parseInline } from '../src/lib/markdown.js'

test('parses paragraphs, lists and emphasis', () => {
  const blocks = parseBlocks('Your options:\n\n- **Dosa** ₹120\n- Idli\n\n3. third\n4. fourth')
  assert.deepEqual(blocks.map((b) => b.type), ['p', 'ul', 'ol'])
  assert.equal(blocks[2].start, 3)
  assert.deepEqual(parseInline(blocks[1].lines[0]), [
    { type: 'bold', text: 'Dosa' }, { type: 'text', text: ' ₹120' },
  ])
})

test('keeps Hindi text and line breaks intact', () => {
  assert.deepEqual(parseBlocks('आपका ऑर्डर\nहो गया है।'), [{ type: 'p', lines: ['आपका ऑर्डर', 'हो गया है।'] }])
})

test('leaves HTML and stray asterisks as plain text', () => {
  assert.deepEqual(parseInline('<img src=x> 2 * 3'), [{ type: 'text', text: '<img src=x> 2 * 3' }])
})
