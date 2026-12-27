import test from 'node:test'
import assert from 'node:assert/strict'
import { clock, enterDigits, eraseDigit, passwordProblem, passwordStrength } from '../src/lib/authForm.js'

test('password rules and strength', () => {
  assert.match(passwordProblem('short'), /at least 8/)
  assert.match(passwordProblem('é'.repeat(40)), /too long/)
  assert.equal(passwordProblem('long enough'), '')
  assert.equal(passwordStrength('').score, 0)
  assert.equal(passwordStrength('abc').label, 'Weak')
  assert.equal(passwordStrength('password123!A').label, 'Weak')
  assert.equal(passwordStrength('aaaaaaaaaaaa').label, 'Weak')
  assert.equal(passwordStrength('Mango-Lassi-42').label, 'Strong')
})

test('typing moves along the boxes', () => {
  assert.deepEqual(enterDigits('', 0, '4'), { code: '4', focus: 1 })
  assert.deepEqual(enterDigits('4', 4, '2'), { code: '42', focus: 2 })
  assert.deepEqual(enterDigits('123456', 2, '39'), { code: '129456', focus: 3 })
  assert.deepEqual(enterDigits('12', 1, 'x'), { code: '12', focus: 1 })
})

test('pasting fills every box, ignoring spaces and extra digits', () => {
  assert.deepEqual(enterDigits('', 0, '123 456'), { code: '123456', focus: 5 })
  assert.deepEqual(enterDigits('99', 2, 'Code: 123456'), { code: '123456', focus: 5 })
  assert.equal(enterDigits('', 0, '12345678').code, '123456')
})

test('backspace', () => {
  assert.deepEqual(eraseDigit('123', 1), { code: '13', focus: 1 })
  assert.deepEqual(eraseDigit('123', 3), { code: '12', focus: 2 })
  assert.deepEqual(eraseDigit('', 0), { code: '', focus: 0 })
})

test('countdown', () => {
  assert.equal(clock(300), '5:00')
  assert.equal(clock(61), '1:01')
  assert.equal(clock(-3), '0:00')
})
