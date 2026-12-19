from __future__ import annotations

from io import BytesIO

import httpx
import pytest
from openpyxl import load_workbook

from tests.conftest import TEST_BOT_API_KEY, login_headers


class TestAuth:
    async def test_login_refresh_logout_and_me(self, api_client: httpx.AsyncClient) -> None:
        login_resp = await api_client.post(
            "/api/auth/login",
            json={"login": "master", "password": "MasterPass123!"},
        )
        assert login_resp.status_code == 200
        data = login_resp.json()
        assert data["user"]["role"] == "master_manager"
        assert data["user"]["max_linked"] is False

        headers = {"Authorization": f"Bearer {data['access_token']}"}
        me_resp = await api_client.get("/api/auth/me", headers=headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["login"] == "master"

        refresh_resp = await api_client.post(
            "/api/auth/refresh",
            json={"refresh_token": data["refresh_token"]},
        )
        assert refresh_resp.status_code == 200
        new_refresh = refresh_resp.json()["refresh_token"]

        replay_resp = await api_client.post(
            "/api/auth/refresh",
            json={"refresh_token": data["refresh_token"]},
        )
        assert replay_resp.status_code == 401

        logout_resp = await api_client.post(
            "/api/auth/logout",
            headers=headers,
            json={"refresh_token": new_refresh},
        )
        assert logout_resp.status_code == 200

        after_logout = await api_client.post(
            "/api/auth/refresh",
            json={"refresh_token": new_refresh},
        )
        assert after_logout.status_code == 401

    async def test_invalid_credentials_returns_401(
        self,
        api_client: httpx.AsyncClient,
    ) -> None:
        resp = await api_client.post(
            "/api/auth/login",
            json={"login": "master", "password": "WrongPassword!"},
        )
        assert resp.status_code == 401


class TestBranches:
    async def test_crud_and_rbac(self, api_client: httpx.AsyncClient) -> None:
        master_headers = await login_headers(api_client, "master", "MasterPass123!")
        manager_headers = await login_headers(api_client, "manager1", "ManagerPass123!")
        bot_headers = {"X-API-Key": TEST_BOT_API_KEY}

        forbidden = await api_client.post(
            "/api/branches",
            headers=manager_headers,
            json={"code": "1", "name": "Центральный", "sheet_name": "Центр"},
        )
        assert forbidden.status_code == 403

        created = await api_client.post(
            "/api/branches",
            headers=master_headers,
            json={
                "code": "1",
                "name": "Центральный",
                "sheet_name": "Центр",
                "address": "Волгоград, пр-т Ленина, 25",
                "phone": "+79990001122",
            },
        )
        assert created.status_code == 201
        branch_id = created.json()["id"]
        assert created.json()["code"] == "1"
        assert created.json()["sheet_name"] == "Центр"
        assert created.json()["created_via"] == "web"
        assert created.json()["created_by_id"] is not None

        duplicate_code = await api_client.post(
            "/api/branches",
            headers=master_headers,
            json={"code": "1", "name": "Другой", "sheet_name": "Друг"},
        )
        assert duplicate_code.status_code == 409

        bot_list = await api_client.get("/api/branches", headers=bot_headers)
        assert bot_list.status_code == 200
        assert len(bot_list.json()) == 1

        updated = await api_client.put(
            f"/api/branches/{branch_id}",
            headers=master_headers,
            json={
                "code": "10",
                "name": "Центральный",
                "sheet_name": "Центр-2",
                "address": "Новый адрес",
                "phone": "+79990001122",
                "is_active": False,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["code"] == "10"
        assert updated.json()["sheet_name"] == "Центр-2"
        assert updated.json()["is_active"] is False
        assert updated.json()["updated_via"] == "web"
        assert updated.json()["address"] == "Новый адрес"

        deleted = await api_client.delete(
            f"/api/branches/{branch_id}",
            headers=master_headers,
        )
        assert deleted.status_code == 204


class TestAgeGroups:
    async def test_crud_uniqueness_and_rbac(self, api_client: httpx.AsyncClient) -> None:
        master_headers = await login_headers(api_client, "master", "MasterPass123!")
        manager_headers = await login_headers(api_client, "manager1", "ManagerPass123!")

        forbidden = await api_client.post(
            "/api/age-groups",
            headers=manager_headers,
            json={"code": "2", "name": "Средняя"},
        )
        assert forbidden.status_code == 403

        created = await api_client.post(
            "/api/age-groups",
            headers=master_headers,
            json={
                "code": "2",
                "name": "Средняя (7-12 лет)",
                "min_age": 7,
                "max_age": 12,
            },
        )
        assert created.status_code == 201
        group_id = created.json()["id"]
        assert created.json()["code"] == "2"

        dup = await api_client.post(
            "/api/age-groups",
            headers=master_headers,
            json={"code": "2", "name": "Дубль"},
        )
        assert dup.status_code == 409

        updated = await api_client.put(
            f"/api/age-groups/{group_id}",
            headers=master_headers,
            json={
                "code": "2",
                "name": "Средняя обновлённая",
                "min_age": 7,
                "max_age": 12,
                "is_active": False,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["is_active"] is False

        active_list = await api_client.get(
            "/api/age-groups?active_only=true",
            headers=manager_headers,
        )
        assert active_list.status_code == 200
        assert len(active_list.json()) == 0

        deleted = await api_client.delete(
            f"/api/age-groups/{group_id}",
            headers=master_headers,
        )
        assert deleted.status_code == 204


class TestApplications:
    @pytest.mark.parametrize(
        ("query_string", "expected_count"),
        [
            ("branch=&age_group=&trial_date=&status=", 2),
            ("branch=Центральный&age_group=&trial_date=&status=", 1),
            ("branch=&age_group=средняя&trial_date=&status=", 1),
            ("branch=&age_group=&trial_date=2026-12-20&status=", 1),
            ("branch=&age_group=&trial_date=&status=confirmed", 2),
        ],
    )
    async def test_filters_with_empty_params(
        self,
        api_client: httpx.AsyncClient,
        query_string: str,
        expected_count: int,
    ) -> None:
        master_headers = await login_headers(api_client, "master", "MasterPass123!")
        manager_headers = await login_headers(api_client, "manager1", "ManagerPass123!")

        b1 = await api_client.post(
            "/api/branches",
            headers=master_headers,
            json={"code": "2", "name": "Центральный", "sheet_name": "Центр"},
        )
        b2 = await api_client.post(
            "/api/branches",
            headers=master_headers,
            json={"code": "3", "name": "Дзержинский", "sheet_name": "Дзерж"},
        )
        g1 = await api_client.post(
            "/api/age-groups",
            headers=master_headers,
            json={"code": "2", "name": "средняя"},
        )
        g2 = await api_client.post(
            "/api/age-groups",
            headers=master_headers,
            json={"code": "3", "name": "старшая"},
        )

        a1 = await api_client.post(
            "/api/applications",
            headers=manager_headers,
            json={
                "branch_id": b1.json()["id"],
                "age_group_id": g1.json()["id"],
                "child_name": "Артём",
                "child_age": 10,
                "parent_name": "Анна",
                "parent_phone": "+79991112233",
                "trial_date": "2026-12-20",
            },
        )
        assert a1.status_code == 201
        assert a1.json()["status"] == "confirmed"
        assert a1.json()["created_via"] == "web"
        assert a1.json()["age_group"] == "2.2.26"
        assert a1.json()["branch_code"] == "2"
        assert a1.json()["is_exported_to_sheets"] is False
        assert a1.json()["sheet_exported_at"] is None
        assert a1.json()["created_by_login"] == "manager1"
        assert a1.json()["created_by_name"] is not None

        a2 = await api_client.post(
            "/api/applications",
            headers=master_headers,
            json={
                "branch_id": b2.json()["id"],
                "age_group_id": g2.json()["id"],
                "child_name": "София",
                "child_age": 14,
                "parent_name": "Елена",
                "parent_phone": "+79992223344",
                "trial_date": "2026-12-22",
            },
        )
        assert a2.status_code == 201
        assert a2.json()["age_group"] == "3.3.26"

        filtered = await api_client.get(
            f"/api/applications?{query_string}",
            headers=manager_headers,
        )
        assert filtered.status_code == 200
        assert filtered.json()["total"] == expected_count

    async def test_max_bot_premoderated_flow_and_status_patch(
        self,
        api_client: httpx.AsyncClient,
    ) -> None:
        master_headers = await login_headers(api_client, "master", "MasterPass123!")
        manager_headers = await login_headers(api_client, "manager1", "ManagerPass123!")
        bot_headers = {"X-API-Key": TEST_BOT_API_KEY}

        branch_resp = await api_client.post(
            "/api/branches",
            headers=master_headers,
            json={"code": "5", "name": "Ворошиловский", "sheet_name": "Ворош"},
        )
        branch_id = branch_resp.json()["id"]
        group_resp = await api_client.post(
            "/api/age-groups",
            headers=master_headers,
            json={"code": "2", "name": "средняя"},
        )
        assert group_resp.status_code == 201

        token_resp = await api_client.post(
            "/api/managers/me/max-link-token",
            headers=manager_headers,
        )
        assert token_resp.status_code == 201
        link_code = token_resp.json()["code"]

        linked = await api_client.post(
            "/api/managers/link-max",
            headers=bot_headers,
            json={"code": link_code, "max_id": 777001, "max_chat_id": 888001},
        )
        assert linked.status_code == 200
        assert linked.json()["max_linked"] is True

        recipients = await api_client.get(
            "/api/managers/max-recipients",
            headers=bot_headers,
        )
        assert recipients.status_code == 200
        assert len(recipients.json()) == 1
        assert recipients.json()[0]["max_chat_id"] == 888001

        denied = await api_client.post(
            "/api/applications",
            headers={**bot_headers, "X-Max-User-Id": "999999"},
            json={
                "branch_id": branch_id,
                "age_group": "средняя",
                "child_name": "Спам",
                "child_age": 9,
                "parent_name": "Тест",
                "parent_phone": "+79990000000",
            },
        )
        assert denied.status_code == 403

        created = await api_client.post(
            "/api/applications",
            headers={**bot_headers, "X-Max-User-Id": "777001"},
            json={
                "branch_id": branch_id,
                "age_group": "средняя",
                "child_name": "Максим",
                "child_age": 11,
                "parent_name": "Ольга",
                "parent_phone": "+79995556677",
                "applicant_max_id": 555001,
                "applicant_max_chat_id": 666001,
            },
        )
        assert created.status_code == 201
        app_id = created.json()["id"]
        assert created.json()["created_via"] == "max_bot"
        assert created.json()["status"] == "confirmed"
        assert created.json()["user_id"] is not None

        patched = await api_client.patch(
            f"/api/applications/{app_id}/status",
            headers={**bot_headers, "X-Max-User-Id": "777001"},
            json={"status": "completed"},
        )
        assert patched.status_code == 200
        assert patched.json()["status"] == "completed"
        assert patched.json()["status_changed_via"] == "max_bot"


class TestExportAndBroadcast:
    async def test_xlsx_export_and_broadcast_stub(
        self,
        api_client: httpx.AsyncClient,
    ) -> None:
        master_headers = await login_headers(api_client, "master", "MasterPass123!")
        manager_headers = await login_headers(api_client, "manager1", "ManagerPass123!")
        bot_headers = {"X-API-Key": TEST_BOT_API_KEY}

        b_resp = await api_client.post(
            "/api/branches",
            headers=master_headers,
            json={"code": "6", "name": "Краснооктябрьский", "sheet_name": "Красноокт"},
        )
        g_resp = await api_client.post(
            "/api/age-groups",
            headers=master_headers,
            json={"code": "3", "name": "старшая"},
        )
        await api_client.post(
            "/api/applications",
            headers=manager_headers,
            json={
                "branch_id": b_resp.json()["id"],
                "age_group_id": g_resp.json()["id"],
                "child_name": "Алиса",
                "child_age": 15,
                "parent_name": "Ирина",
                "parent_phone": "+79997778899",
                "trial_date": "2026-12-25",
            },
        )

        export_resp = await api_client.get(
            "/api/applications/export?branch=Краснооктябрьский",
            headers=manager_headers,
        )
        assert export_resp.status_code == 200
        wb = load_workbook(BytesIO(export_resp.content))
        ws = wb.active
        assert ws is not None
        assert ws.max_row == 2
        assert ws.cell(row=2, column=5).value == "6.3.26"
        assert ws.cell(row=2, column=6).value == "Алиса"

        await api_client.post(
            "/api/users/max",
            headers=bot_headers,
            json={"max_id": 1001, "max_chat_id": 2001, "full_name": "Родитель 1"},
        )
        await api_client.post(
            "/api/users/max",
            headers=bot_headers,
            json={"max_id": 1002, "max_chat_id": 2002, "full_name": "Родитель 2"},
        )

        forbidden_bc = await api_client.post(
            "/api/broadcasts/max",
            headers=manager_headers,
            json={"message": "Привет!"},
        )
        assert forbidden_bc.status_code == 403

        bc_resp = await api_client.post(
            "/api/broadcasts/max",
            headers=master_headers,
            json={"message": "Открыт набор на осенний курс!"},
        )
        assert bc_resp.status_code == 202
        assert bc_resp.json()["implemented"] is False
        assert bc_resp.json()["recipient_count"] == 2
