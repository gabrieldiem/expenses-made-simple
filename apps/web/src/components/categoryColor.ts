import type { Category, CategoryItem } from '../api/types';
import { en, type MessageKey } from '../i18n/en';
import { categoryKey } from '../i18n/format';

/**
 * Each category's chart slot comes from the api's catalog (resources/categories.json), registered
 * once it loads. Until then, and for anything unknown, the neutral gray.
 */
let slots: Record<string, number> = {};
let order: string[] = [];
let names: Record<string, string> = {};

/** The catalog's categories, or the person's own list (built-in and theirs, with names). */
export function registerCategories(categories: (Category | CategoryItem)[]): void {
  slots = Object.fromEntries(categories.map((c) => [c.id, c.color]));
  order = categories.map((c) => c.id);
  names = Object.fromEntries(
    categories.flatMap((c) => ('name' in c && c.name ? [[c.id, c.name] as const] : [])),
  );
}

/** A category's name: theirs for one they made, the translated one for a built-in one, and
 * Unsorted for anything unknown (a category deleted a moment ago). */
export function categoryLabel(id: string, t: (key: MessageKey) => string): string {
  const own = names[id];
  if (own) return own;
  const key = categoryKey(id);
  return t(key in en ? key : 'cat_unsorted');
}

export function categoryColor(category: string): string {
  return `var(--c${slots[category] ?? 0})`;
}

/** Category ids in catalog order (Unsorted isn't one). */
export function categoryOrder(): string[] {
  return order;
}
