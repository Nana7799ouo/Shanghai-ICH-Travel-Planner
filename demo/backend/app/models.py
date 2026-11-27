from sqlalchemy import String, Integer, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base
class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(10), default='user')
    phone: Mapped[str] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    avatar: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    status: Mapped[int] = mapped_column(Integer, default=1)
class AuthToken(Base):
    __tablename__ = 'auth_tokens'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    expires_at: Mapped[float] = mapped_column(Float)
class Resource:
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(300))
    address: Mapped[str] = mapped_column(String(1000))
    district: Mapped[str] = mapped_column(String(100), default='')
    longitude: Mapped[float] = mapped_column(Float)
    latitude: Mapped[float] = mapped_column(Float)
    precision: Mapped[str] = mapped_column(String(100), default='')
    source_url: Mapped[str] = mapped_column(String(2000), default='')
    returned_address: Mapped[str] = mapped_column(String(2000), default='')
    description: Mapped[str] = mapped_column(String, default='')
    status: Mapped[int] = mapped_column(Integer, default=1)
class Hotel(Resource, Base):
    __tablename__ = 'hotels'
class Venue(Resource, Base):
    __tablename__ = 'venues'
