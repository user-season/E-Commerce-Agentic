from fastapi import APIRouter, Depends, HTTPException, status

from ..db import transaction
from ..dependencies import get_current_user
from ..schemas import LoginRequest, PasswordChangeRequest, ProfileUpdateRequest, RefreshRequest, RegisterRequest
from ..security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from ..utils import audit, json_ready, slugify


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _public_user(user: dict) -> dict:
    return json_ready({
        "id": user["public_id"],
        "email": user["email"],
        "phone": user.get("phone"),
        "full_name": user["full_name"],
        "role": user["role"],
        "status": user["status"],
        "email_verified": user["email_verified"],
        "loyalty_points": user.get("loyalty_points", 0),
        "created_at": user["created_at"],
    })


def _issue_session(cursor, user: dict) -> dict:
    access_token, expires_in = create_access_token(str(user["public_id"]), user["role"])
    refresh_token, token_hash, refresh_expires_at = create_refresh_token()
    cursor.execute(
        "INSERT INTO refresh_tokens(user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
        (user["id"], token_hash, refresh_expires_at),
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": _public_user(user),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest):
    if payload.role == "seller" and not payload.store_name:
        raise HTTPException(status_code=422, detail="Seller registration requires store_name")

    with transaction() as cursor:
        cursor.execute("SELECT 1 FROM users WHERE LOWER(email) = LOWER(%s)", (payload.email,))
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="Email đã được sử dụng")

        cursor.execute(
            """
            INSERT INTO users(email, phone, password_hash, full_name, role, status)
            VALUES (%s, %s, %s, %s, %s, 'active')
            RETURNING *
            """,
            (payload.email, payload.phone, hash_password(payload.password), payload.full_name, payload.role),
        )
        user = dict(cursor.fetchone())

        if payload.role == "seller":
            base_slug = slugify(payload.store_name or payload.full_name)
            cursor.execute("SELECT 1 FROM stores WHERE slug = %s", (base_slug,))
            store_slug = f"{base_slug}-{str(user['public_id'])[:8]}" if cursor.fetchone() else base_slug
            cursor.execute(
                """
                INSERT INTO stores(owner_id, name, slug, contact_email, contact_phone, status)
                VALUES (%s, %s, %s, %s, %s, 'pending')
                RETURNING id
                """,
                (user["id"], payload.store_name, store_slug, payload.email, payload.phone),
            )
            store_id = cursor.fetchone()["id"]
            audit(cursor, user["id"], "store.registered", "store", store_id)

        cursor.execute("INSERT INTO carts(user_id) VALUES (%s) ON CONFLICT DO NOTHING", (user["id"],))
        audit(cursor, user["id"], "user.registered", "user", user["public_id"], {"role": user["role"]})
        return _issue_session(cursor, user)


@router.post("/login")
def login(payload: LoginRequest):
    with transaction() as cursor:
        cursor.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(%s)", (payload.email,))
        user = cursor.fetchone()
        if not user or not verify_password(payload.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không đúng")
        if user["status"] != "active":
            raise HTTPException(status_code=403, detail="Tài khoản không hoạt động")

        cursor.execute("UPDATE users SET last_login_at = NOW() WHERE id = %s", (user["id"],))
        audit(cursor, user["id"], "user.login", "user", user["public_id"])
        return _issue_session(cursor, dict(user))


@router.post("/refresh")
def refresh(payload: RefreshRequest):
    digest = hash_refresh_token(payload.refresh_token)
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT rt.id AS refresh_id, u.*
            FROM refresh_tokens rt
            JOIN users u ON u.id = rt.user_id
            WHERE rt.token_hash = %s
              AND rt.revoked_at IS NULL
              AND rt.expires_at > NOW()
            FOR UPDATE
            """,
            (digest,),
        )
        user = cursor.fetchone()
        if not user or user["status"] != "active":
            raise HTTPException(status_code=401, detail="Refresh token không hợp lệ")

        cursor.execute("UPDATE refresh_tokens SET revoked_at = NOW() WHERE id = %s", (user["refresh_id"],))
        return _issue_session(cursor, dict(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            "UPDATE refresh_tokens SET revoked_at = NOW() WHERE user_id = %s AND token_hash = %s",
            (user["id"], hash_refresh_token(payload.refresh_token)),
        )


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return _public_user(user)


@router.patch("/me")
def update_profile(payload: ProfileUpdateRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            "UPDATE users SET full_name=%s,phone=%s,updated_at=NOW() WHERE id=%s RETURNING *",
            (payload.full_name, payload.phone, user["id"]),
        )
        updated = dict(cursor.fetchone())
        audit(cursor, user["id"], "user.profile_updated", "user", user["public_id"])
        return _public_user(updated)


@router.post("/password", status_code=204)
def change_password(payload: PasswordChangeRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("SELECT password_hash FROM users WHERE id=%s", (user["id"],))
        row = cursor.fetchone()
        if not verify_password(payload.current_password, row["password_hash"]):
            raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng")
        cursor.execute("UPDATE users SET password_hash=%s,updated_at=NOW() WHERE id=%s", (hash_password(payload.new_password), user["id"]))
        cursor.execute("UPDATE refresh_tokens SET revoked_at=NOW() WHERE user_id=%s AND revoked_at IS NULL", (user["id"],))
        audit(cursor, user["id"], "user.password_changed", "user", user["public_id"])
