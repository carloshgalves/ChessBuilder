import test from 'node:test'
import assert from 'node:assert/strict'
import { allowed } from './lab.mjs'

const origin = 'http://127.0.0.1:1234'
test('only local study, no arbitrary URLs, remote imports, administrative actions or file access', () => {
  for (const path of [
    '/',
    '/assets/index.js',
    '/piece-assets/cburnett/bP.svg',
    '/api/games/1',
    '/api/explorer/position?fen=x',
  ])
    assert(allowed(origin + path, 'GET', origin))
  for (const path of [
    '/api/import/pgn',
    '/api/explore/position',
    '/api/analysis/queue',
    '/api/training/attempts/12/answer',
  ])
    assert(allowed(origin + path, 'POST', origin))
  for (const url of [
    'https://example.org',
    'file:///etc/passwd',
    'http://localhost:1234/',
    'http://127.0.0.1:12345/',
    origin + '/assets/../api/import/sync',
    origin + '/api/books/import',
    origin + '/api/events/Candidates1950/download',
    origin + '/api/analysis/jobs/1/cancel',
    origin + '/api/training/attempts/1/answer/x',
  ]) {
    for (const method of ['GET', 'POST', 'PUT', 'DELETE']) assert(!allowed(url, method, origin))
  }
  assert(!allowed(origin + '/api/games/1', 'DELETE', origin))
})

test('H4 allows additional study and scheduling actions only on the disposable origin', () => {
  for (const [method, path] of [
    ['GET', '/api/time-management'],
    ['GET', '/api/explorer/thematic-games'],
    ['POST', '/api/opening-catalog/position'],
    ['POST', '/api/repetition/collections/recent'],
    ['POST', '/api/repertoire/caro-kann'],
    ['POST', '/api/tournaments'],
    ['PUT', '/api/my-profile/calendar/2'],
  ]) {
    assert(allowed(origin + path, method, origin, true))
    assert(!allowed(origin + path, method, origin))
    assert(!allowed('https://example.org' + path, method, origin, true))
  }
  assert(!allowed(origin + '/api/import/sync', 'PUT', origin, true))
  assert(!allowed(origin + '/api/historical/download/1950', 'POST', origin, true))
  assert(!allowed(origin + '/api/my-profile/calendar/2', 'DELETE', origin, true))
})

test('integral H4 scenarios expose fixture routes to one local origin', () => {
  for (const [method, path] of [
    ['POST', '/api/import/sync'],
    ['GET', '/api/endgames/catalog'],
    ['POST', '/api/endgames/prepare'],
    ['POST', '/api/books/import'],
    ['GET', '/api/books/2/pages/1'],
    ['PUT', '/api/competition'],
    ['POST', '/api/analysis/jobs/1/resume'],
  ]) {
    assert(allowed(origin + path, method, origin, true))
    assert(!allowed(origin + path, method, origin))
    assert(!allowed('https://example.org' + path, method, origin, true))
  }
  assert(!allowed(origin + '/api/historical/download/Candidates1950', 'POST', origin, true))
  assert(!allowed(origin + '/api/my-profile/ratings/fide', 'POST', origin, true))
})
