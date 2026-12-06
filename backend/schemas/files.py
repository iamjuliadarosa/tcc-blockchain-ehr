
from pydantic import BaseModel


class FileListItem(BaseModel):
    file_id: str
    category: str
    registered_at_iso: str
    registered_by: str


class AuthorizedFileItem(BaseModel):
    file_id: str
    category: str
    registered_at_iso: str
    registered_by: str
