export function resolveCategoryLabel(
  categoryId: string,
  categoryNamesById: Record<string, string>,
): string {
  return categoryNamesById[categoryId] ?? categoryId;
}
