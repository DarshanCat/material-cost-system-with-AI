"""
Create the "Rejected Castings for Melting" stock item (Foundry · Raw Material · KG) the standard way, if it does not exist yet.

For DEMO / LOCAL databases. In production the business should create this item through the normal item request and
approval process instead, then put its code in OMS_MELTING_ITEM_CODE. This script follows the same Nomenclature Standard
(permanent code from the registry, audit entry) so the item is indistinguishable from an approved one.

Usage (from backend/):  python -m app.maintenance.ensure_melting_item
Prints the item code to use for OMS_MELTING_ITEM_CODE.
"""
from datetime import datetime, timezone

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.department import Department
from app.models.item import MaterialItem
from app.models.item_code import ItemCodeRegistry, ItemMasterAction, ItemMasterAuditLog
from app.models.uom import UOM
from app.services import item_nomenclature as std
from app.services.item_code_service import ItemCodeService

ITEM_NAME = "Rejected Castings for Melting"
DEPARTMENT_CODE = "FDY"
CATEGORY_CODE = "RM"


def ensure_melting_item(db) -> MaterialItem:
    dept = db.execute(select(Department).where(Department.code == DEPARTMENT_CODE)).scalar_one()
    uom = db.execute(select(UOM).where(UOM.code == "KG")).scalar_one()
    existing = db.execute(select(MaterialItem).where(MaterialItem.name == ITEM_NAME, MaterialItem.department_id == dept.id)).scalar_one_or_none()
    if existing is not None:
        return existing
    svc = ItemCodeService(db)
    code, serial = svc.allocate_code(DEPARTMENT_CODE, CATEGORY_CODE)
    now = datetime.now(timezone.utc)
    category_name = std.CATEGORIES[CATEGORY_CODE].name
    item = MaterialItem(
        item_code=code, name=ITEM_NAME, department_id=dept.id, category=category_name, base_uom_id=uom.id,
        description="Castings rejected by the OMS Material Review Board and sent for melting. Stock is created automatically from OMS "
                    "Planner decisions and issued to a department with a normal Material Issue slip.",
        is_active=True,
    )
    db.add(item)
    db.flush()
    db.add(ItemCodeRegistry(
        item_code=code, department_code=DEPARTMENT_CODE, category_code=CATEGORY_CODE, serial=serial, material_item_id=item.id,
        item_request_id=None, standard_version=std.STANDARD_VERSION, issued_by="system:oms-melting-item", issued_at=now,
    ))
    db.add(ItemMasterAuditLog(
        material_item_id=item.id, item_code=code, action=ItemMasterAction.REGISTERED,
        new_value=f"{code} | {ITEM_NAME} | {category_name} | KG", reason="Stock item for OMS rejected castings sent for melting.",
        item_request_id=None, actor_id="system:oms-melting-item", actor_role="System", timestamp=now,
    ))
    db.flush()
    return item


if __name__ == "__main__":
    with SessionLocal() as session:
        melting_item = ensure_melting_item(session)
        session.commit()
        print(melting_item.item_code)
