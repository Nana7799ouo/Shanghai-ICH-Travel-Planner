"""Inspectable source/registry inventory in the same local business database."""
from sqlalchemy import String, JSON
from sqlalchemy.orm import Mapped,mapped_column
from app.database import Base

class ICHProject(Base):
    __tablename__='ich_projects'
    id:Mapped[str]=mapped_column(String(80),primary_key=True)
    name:Mapped[str]=mapped_column(String(300))
    category:Mapped[str]=mapped_column(String(100))
    registry_source:Mapped[str]=mapped_column(String(2000))
    protection_units:Mapped[list]=mapped_column(JSON)

class KnowledgeDocument(Base):
    __tablename__='knowledge_documents'
    id:Mapped[str]=mapped_column(String(160),primary_key=True)
    title:Mapped[str]=mapped_column(String(500))
    url:Mapped[str]=mapped_column(String(2000))
    content_sha256:Mapped[str]=mapped_column(String(64))
    source_sha256:Mapped[str]=mapped_column(String(64),default='')
    kind:Mapped[str]=mapped_column(String(50))
    text:Mapped[str]=mapped_column(String)
    project_id:Mapped[str]=mapped_column(String(80),default='')
    venue_id:Mapped[str]=mapped_column(String(80),default='')
    chroma_id:Mapped[str]=mapped_column(String(160))
    provenance:Mapped[dict]=mapped_column(JSON)

class VenueProjectLink(Base):
    __tablename__='venue_project_links'
    id:Mapped[str]=mapped_column(String(160),primary_key=True)
    venue_id:Mapped[str]=mapped_column(String(80),index=True)
    project_id:Mapped[str]=mapped_column(String(80),index=True)
    association_basis:Mapped[str]=mapped_column(String(100))
    evidence_url:Mapped[str]=mapped_column(String(2000))
