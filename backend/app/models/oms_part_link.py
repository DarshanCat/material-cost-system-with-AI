"""
Link between an MMS conversion material item and the part number OMS uses for it.
OMS and MMS name the same bought-in block or profile differently, so the pair is stored once, by Stores or Admin.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class OmsPartLink(Base):
    __tablename__ = "oms_part_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    material_item_id: Mapped[int] = mapped_column(Integer, ForeignKey("material_items.id"), unique=True, nullable=False)
    oms_part_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
