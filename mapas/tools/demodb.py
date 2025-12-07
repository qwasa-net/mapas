"""demodb builder (Async)"""

import asyncio

from db import db
from models import Geo, Mapa, MapType, ProjectionType
from settings import settings


def generate_cities() -> tuple[dict, list]:
    """Demo cities."""
    mapa_data = {
        "name": "world map (equirectangular)",
        "w": 2160,
        "h": 1080,
        "path": "map-equirectangular.svg",
        "projection": ProjectionType.EQUIRECTANGULAR,
        "type": MapType.WORLDMAP,
    }
    geo_data = [
        {"name": "SPB", "lng": 30.33509, "lat": 59.93428},
        {"name": "Mexico", "lng": -99.133208, "lat": 19.432608},
        {"name": "BKK", "lng": 100.750112, "lat": 13.689999},
        {"name": "Santiago", "lng": -70.673676, "lat": -33.447487},
        {"name": "london", "lng": -0.118092, "lat": 51.509865},
        {"name": "NY", "lng": -73.935242, "lat": 40.730610},
        {"name": "Z", "lng": 0, "lat": 0},
    ]
    return mapa_data, geo_data


def generate_testscreen(w: int = 1280, h: int = 720, n: int = 5) -> tuple[dict, list]:
    """Demo points grid."""
    mapa_data = {
        "name": "testscreen",
        "w": w,
        "h": h,
        "path": "map-testscreen.svg",
        "projection": ProjectionType.SQUARE,
        "type": MapType.CANVAS,
    }
    geo_data = []
    for i in range(n):
        for j in range(n):
            geo = {"name": f"{i}×{j}", "lng": w / n * (i + 0.5), "lat": h / n * (j + 0.5)}
            geo_data.append(geo)
    return mapa_data, geo_data


async def create_dataset(session: object, mapa_data: dict, geo_data: list[dict]) -> None:
    """Helper to insert a map and its points."""
    print(f"Creating map: {mapa_data['name']}...")

    mapa = Mapa(**mapa_data)
    session.add(mapa)
    await session.flush()

    for d in geo_data:
        geo = Geo(
            name=d["name"],
            lat=d["lat"],
            lng=d["lng"],
            mapa_id=mapa.id,
        )
        session.add(geo)

    print(f"  Added {len(geo_data)} points.")


async def main() -> None:
    """demodb builder entry point"""

    print(f"Connecting to: {settings.database_url}")
    db.init(settings.database_url)

    print("Recreating tables...")
    await db.drop_tables()
    await db.create_tables()

    async with db.session_maker() as session:
        m_data, g_data = generate_testscreen()
        await create_dataset(session, m_data, g_data)

        m_data, g_data = generate_cities()
        await create_dataset(session, m_data, g_data)


if __name__ == "__main__":
    asyncio.run(main())
