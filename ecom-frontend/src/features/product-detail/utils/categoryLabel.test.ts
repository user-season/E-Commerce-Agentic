import { describe, expect, it } from 'vitest';
import { resolveCategoryLabel } from './categoryLabel';

describe('resolveCategoryLabel', () => {
  it('uses the known category name for a category ID', () => {
    expect(resolveCategoryLabel('cat-123', { 'cat-123': 'Điện tử' })).toBe('Điện tử');
  });

  it('falls back to the category ID when no name is known', () => {
    expect(resolveCategoryLabel('cat-unknown', {})).toBe('cat-unknown');
  });
});
