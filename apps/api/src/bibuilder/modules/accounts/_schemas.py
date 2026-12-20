from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from bibuilder.modules.accounts._models import Role
from bibuilder.modules.accounts._passwords import MAX_LENGTH, MIN_LENGTH


def _email(value: str) -> str:
    """Lower-case, one @ with text on both sides, no spaces. Nothing is sent to it."""
    value = value.strip().lower()
    local, at, domain = value.partition("@")
    if not at or not local or not domain or "@" in domain or any(c.isspace() for c in value):
        raise ValueError("must be an email address, like name@company.com")
    return value


Email = Annotated[str, StringConstraints(max_length=254), AfterValidator(_email)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
NewPassword = Annotated[str, StringConstraints(min_length=MIN_LENGTH, max_length=MAX_LENGTH)]
AnyPassword = Annotated[str, StringConstraints(min_length=1, max_length=1024)]
"""What a sign-in accepts: older rules may have allowed passwords the current ones do not."""


class LoginRequest(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=254)]
    password: AnyPassword


class PasswordChange(BaseModel):
    current_password: AnyPassword
    new_password: NewPassword


class Me(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: Role
    must_change_password: bool


class NewUser(BaseModel):
    email: Email
    name: Name
    role: Role
    password: NewPassword


class UserCreate(BaseModel):
    name: Name
    email: Email
    role: Role
    temporary_password: NewPassword
    """Typed by the admin; the user must change it at the first sign-in."""


class UserUpdate(BaseModel):
    name: Name | None = None
    role: Role | None = None
    receiver_id: int | None = None
    """Who receives the user's dashboards when they become a viewer."""


class PasswordReset(BaseModel):
    temporary_password: NewPassword


class UserOut(Me):
    dashboard_count: int


class UserList(BaseModel):
    users: list[UserOut]


class DirectoryEntry(BaseModel):
    id: int
    name: str
    email: str
    role: Role


class Directory(BaseModel):
    users: list[DirectoryEntry]
