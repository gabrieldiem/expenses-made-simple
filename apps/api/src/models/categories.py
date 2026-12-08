"""Categories: the built-in ones and a person's own."""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Slot = Annotated[int, Field(ge=1, le=8)]


class CategoryItemResponse(BaseModel):
    """One category. `name`: theirs for their own (`own`), null for a built-in one, which the
    web names in the person's language. `color`: the chart slot, 1 to 8."""

    id: str
    name: str | None
    color: int
    own: bool


class NewCategoryRequest(BaseModel):
    """A category of their own. Without `color`, the least used chart slot."""

    name: Name
    color: Slot | None = None


class CategoryChangesRequest(BaseModel):
    """A new name, a new chart slot, or both."""

    name: Name | None = None
    color: Slot | None = None
