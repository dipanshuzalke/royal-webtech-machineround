
from pydantic import BaseModel, EmailStr, Field
from typing import Literal


class RegisterSchema(BaseModel):
    organization_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)


class LoginSchema(BaseModel):
    email: EmailStr
    password: str


class NodeSchema(BaseModel):
    name: str
    total_cpu: int = Field(gt=0)
    total_ram: int = Field(gt=0)


class VMSchema(BaseModel):
    name: str
    cpu: int = Field(gt=0)
    ram: int = Field(gt=0)

    algorithm: Literal[
        "first_fit",
        "best_fit",
        "least_loaded",
        "round_robin"
    ] = "least_loaded"
