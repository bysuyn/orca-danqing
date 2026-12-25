import test from 'node:test';
import assert from 'node:assert/strict';
import {settings, sizes, imageModels} from './options.mjs';

test('six size options are fixed and ordered', () => {
  assert.deepEqual(sizes, ['auto', '1024x1024', '960x1280', '1280x960', '1536x864', '864x1536']);
});

test('all models share the same six sizes', () => {
  for (const model of ['auto', ...imageModels]) {
    for (const size of sizes) {
      const result = settings({model, size}, 'a quiet landscape');
      assert.equal(result.size, size);
      assert.equal(result.model, model);
    }
  }
});

test('prompt ratio overrides the selected size', () => {
  assert.equal(settings({model: 'auto', size: 'auto'}, 'a cat 4:3').size, '1280x960');
  assert.equal(settings({model: 'auto', size: '1024x1024'}, 'a cat 16:9').size, '1536x864');
});

test('unsupported ratios and sizes are rejected', () => {
  for (const prompt of ['a cat 3:2', 'a cat 2:3', 'a cat 2048x2048', 'a cat 3840x2160']) {
    assert.throws(() => settings({model: 'auto', size: 'auto'}, prompt));
  }
});

test('multiple conflicting sizes are rejected', () => {
  assert.throws(() => settings({model: 'auto', size: 'auto'}, '4:3 or 16:9'));
  assert.throws(() => settings({model: 'auto', size: 'auto'}, '1024x1024 and 1280x960'));
});

test('quality and background are normalized to auto', () => {
  const result = settings({model: 'auto', size: 'auto', quality: 'high', background: 'transparent'});
  assert.equal(result.quality, 'auto');
  assert.equal(result.background, 'auto');
});

test('unknown options are rejected', () => {
  assert.throws(() => settings({model: 'auto', size: 'auto', count: 2}));
});
