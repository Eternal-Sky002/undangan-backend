from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class InvitationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Nama undangan tidak boleh kosong.")
        return value


class InvitationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(
        default=None, min_length=1, max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Nama undangan tidak boleh kosong.")
        return value

    @model_validator(mode="after")
    def reject_null_values(self):
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Field yang dikirim tidak boleh bernilai null.")
        return self


class InvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    created_at: datetime
    updated_at: datetime
    invitation_message: str


class RSVPCreate(BaseModel):
    guest_name: str = Field(min_length=1, max_length=120)
    guest_count: int = 1
    attendance: Literal["yes", "no"]
    message: str = Field(min_length=1, max_length=300)

    @field_validator("guest_name", "message")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Field tidak boleh kosong.")
        return value


class RSVPUpdate(BaseModel):
    guest_name: str | None = Field(default=None, min_length=1, max_length=120)
    guest_count: int | None = None
    attendance: Literal["yes", "no"] | None = None
    message: str | None = Field(default=None, min_length=1, max_length=300)

    @field_validator("guest_name", "message")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Field tidak boleh kosong.")
        return value

    @model_validator(mode="after")
    def reject_null_values(self):
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Field yang dikirim tidak boleh bernilai null.")
        return self


class RSVPResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    guest_name: str
    guest_count: int
    attendance: Literal["yes", "no"]
    message: str
    created_at: datetime
    updated_at: datetime
