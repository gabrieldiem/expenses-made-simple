/** The files behind imports that may need another try (a PDF password), kept only in this tab's
 * memory: never stored, and gone on reload. */
const held = new Map<string, File>();

export const holdFile = (importId: string, file: File) => held.set(importId, file);
export const heldFile = (importId: string) => held.get(importId) ?? null;
export const dropFile = (importId: string) => held.delete(importId);
