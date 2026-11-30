import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_and_login_flow(async_client: AsyncClient):
    # 1. Register a new user
    register_payload = {
        "email": "auranaut@aurarag.io",
        "password": "StarlightPassword99!",
        "full_name": "Aura Pilot",
    }
    reg_res = await async_client.post("/api/v1/auth/register", json=register_payload)
    assert reg_res.status_code == 201
    user_data = reg_res.json()
    assert user_data["email"] == "auranaut@aurarag.io"
    assert user_data["full_name"] == "Aura Pilot"
    assert "id" in user_data

    # 2. Prevent duplicate email registration
    dup_res = await async_client.post("/api/v1/auth/register", json=register_payload)
    assert dup_res.status_code == 409

    # 3. Login with invalid password
    bad_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "auranaut@aurarag.io", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # 4. Login with valid password
    login_res = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "auranaut@aurarag.io", "password": "StarlightPassword99!"},
    )
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    assert "refresh_token" in token_data
    assert token_data["token_type"] == "bearer"

    # 5. Access protected /me endpoint
    headers = {"Authorization": f"Bearer {token_data['access_token']}"}
    me_res = await async_client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "auranaut@aurarag.io"

    # 6. Refresh token
    refresh_res = await async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": token_data["refresh_token"]},
    )
    assert refresh_res.status_code == 200
    new_tokens = refresh_res.json()
    assert "access_token" in new_tokens
