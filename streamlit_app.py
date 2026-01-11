import json

import httpx
import streamlit as st

DEFAULT_API_URL = "http://localhost:8000"


def api_request(method, base_url, path, token=None, json_body=None, params=None):
    url = f"{base_url.rstrip('/')}{path}"
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.request(
                method,
                url,
                headers=headers,
                json=json_body,
                params=params,
            )
        return response
    except httpx.RequestError as exc:
        st.session_state["last_status"] = f"Network error: {exc}"
        return None


def show_status(message):
    st.info(message)


def format_status(response, ok_message):
    if response is None:
        return st.session_state.get("last_status", "Network error")
    if response.status_code >= 400:
        return f"Error {response.status_code}: {response.text}"
    return ok_message


def extract_list(response):
    if response is None:
        return []
    try:
        data = response.json()
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []

def format_currency(amount):
    if amount is None:
        return None
    try:
        return f"${float(amount):,.2f}"
    except (TypeError, ValueError):
        return amount


def format_currency_fields(items):
    formatted_items = []
    for item in items:
        if not isinstance(item, dict):
            formatted_items.append(item)
            continue
        formatted = {}
        for key, value in item.items():
            if key.endswith("_cents") and isinstance(value, (int, float)):
                base_key = key[: -len("_cents")]
                formatted[f"{base_key}_usd"] = format_currency(value / 100)
                continue
            if key in {"price", "amount"} and isinstance(value, (int, float)):
                formatted[key] = format_currency(value)
            else:
                formatted[key] = value
        formatted_items.append(formatted)
    return formatted_items


st.set_page_config(page_title="Subdafaq Frontend", layout="wide")
st.title("Subdafaq Frontend")

with st.sidebar:
    st.header("Connection")
    base_url = st.text_input("API Base URL", value=st.session_state.get("base_url", DEFAULT_API_URL))
    st.session_state["base_url"] = base_url
    st.divider()
    st.header("Auth")
    email = st.text_input("Email", key="auth_email")
    password = st.text_input("Password", type="password", key="auth_password")
    col_login, col_register = st.columns(2)
    with col_login:
        if st.button("Login"):
            resp = api_request(
                "POST",
                base_url,
                "/auth/login",
                json_body={"email": email, "password": password},
            )
            if resp and resp.status_code < 400:
                data = resp.json()
                st.session_state["token"] = data.get("access_token", "")
            show_status(format_status(resp, "Logged in"))
    with col_register:
        if st.button("Register"):
            resp = api_request(
                "POST",
                base_url,
                "/auth/register",
                json_body={"email": email, "password": password},
            )
            show_status(format_status(resp, "Registered"))


tab_plans, tab_promotions, tab_subs, tab_payments, tab_notifications = st.tabs(
    ["Plans", "Promotions", "Subscriptions", "Payments", "Notifications"]
)

with tab_plans:
    st.subheader("Plans")
    if st.button("Refresh Plans"):
        resp = api_request("GET", base_url, "/plans/", token=st.session_state.get("token"))
        show_status(format_status(resp, "Loaded plans"))
        st.dataframe(format_currency_fields(extract_list(resp)))
    with st.expander("Create Plan (admin)"):
        name = st.text_input("Name", key="plan_name")
        price = st.number_input("Price", min_value=0.0, value=0.0, step=1.0, key="plan_price")
        description = st.text_area("Description", key="plan_desc")
        if st.button("Create Plan"):
            resp = api_request(
                "POST",
                base_url,
                "/plans/",
                token=st.session_state.get("token"),
                json_body={"name": name, "price": price, "description": description or None},
            )
            show_status(format_status(resp, "Plan created"))

with tab_promotions:
    st.subheader("Promotions")
    if st.button("Refresh Promotions"):
        resp = api_request("GET", base_url, "/promotions/", token=st.session_state.get("token"))
        show_status(format_status(resp, "Loaded promotions"))
        st.dataframe(format_currency_fields(extract_list(resp)))
    with st.expander("Create Promotion (admin)"):
        code = st.text_input("Code", key="promo_code")
        discount = st.number_input("Discount Percent", min_value=0.0, max_value=100.0, value=10.0, step=1.0)
        start_date = st.text_input("Start Date (ISO)", value="2025-01-01T00:00:00")
        end_date = st.text_input("End Date (ISO)", value="2025-12-31T23:59:59")
        description = st.text_area("Description", key="promo_desc")
        if st.button("Create Promotion"):
            resp = api_request(
                "POST",
                base_url,
                "/promotions/",
                token=st.session_state.get("token"),
                json_body={
                    "code": code,
                    "discount_percent": discount,
                    "start_date": start_date,
                    "end_date": end_date,
                    "description": description or None,
                },
            )
            show_status(format_status(resp, "Promotion created"))

with tab_subs:
    st.subheader("My Subscriptions")
    if st.button("Refresh My Subscriptions"):
        resp = api_request("GET", base_url, "/subscriptions/me", token=st.session_state.get("token"))
        show_status(format_status(resp, "Loaded subscriptions"))
        st.dataframe(format_currency_fields(extract_list(resp)))
    with st.expander("Create Subscription (admin)"):
        plan_id = st.text_input("Plan ID", key="sub_plan_id")
        promo_code = st.text_input("Promotion Code (optional)", key="sub_promo")
        if st.button("Create Subscription"):
            body = {"plan_id": plan_id}
            if promo_code:
                body["promotion_code"] = promo_code
            resp = api_request(
                "POST",
                base_url,
                "/subscriptions/",
                token=st.session_state.get("token"),
                json_body=body,
            )
            show_status(format_status(resp, "Subscription created"))
    with st.expander("Cancel Subscription"):
        sub_id = st.text_input("Subscription ID", key="cancel_sub_id")
        if st.button("Cancel Subscription"):
            resp = api_request(
                "POST",
                base_url,
                f"/subscriptions/{sub_id}/cancel",
                token=st.session_state.get("token"),
            )
            show_status(format_status(resp, "Subscription canceled"))
    with st.expander("Subscription Transactions"):
        tx_sub_id = st.text_input("Subscription ID", key="tx_sub_id")
        if st.button("Load Transactions"):
            resp = api_request(
                "GET",
                base_url,
                f"/subscriptions/{tx_sub_id}/transactions",
                token=st.session_state.get("token"),
            )
            show_status(format_status(resp, "Loaded transactions"))
            st.dataframe(format_currency_fields(extract_list(resp)))

with tab_payments:
    st.subheader("Payments (admin)")
    if st.button("Refresh Payments"):
        resp = api_request("GET", base_url, "/payments/", token=st.session_state.get("token"))
        show_status(format_status(resp, "Loaded payments"))
        st.dataframe(format_currency_fields(extract_list(resp)))
    with st.expander("Refund Payment (admin)"):
        payment_id = st.text_input("Payment ID", key="refund_payment_id")
        reason = st.text_input("Reason (optional)", key="refund_reason")
        if st.button("Refund"):
            resp = api_request(
                "POST",
                base_url,
                f"/payments/{payment_id}/refund",
                token=st.session_state.get("token"),
                json_body={"reason": reason} if reason else {},
            )
            show_status(format_status(resp, "Refund requested"))

with tab_notifications:
    st.subheader("Notifications")
    if st.button("Refresh Notifications"):
        resp = api_request("GET", base_url, "/notifications/me", token=st.session_state.get("token"))
        show_status(format_status(resp, "Loaded notifications"))
        st.dataframe(format_currency_fields(extract_list(resp)))
    with st.expander("Mark Notification Read"):
        notif_id = st.text_input("Notification ID", key="notif_id")
        if st.button("Mark Read"):
            resp = api_request(
                "POST",
                base_url,
                f"/notifications/{notif_id}/read",
                token=st.session_state.get("token"),
            )
            show_status(format_status(resp, "Notification marked as read"))
