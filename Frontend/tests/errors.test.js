import test from 'node:test'
import assert from 'node:assert/strict'
import { describeError } from '../src/lib/errors.js'

test('each status gets its own message', () => {
  assert.match(describeError(401, 'Could not validate credentials', '/api/v1/favorites'), /sign in again/)
  assert.equal(describeError(401, 'Incorrect email or password', '/api/v1/auth/login'), 'Incorrect email or password')
  assert.match(describeError(403, null), /permission/)
  assert.match(describeError(404, 'Not Found'), /Restart the backend/)
  assert.match(describeError(422, [{ loc: ['body', 'code'], msg: 'too long' }]), /code: too long/)
  assert.match(describeError(500, 'Internal Server Error'), /500/)
})

test('messages written for the user pass through', () => {
  assert.equal(describeError(404, 'That coupon code is not valid.'), 'That coupon code is not valid.')
  assert.equal(describeError(409, 'This coupon has expired.'), 'This coupon has expired.')
})
