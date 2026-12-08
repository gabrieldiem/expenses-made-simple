"""A person's categories: the built-in ones, and the ones they make."""

from fastapi import APIRouter, Depends, status

from db.tables.user import User
from dependencies import get_category_service, get_current_user
from models.categories import CategoryChangesRequest, CategoryItemResponse, NewCategoryRequest
from models.errors import error_responses
from services.category_service import CategoryService, CategoryView

router = APIRouter(prefix="/categories", tags=["Categories"])


def _item(view: CategoryView) -> CategoryItemResponse:
    return CategoryItemResponse(id=view.id, name=view.name, color=view.color, own=view.own)


@router.get("", response_model=list[CategoryItemResponse], responses=error_responses(401))
async def list_categories(
    user: User = Depends(get_current_user),
    categories: CategoryService = Depends(get_category_service),
) -> list[CategoryItemResponse]:
    """Every category you can file a purchase under: the built-in ones first, then yours."""
    return [_item(c) for c in await categories.list(user)]


@router.post(
    "",
    response_model=CategoryItemResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 409),
)
async def add_category(
    body: NewCategoryRequest,
    user: User = Depends(get_current_user),
    categories: CategoryService = Depends(get_category_service),
) -> CategoryItemResponse:
    """A category of your own."""
    return _item(await categories.add(user, body.name, body.color))


@router.patch(
    "/{key}", response_model=CategoryItemResponse, responses=error_responses(401, 404, 409)
)
async def change_category(
    key: str,
    body: CategoryChangesRequest,
    user: User = Depends(get_current_user),
    categories: CategoryService = Depends(get_category_service),
) -> CategoryItemResponse:
    """Rename one of yours, or give it another color."""
    return _item(await categories.change(user, key, body.name, body.color))


@router.delete(
    "/{key}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(401, 404)
)
async def remove_category(
    key: str,
    user: User = Depends(get_current_user),
    categories: CategoryService = Depends(get_category_service),
) -> None:
    """Delete one of yours. Its merchants become Unsorted, and purchases filed under it follow
    their merchant again."""
    await categories.remove(user, key)
