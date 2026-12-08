import type { Category } from '../api/types';

/**
 * Each category's chart slot comes from the api's catalog (resources/categories.json), registered
 * once it loads. Until then, and for anything unknown, the neutral gray.
 */
let slots: Record<string, number> = {};
let order: string[] = [];

export function registerCategories(categories: Category[]): void {
  slots = Object.fromEntries(categories.map((c) => [c.id, c.color]));
  order = categories.map((c) => c.id);
}

export function categoryColor(category: string): string {
  return `var(--c${slots[category] ?? 0})`;
}

/** Category ids in catalog order (Unsorted isn't one). */
export function categoryOrder(): string[] {
  return order;
}
