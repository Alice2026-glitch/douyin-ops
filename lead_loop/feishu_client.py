"""Minimal Feishu OpenAPI client for bitable-backed lead loop."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Iterable, Optional

import requests


def _iso_now() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _bitable_now() -> int:
    return int(datetime.utcnow().timestamp() * 1000)


@dataclass
class FeishuConfig:
    app_id: str
    app_secret: str
    app_token: str = ""
    owner_map: Optional[Dict[str, Any]] = None
    default_owner_id_type: str = "open_id"

    @classmethod
    def from_env(cls) -> "FeishuConfig":
        owner_map_raw = os.getenv("FEISHU_OWNER_MAP", "{}")
        try:
            owner_map = json.loads(owner_map_raw)
        except json.JSONDecodeError:
            owner_map = {}
        return cls(
            app_id=os.getenv("FEISHU_APP_ID", ""),
            app_secret=os.getenv("FEISHU_APP_SECRET", ""),
            app_token=os.getenv("FEISHU_BITABLE_APP_TOKEN", ""),
            owner_map=owner_map,
            default_owner_id_type=os.getenv("FEISHU_OWNER_ID_TYPE", "open_id"),
        )


@dataclass
class FeishuOwnerRef:
    id: str
    id_type: str = "open_id"

    def as_bitable_value(self) -> list[Dict[str, str]]:
        return [{"id": self.id}]


class FeishuOpenAPIError(RuntimeError):
    """Raised when Feishu OpenAPI returns an error."""


class FeishuOpenAPIClient:
    BASE_URL = "https://open.feishu.cn/open-apis"

    def __init__(self, config: FeishuConfig, session: Optional[requests.Session] = None):
        self.config = config
        self.session = session or requests.Session()
        self._tenant_access_token: Optional[str] = None

    def _tenant_token(self) -> str:
        if self._tenant_access_token:
            return self._tenant_access_token
        resp = self.session.post(
            f"{self.BASE_URL}/auth/v3/tenant_access_token/internal",
            json={"app_id": self.config.app_id, "app_secret": self.config.app_secret},
            timeout=15,
        )
        data = resp.json()
        if data.get("code", 0) != 0:
            raise FeishuOpenAPIError(f"tenant_access_token failed: {data}")
        self._tenant_access_token = data["tenant_access_token"]
        return self._tenant_access_token

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._tenant_token()}",
            "Content-Type": "application/json; charset=utf-8",
        }

    def ensure_configured(self) -> None:
        if not (self.config.app_id and self.config.app_secret and self.config.app_token):
            raise FeishuOpenAPIError("missing FEISHU_APP_ID/FEISHU_APP_SECRET/FEISHU_BITABLE_APP_TOKEN")

    def owner_value(self, owner_key: str) -> Iterable[Dict[str, str]]:
        return self.owner_ref(owner_key).as_bitable_value()

    def owner_ref(self, owner_key: str) -> FeishuOwnerRef:
        owner_config = (self.config.owner_map or {}).get(owner_key)
        if not owner_config:
            raise FeishuOpenAPIError(f"owner mapping not found for '{owner_key}'")
        if isinstance(owner_config, str):
            return FeishuOwnerRef(id=owner_config, id_type=self.config.default_owner_id_type)
        if isinstance(owner_config, dict):
            owner_id = str(owner_config.get("id", "")).strip()
            id_type = str(owner_config.get("id_type", self.config.default_owner_id_type)).strip() or self.config.default_owner_id_type
            if not owner_id:
                raise FeishuOpenAPIError(f"owner mapping missing id for '{owner_key}'")
            return FeishuOwnerRef(id=owner_id, id_type=id_type)
        raise FeishuOpenAPIError(f"unsupported owner mapping format for '{owner_key}'")

    def create_record(self, table_id: str, fields: Dict[str, Any], *, user_id_type: Optional[str] = None) -> Dict[str, Any]:
        self.ensure_configured()
        params: Dict[str, Any] = {}
        if user_id_type:
            params["user_id_type"] = user_id_type
        resp = self.session.post(
            f"{self.BASE_URL}/bitable/v1/apps/{self.config.app_token}/tables/{table_id}/records",
            headers=self._headers(),
            params=params,
            json={"fields": fields},
            timeout=20,
        )
        data = resp.json()
        self._raise_for_feishu_error("create_record", data)
        return data

    def update_record(
        self,
        table_id: str,
        record_id: str,
        fields: Dict[str, Any],
        *,
        user_id_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.ensure_configured()
        params: Dict[str, Any] = {}
        if user_id_type:
            params["user_id_type"] = user_id_type
        resp = self.session.put(
            f"{self.BASE_URL}/bitable/v1/apps/{self.config.app_token}/tables/{table_id}/records/{record_id}",
            headers=self._headers(),
            params=params,
            json={"fields": fields},
            timeout=20,
        )
        data = resp.json()
        self._raise_for_feishu_error("update_record", data)
        return data

    def list_records(
        self,
        table_id: str,
        page_size: int = 200,
        filter_formula: Optional[str] = None,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.ensure_configured()
        params: Dict[str, Any] = {"page_size": page_size}
        if filter_formula:
            params["filter"] = filter_formula
        if page_token:
            params["page_token"] = page_token
        resp = self.session.get(
            f"{self.BASE_URL}/bitable/v1/apps/{self.config.app_token}/tables/{table_id}/records",
            headers=self._headers(),
            params=params,
            timeout=20,
        )
        data = resp.json()
        self._raise_for_feishu_error("list_records", data)
        return data

    def iter_records(self, table_id: str, page_size: int = 200) -> Iterable[Dict[str, Any]]:
        page_token: Optional[str] = None
        while True:
            data = self.list_records(table_id, page_size=page_size, page_token=page_token)
            payload = data.get("data") or {}
            for item in payload.get("items") or []:
                yield item
            if not payload.get("has_more"):
                break
            page_token = payload.get("page_token")
            if not page_token:
                break

    def delete_record(self, table_id: str, record_id: str) -> Dict[str, Any]:
        self.ensure_configured()
        resp = self.session.delete(
            f"{self.BASE_URL}/bitable/v1/apps/{self.config.app_token}/tables/{table_id}/records/{record_id}",
            headers=self._headers(),
            timeout=20,
        )
        data = resp.json()
        self._raise_for_feishu_error("delete_record", data)
        return data

    def _raise_for_feishu_error(self, operation: str, data: Dict[str, Any]) -> None:
        code = data.get("code", 0)
        if code == 0:
            return
        message = f"{operation} failed: {data}"
        if code == 91403:
            message += " (Feishu returned 91403 Forbidden; verify the app has Bitable read/write permission and has been granted access to the target base/tables.)"
        raise FeishuOpenAPIError(message)

    def patch_system_status(
        self,
        table_id: str,
        record_id: str,
        *,
        last_run: bool = False,
        last_success: bool = False,
        error: Optional[str] = None,
    ) -> None:
        fields: Dict[str, Any] = {}
        if last_run:
            fields["最后运行时间"] = _bitable_now()
        if last_success:
            fields["最后成功时间"] = _bitable_now()
        if error is not None:
            fields["最近错误摘要"] = error
        if fields:
            self.update_record(table_id, record_id, fields)
