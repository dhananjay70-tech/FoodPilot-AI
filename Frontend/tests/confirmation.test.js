// Run with: node --test tests/*.test.js
import test from 'node:test'
import assert from 'node:assert/strict'
import { actionableMessage, approvalContext } from '../src/lib/confirmation.js'

const card = (id, step) => ({
  role: 'assistant', requiresConfirmation: true, confirmationId: id, confirmationStep: step,
})

test('only the newest summary is actionable, with its id and step', () => {
  const messages = [card('a', 1), { role: 'user' }, card('a', 2)]
  assert.equal(actionableMessage(messages), messages[2])
  assert.deepEqual(approvalContext(messages), { confirmationId: 'a', confirmationStep: 2 })
})

test('a card disappears once the order is placed', () => {
  const messages = [card('a', 1), { role: 'assistant', requiresConfirmation: false }]
  assert.equal(actionableMessage(messages), null)
  assert.deepEqual(approvalContext(messages), { confirmationId: null, confirmationStep: 0 })
})

test('a failed request leaves the card usable', () => {
  const messages = [card('a', 1), { role: 'user' }, { role: 'assistant', isError: true }]
  assert.equal(actionableMessage(messages), messages[0])
})
