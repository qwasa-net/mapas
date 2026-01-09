import asyncio
import os
import tempfile
import unittest
from typing import AsyncGenerator

from db import GeoManager, db
from httpx import ASGITransport, AsyncClient
from main import app
from models import Base, Geo, Mapa, MapType, ProjectionType
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

# Константы для тестов
W, H, N = 100, 150, 10


class TestMapAPI(unittest.IsolatedAsyncioTestCase):
    """
    Test case for Mapas API.
    Uses a temporary file-based SQLite DB created once per class.
    """

    @classmethod
    def setUpClass(cls) -> None:
        """Create a temporary DB file and populate it once before all tests."""
        cls.db_fd, cls.db_path = tempfile.mkstemp(suffix=".db")
        os.close(cls.db_fd)
        asyncio.run(cls._init_db_data())

    @classmethod
    def tearDownClass(cls) -> None:
        """Remove the temporary DB file after all tests."""
        if os.path.exists(cls.db_path):
            os.remove(cls.db_path)

    @classmethod
    async def _init_db_data(cls) -> None:
        """Helper to create tables and insert initial data."""
        engine = create_async_engine(f"sqlite+aiosqlite:///{cls.db_path}")

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

        async with session_maker() as session:
            mapa = Mapa(
                name="mapa",
                w=W,
                h=H,
                path="map.svg",
                type=MapType.CANVAS,
                projection=ProjectionType.SQUARE,
            )
            session.add(mapa)
            await session.flush()

            for i in range(N):
                geo = Geo(name=f"geo{i}", lng=(W / N) * i, lat=(H / N) * i, mapa_id=mapa.id)
                session.add(geo)

            await session.commit()

        await engine.dispose()

    async def asyncSetUp(self) -> None:
        """
        Setup run before EACH test.
        Connects to the existing file DB.
        """
        self.engine = create_async_engine(
            f"sqlite+aiosqlite:///{self.db_path}",
            poolclass=NullPool,
            echo=False,
            hide_parameters=False,
        )
        self.session_maker = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
            async with self.session_maker() as session:
                yield session

        app.dependency_overrides[db.get_session] = override_get_session

        self.client = AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        )

    async def asyncTearDown(self) -> None:
        """Cleanup after EACH test."""
        app.dependency_overrides.clear()
        await self.client.aclose()
        await self.engine.dispose()

    async def test_get_task(self) -> None:
        """Test GET /api/task structure."""
        rsp = await self.client.get("/api/task")
        self.assertEqual(rsp.status_code, 200)

        data = rsp.json()

        self.assertIn("id", data)
        self.assertIn("text", data)
        self.assertIn("mapa", data)
        self.assertIn("ts", data)

        mapa = data["mapa"]
        self.assertEqual(mapa["w"], W)
        self.assertEqual(mapa["h"], H)

    async def test_solve_task_correctly(self) -> None:
        """Test full flow: Get Task -> Solve it -> Check Answer."""
        rsp = await self.client.get("/api/task")
        self.assertEqual(rsp.status_code, 200)
        task = rsp.json()
        self.assertIn("id", task, str(task))
        task_id = task["id"]

        async with self.session_maker() as session:
            geo = await GeoManager.get_geo_by_id(session, task_id)
            self.assertIsNotNone(geo)
            target_x, target_y = geo.project_xy()

        payload = {"task_id": task_id, "x": target_x, "y": target_y}
        rsp = await self.client.post("/api/answer", json=payload)
        self.assertEqual(rsp.status_code, 200)

        result = rsp.json()
        self.assertEqual(result["score"], 1, str(result))
        self.assertLess(result["distance"], 0.01, str(result))

    async def test_solve_task_incorrectly(self) -> None:
        """Test getting a wrong answer (score 0)."""
        rsp = await self.client.get("/api/task")
        self.assertEqual(rsp.status_code, 200)
        task = rsp.json()
        self.assertIn("id", task, str(task))
        task_id = task["id"]
        payload = {"task_id": task_id, "x": 10**6, "y": 10**6}
        rsp = await self.client.post("/api/answer", json=payload)
        self.assertEqual(rsp.status_code, 200)

        result = rsp.json()
        self.assertEqual(result["score"], 0, str(result))
        self.assertGreater(result["distance"], 100, str(result))

    async def test_post_answer_not_found(self) -> None:
        """Test POST /answer with non-existent ID."""
        payload = {"task_id": 999999, "x": 0.5, "y": 0.5}
        rsp = await self.client.post("/api/answer", json=payload)
        self.assertEqual(rsp.status_code, 404)

    async def test_post_answer_validation_error(self) -> None:
        """Test POST /answer with missing fields."""
        payload = {"task_id": 1}  # Нет x и y
        rsp = await self.client.post("/api/answer", json=payload)
        self.assertEqual(rsp.status_code, 422)
