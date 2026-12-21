from pydantic import BaseModel, Field

from schemas.common import Email


class SignupInputSchema(BaseModel):
    email: Email
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    # argon2 hashing is slow on purpose, cap length so it cannot be abused
    password: str = Field(min_length=8, max_length=128)


class LoginInputSchema(BaseModel):
    email: Email
    password: str


class LoginOutputSchema(BaseModel):
    access: str
    refresh: str


class AccessTokenSchema(BaseModel):
    access: str
