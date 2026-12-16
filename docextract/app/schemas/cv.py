from pydantic import BaseModel


class CV(BaseModel):
    full_name: str
    email: str | None = None
    skills: list[str]