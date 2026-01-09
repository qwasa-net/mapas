"""sqlalchemy models definitions."""

import enum
import math
from typing import Any, List, Optional

from sqlalchemy import JSON, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class ProjectionType(enum.IntEnum):
    SQUARE = 1
    EQUIRECTANGULAR = 2
    MERCATOR = 3


class MapType(enum.IntEnum):
    WORLDMAP = 1
    CANVAS = 2


class Base(DeclarativeBase):
    pass


class Geo(Base):
    """Geo -- geo object with name and coordinates."""

    __tablename__ = "geos"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    lat: Mapped[float] = mapped_column()
    lng: Mapped[float] = mapped_column()
    poly: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extra: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)

    mapa_id: Mapped[int] = mapped_column(ForeignKey("mapas.id"))

    mapa: Mapped["Mapa"] = relationship(back_populates="geos")

    def project_xy(self) -> tuple[float, float]:
        """Calculate a point (x,y) on the map canvas from geo coordinates."""
        return self.mapa.project_xy(self.lng, self.lat)

    def project_lnglat(
        self,
        x: float | None = None,
        y: float | None = None,
    ) -> tuple[float, float]:
        """Calculate geo coordinates from the point on the canvas (x,y)."""
        target_x = x if x is not None else self.lng
        target_y = y if y is not None else self.lat
        return self.mapa.project_lnglat(target_x, target_y)

    def distance(self, lng: float, lat: float) -> float:
        """Get distance for some (lng,lat) point"""
        return self.mapa.distance(self.lng, self.lat, lng, lat)


class Mapa(Base):
    """Mapa -- map image file."""

    __tablename__ = "mapas"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)

    projection: Mapped[ProjectionType] = mapped_column(
        Integer,
        default=ProjectionType.EQUIRECTANGULAR,
    )
    type: Mapped[MapType] = mapped_column(
        Integer,
        default=MapType.CANVAS,
    )

    path: Mapped[str] = mapped_column(String(255), index=True)

    w: Mapped[int] = mapped_column(default=360)
    h: Mapped[int] = mapped_column(default=180)

    ox: Mapped[int] = mapped_column(default=0)
    oy: Mapped[int] = mapped_column(default=0)

    geos: Mapped[List["Geo"]] = relationship(
        back_populates="mapa",
        cascade="all, delete-orphan",
    )

    def project_xy(self, lng: float, lat: float) -> tuple[float, float]:
        """Calculate a point (x,y) on the map canvas from geo coordinates."""

        if self.projection == ProjectionType.SQUARE:
            x = lng / self.w
            y = lat / self.h
            return x, y

        if self.projection == ProjectionType.EQUIRECTANGULAR:
            x = (180 + lng) / 360
            y = (90 - lat) / 180
            return x, y

        if self.projection == ProjectionType.MERCATOR:
            raise NotImplementedError("Mercator projection not implemented yet!")

        raise ValueError(f"Unknown projection type: {self.projection}")

    def project_lnglat(self, x: float, y: float) -> tuple[float, float]:
        """Calculate geo coordinates from the point on the canvas (x,y)."""

        if self.projection == ProjectionType.SQUARE:
            lng = x * self.w
            lat = y * self.h
            return lng, lat

        if self.projection == ProjectionType.EQUIRECTANGULAR:
            lng = -180 + x * 360
            lat = 90 - y * 180
            return lng, lat

        if self.projection == ProjectionType.MERCATOR:
            raise NotImplementedError("Mercator projection not implemented yet!")

        raise ValueError(f"Unknown projection type: {self.projection}")

    def distance(
        self,
        lng1: float,
        lat1: float,
        lng2: float,
        lat2: float,
        radius: float = 6371,
    ) -> float:
        """
        Calculate the great circle distance between two points on the earth.

        For World Maps:
        lat,lng — specified in decimal degrees,
        radius = 6371  — radius of earth in kilometers (use 3956 for miles).
        src: https://stackoverflow.com/questions/4913349/
        """
        if self.type == MapType.CANVAS:
            return math.sqrt((lng1 - lng2) ** 2 + (lat1 - lat2) ** 2)

        if self.type == MapType.WORLDMAP:
            # convert decimal degrees to radians
            lng1, lat1, lng2, lat2 = map(math.radians, [lng1, lat1, lng2, lat2])
            # haversine formula
            dlon, dlat = lng2 - lng1, lat2 - lat1
            a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
            c = 2 * math.asin(math.sqrt(a))
            return c * radius

        raise ValueError(f"Unknown map type: {self.type}")
