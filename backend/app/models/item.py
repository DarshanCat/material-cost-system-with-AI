from sqlalchemy import String, Boolean, Text, ForeignKey, Integer, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship, deferred
from app.db.base import Base, TimestampMixin


ISSUE_METHODS = ("FIFO", "LIFO")


class MaterialItem(Base, TimestampMixin):
    __tablename__ = "material_items"
    __table_args__ = (
        CheckConstraint("issue_method IN ('FIFO', 'LIFO')", name="issue_method_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    subcategory: Mapped[str | None] = mapped_column(String(50), nullable=True)
    base_uom_id: Mapped[int] = mapped_column(Integer, ForeignKey("uoms.id"), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Default order in which GRN lots are proposed when this item is issued (Issue Method & GRN Lots design, Sheet 1).
    # Changing it affects future issues only. Phase 1 only stores and shows it; issuing does not use it yet.
    issue_method: Mapped[str] = mapped_column(String(4), nullable=False, default="FIFO", server_default="FIFO")
    # Bought-in blocks / profiles counted in pieces that the OMS Planner may use for conversion. Visible to OMS only when true.
    is_conversion_material: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")

    # Reconciliation category is proposed in Migration 010 (unapplied).
    # Exposed as a property to prevent SQLAlchemy selecting an unmigrated database column.
    @property
    def reconciliation_category(self) -> str | None:
        return getattr(self, "_reconciliation_category", None)

    @reconciliation_category.setter
    def reconciliation_category(self, val: str | None) -> None:
        self._reconciliation_category = val

    oms_part_link = relationship("OmsPartLink", uselist=False, lazy="select")

    @property
    def oms_part_number(self) -> str | None:
        return self.oms_part_link.oms_part_number if self.oms_part_link else None

    # Relationships
    department = relationship("Department", back_populates="items")
    base_uom = relationship("UOM", back_populates="items")
    item_requests = relationship("ItemRequest", back_populates="linked_item")
