"""Location helpers.

`/cities` and `/nearest` come from the restaurant records and are what the
delivery-location picker uses. `/search` and `/reverse` call Nominatim.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.services import geocoding_service, location_service
from app.services.geocoding_service import GeocodeError

router = APIRouter(prefix="/api/v1/location", tags=["location"])


class PlaceSuggestionOut(BaseModel):
    display_name: str
    lat: float
    lon: float
    city: str | None = None
    locality: str | None = None


class ReverseResult(BaseModel):
    lat: float
    lon: float
    city: str | None = None
    locality: str | None = None
    state: str | None = None
    postal_code: str | None = None
    display_name: str = ""


@router.get("/search", response_model=list[PlaceSuggestionOut])
def search_places(
    q: str = Query(min_length=2, max_length=200),
    _: User = Depends(get_current_user),
) -> list[PlaceSuggestionOut]:
    try:
        results = geocoding_service.search_places(q)
    except GeocodeError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Location search is temporarily unavailable. Please try again.",
        ) from None
    return [PlaceSuggestionOut(**vars(p)) for p in results]


@router.get("/reverse", response_model=ReverseResult)
def reverse_geocode(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    _: User = Depends(get_current_user),
) -> ReverseResult:
    try:
        result = geocoding_service.reverse_geocode(lat, lon)
    except GeocodeError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Location lookup is temporarily unavailable. Please try again.",
        ) from None
    return ReverseResult(**result)


class CityOut(BaseModel):
    city: str
    restaurant_count: int
    open_count: int


class Coordinates(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class NearestCityOut(BaseModel):
    city: str
    distance_km: float
    supported: bool


@router.get("/cities", response_model=list[CityOut])
def list_cities(db: Session = Depends(get_db)) -> list[dict]:
    """Cities that have restaurants, with counts."""
    return location_service.list_cities(db)


# POST so a visitor's coordinates do not end up in access logs
@router.post("/nearest", response_model=NearestCityOut)
def nearest_city(
    body: Coordinates,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    found = location_service.nearest_city(db, body.lat, body.lon)
    if found is None:
        raise HTTPException(status_code=404, detail="No restaurant coordinates available")
    return found
