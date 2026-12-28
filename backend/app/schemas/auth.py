from pydantic import BaseModel, EmailStr, Field, SecretStr


class Credentials(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=8, max_length=256)


class UserOut(BaseModel):
    id: int
    email: EmailStr


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
