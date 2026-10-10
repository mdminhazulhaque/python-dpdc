#!/usr/bin/env python3
"""
DPDC (Dhaka Power Distribution Company) prepaid API client.

Stateless core engine: construct with a customer number, call methods, get back
plain dicts. Authentication uses a fixed app-level client id/secret to fetch a
short-lived access token transparently (there is no per-user login), and no
file/env I/O happens here, so the class is safe to instantiate per-request
inside FastAPI, Django, or any web framework.
"""

from typing import Dict, Any

import requests


class DpdcPrepaid:
    """Client for the DPDC prepaid electricity account API (GraphQL)."""

    AUTH_URL = "https://amiapp.dpdc.org.bd/auth/login/generate-bearer"
    USAGE_URL = "https://amiapp.dpdc.org.bd/usage/usage-service"

    CLIENT_ID = "auth-ui"
    CLIENT_SECRET = "0yFsAl4nN9jX1GGkgOrvpUxDarf2DT40"
    TENANT_CODE = "DPDC"
    TIMEOUT = 30

    def __init__(self, customer_number: str) -> None:
        self.customer_number = str(customer_number)
        self._access_token = None

    def _get_access_token(self) -> str:
        """Fetch (and cache for this instance) the app-level access token."""
        if self._access_token:
            return self._access_token

        headers = {
            "clientId": self.CLIENT_ID,
            "clientSecret": self.CLIENT_SECRET,
            "tenantCode": self.TENANT_CODE,
            "Content-Type": "application/json",
        }
        response = requests.post(self.AUTH_URL, headers=headers, json={}, timeout=self.TIMEOUT)
        response.raise_for_status()

        self._access_token = response.json().get("access_token")
        if not self._access_token:
            raise RuntimeError("Failed to get access token from DPDC response")
        return self._access_token

    def _make_graphql_request(self, query: str) -> Dict[str, Any]:
        access_token = self._get_access_token()
        headers = {
            "Authorization": f"Bearer {access_token}",
            "accesstoken": access_token,
            "tenantCode": self.TENANT_CODE,
            "Content-Type": "application/json",
        }
        response = requests.post(self.USAGE_URL, headers=headers, json={"query": query}, timeout=self.TIMEOUT)
        response.raise_for_status()
        return response.json()

    def _balance_details(self) -> Dict[str, Any]:
        """Fetch the full postBalanceDetails object (balance + customer info)."""
        query = f"""query{{
            postBalanceDetails(input: {{
                customerNumber: "{self.customer_number}",
                tenantCode: "{self.TENANT_CODE}"
            }}) {{
                accountId
                customerName
                customerClass
                mobileNumber
                emailId
                accountType
                balanceRemaining
                connectionStatus
                customerType
                minRecharge
            }}
        }}"""
        response = self._make_graphql_request(query)
        return (response.get("data") or {}).get("postBalanceDetails") or {}

    def get_balance(self) -> Dict[str, Any]:
        """Return balance-related fields as a dict."""
        details = self._balance_details()
        return {
            "account_id": details.get("accountId"),
            "account_type": details.get("accountType"),
            "balance_remaining": details.get("balanceRemaining"),
            "connection_status": details.get("connectionStatus"),
        }

    def get_customer_info(self) -> Dict[str, Any]:
        """Return customer-identity fields as a dict.

        DPDC returns balance and customer info from the same query, so this
        shares one upstream call shape with `get_balance()`.
        """
        details = self._balance_details()
        return {
            "account_id": details.get("accountId"),
            "customer_name": details.get("customerName"),
            "customer_class": details.get("customerClass"),
            "mobile_number": details.get("mobileNumber"),
        }
