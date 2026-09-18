from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ComponentOwner


async def resolve_owner(db: AsyncSession, probable_root_cause: str, failed_dependency: str | None) -> str:
    search_values = [value for value in [failed_dependency, probable_root_cause] if value]
    for value in search_values:
        normalized = value.lower()
        rows = (await db.execute(select(ComponentOwner))).scalars().all()
        for row in rows:
            if row.component_key.lower() in normalized or row.display_name.lower() in normalized:
                return row.owner_team
    return "Unassigned"
