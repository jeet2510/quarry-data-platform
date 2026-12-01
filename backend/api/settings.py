from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user
from db import get_db
from models import User
from models.crypto import decrypt, encrypt
from schemas import ApiKeyIn, ApiKeysOut, ApiKeyStatus

router = APIRouter(prefix="/settings", tags=["settings"])


def _status(user: User) -> ApiKeysOut:
    key = decrypt(user.google_maps_api_key_enc) if user.google_maps_api_key_enc else None
    return ApiKeysOut(google_maps=ApiKeyStatus(configured=bool(key), last4=key[-4:] if key else None))


@router.get("/api-keys", response_model=ApiKeysOut)
async def get_keys(user: User = Depends(get_current_user)):
    return _status(user)


@router.put("/api-keys/google-maps", response_model=ApiKeysOut)
async def set_google_maps_key(body: ApiKeyIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user.google_maps_api_key_enc = encrypt(body.key)
    await db.commit()
    return _status(user)


@router.delete("/api-keys/google-maps", response_model=ApiKeysOut)
async def delete_google_maps_key(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user.google_maps_api_key_enc = None
    await db.commit()
    return _status(user)