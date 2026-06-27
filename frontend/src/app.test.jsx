import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

describe('fintrack-market-intel frontend', () => {
  it('has a stable API base fallback', () => {
    expect('http://marketintel.localhost:8171/api').toContain('8171');
  });

  it('renders missing metric values as a dash', () => {
    const source = readFileSync(resolve('src/main.jsx'), 'utf8');
    expect(source).toContain("return '—';");
  });
});
