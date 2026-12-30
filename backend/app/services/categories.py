"""Category service: the categories a user can pick (built-in defaults plus their own)."""

from app.domain.entities import Category
from app.domain.repositories import CategoryRepository


class CategoryService:
    def __init__(self, categories: CategoryRepository) -> None:
        self._categories = categories

    async def list_categories(self, user_id: int) -> list[Category]:
        """Parents first, each followed by its children, so a dropdown can show the tree."""
        all_categories = await self._categories.list_visible(user_id)
        parents = sorted((c for c in all_categories if c.parent_id is None), key=lambda c: c.id)
        ordered: list[Category] = []
        for parent in parents:
            ordered.append(parent)
            ordered.extend(
                sorted((c for c in all_categories if c.parent_id == parent.id), key=lambda c: c.id)
            )
        return ordered
