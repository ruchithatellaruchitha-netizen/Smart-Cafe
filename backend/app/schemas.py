"""Request validation models."""

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

DraftStatus = Literal["Available", "Running low", "Sold out", "Not yet confirmed"]
PublishedStatus = Literal["Available", "Running low", "Sold out"]


def _clean_name(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Item name cannot be blank")
    return cleaned


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


class DraftItemCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    status: DraftStatus = "Not yet confirmed"

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)


class DraftItemUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    status: Optional[DraftStatus] = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        return _clean_name(value) if value is not None else None


class SeatingUpdate(BaseModel):
    busy: bool


class ClosureUpdate(BaseModel):
    closed: bool


class ChatMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)

    @field_validator("message")
    @classmethod
    def clean_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be blank")
        return cleaned
