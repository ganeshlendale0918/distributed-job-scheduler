# # from datetime import datetime
# # from uuid import UUID

# # from pydantic import BaseModel, ConfigDict, Field


# # class JobCreate(BaseModel):
# #     name: str = Field(..., min_length=1, max_length=255)
# #     priority: int = 0
# #     payload: dict = Field(default_factory=dict)
# #     scheduled_at: datetime | None = None
# #     max_attempts: int = Field(default=3, ge=1)


# # class JobUpdate(BaseModel):
# #     name: str | None = Field(default=None, min_length=1, max_length=255)
# #     priority: int | None = None
# #     payload: dict | None = None
# #     scheduled_at: datetime | None = None
# #     max_attempts: int | None = Field(default=None, ge=1)


# # class JobResponse(BaseModel):
# #     model_config = ConfigDict(from_attributes=True)

# #     id: UUID
# #     name: str
# #     status: str
# #     priority: int
# #     payload: dict
# #     scheduled_at: datetime | None
# #     attempts: int
# #     max_attempts: int
# #     created_at: datetime
# #     updated_at: datetime

# from datetime import datetime
# from uuid import UUID

# from pydantic import BaseModel, ConfigDict, Field


# class JobCreate(BaseModel):
#     name: str = Field(..., min_length=1, max_length=255)
#     priority: int = Field(default=0, ge=0)
#     payload: dict = Field(default_factory=dict)
#     scheduled_at: datetime | None = None
#     max_attempts: int = Field(default=3, ge=1)


# class JobResponse(BaseModel):
#     id: UUID
#     name: str
#     status: str
#     priority: int
#     payload: dict
#     scheduled_at: datetime | None
#     attempts: int
#     max_attempts: int
#     created_at: datetime
#     updated_at: datetime

#     model_config = ConfigDict(from_attributes=True)

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    priority: int = Field(default=0, ge=0)
    payload: dict = Field(default_factory=dict)
    scheduled_at: datetime | None = None
    max_attempts: int = Field(default=3, ge=1)


class JobUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    priority: int | None = Field(
        default=None,
        ge=0,
    )
    payload: dict | None = None
    scheduled_at: datetime | None = None
    max_attempts: int | None = Field(
        default=None,
        ge=1,
    )


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    status: str
    priority: int
    payload: dict

    scheduled_at: datetime | None

    attempts: int
    max_attempts: int

    worker_id: str | None
    lease_expires_at: datetime | None
    last_heartbeat: datetime | None

    last_error: str | None
    failed_at: datetime | None

    created_at: datetime
    updated_at: datetime