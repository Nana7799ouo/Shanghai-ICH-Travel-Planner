from datetime import date
from pydantic import BaseModel, Field, ConfigDict, field_validator
class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
class Register(Strict):
    username: str = Field(min_length=3,max_length=50,pattern=r'^[a-zA-Z0-9_.-]+$')
    password: str = Field(min_length=8,max_length=128)
    name: str = Field(min_length=1,max_length=100)
    phone: str = Field(pattern=r'^\+?[0-9][0-9 -]{5,23}$')
    email: str | None = Field(default=None,max_length=254)
class Login(Strict):
    username: str = Field(max_length=50)
    password: str = Field(max_length=128)
class Profile(Strict):
    name: str | None = Field(default=None,min_length=1,max_length=100)
    phone: str | None = Field(default=None,pattern=r'^\+?[0-9][0-9 -]{5,23}$')
    email: str | None = Field(default=None,max_length=254)
    avatar: str | None = Field(default=None,max_length=1000)
    @field_validator('avatar')
    @classmethod
    def safe_avatar(cls,v):
        if v and not v.startswith(('https://','http://')): raise ValueError('头像需为 HTTP(S) URL')
        return v
class Password(Strict):
    old_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8,max_length=128)
class ResourceInput(Strict):
    id: str = Field(min_length=1,max_length=80)
    name: str = Field(min_length=1,max_length=300)
    address: str = Field(min_length=1,max_length=1000)
    district: str = Field(default='',max_length=100)
    longitude: float = Field(ge=-180,le=180)
    latitude: float = Field(ge=-90,le=90)
    precision: str = ''
    source_url: str = ''
    returned_address: str = ''
    description: str = ''
    status: int = Field(default=1,ge=0,le=1)
class ResourcePatch(Strict):
    name: str | None = Field(default=None,min_length=1,max_length=300)
    address: str | None = Field(default=None,min_length=1,max_length=1000)
    district: str | None = None
    longitude: float | None = Field(default=None,ge=-180,le=180)
    latitude: float | None = Field(default=None,ge=-90,le=90)
    description: str | None = None
    status: int | None = Field(default=None,ge=0,le=1)
class PriceRequest(Strict):
    check_in: date
    check_out: date
    adults: int = Field(default=2,ge=1,le=8)

class UserPatch(Strict):
    role: str | None = Field(default=None,pattern=r'^(user|admin)$')
    status: int | None = Field(default=None,ge=0,le=1)
