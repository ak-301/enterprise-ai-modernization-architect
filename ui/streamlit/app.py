"""Stage 17 — Enterprise Streamlit console (SIMULATED Acme / ASSUMED costs).

Run:
  pip install -e ".[ui]"
  streamlit run ui/streamlit/app.py
"""

from __future__ import annotations

import os

import httpx
import streamlit as st

API_BASE = os.getenv("AIMA_UI_API_BASE", "http://127.0.0.1:8000/api/v1")
PROJECT_ID = "PROJ-ACME-001"


def _get(path: str, *, role: str = "analyst") -> dict | list | None:
    try:
        response = httpx.get(
            f"{API_BASE}{path}",
            headers={"X-Role": role},
            timeout=30.0,
        )
        if response.status_code >= 400:
            st.error(f"{path} → {response.status_code}: {response.text[:300]}")
            return None
        return response.json()
    except httpx.HTTPError as exc:
        st.error(f"API unreachable at {API_BASE}: {exc}")
        return None


def page_portfolio() -> None:
    st.subheader("Portfolio inventory")
    st.caption("SIMULATED Acme Financial Services data — not a real bank.")
    apps = _get(f"/projects/{PROJECT_ID}/applications")
    if apps:
        st.dataframe(apps, use_container_width=True)


def page_waves() -> None:
    st.subheader("Migration waves / roadmap")
    waves = _get(f"/projects/{PROJECT_ID}/waves")
    if waves:
        st.json(waves)


def page_cost_risk() -> None:
    st.subheader("Cost & risk")
    st.caption("Cost bands are ASSUMED model estimates — not Azure invoices.")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Risk**")
        risk = _get(f"/projects/{PROJECT_ID}/risk")
        if risk:
            st.json(risk)
    with col2:
        st.markdown("**Cost**")
        cost = _get(f"/projects/{PROJECT_ID}/cost")
        if cost:
            st.json(cost)


def page_approvals() -> None:
    st.subheader("Approvals & audit")
    st.caption("SIMULATED RBAC via X-Role header (viewer / analyst / architect).")
    audit = _get("/audit", role="architect")
    if audit is not None:
        st.json(audit)


def main() -> None:
    st.set_page_config(
        page_title="Enterprise AI Modernization Architect",
        layout="wide",
    )
    st.title("Enterprise AI Modernization Architect")
    st.caption("Evidence-grounded modernization console · synthetic demo only")

    page = st.sidebar.radio(
        "Navigate",
        ["Portfolio", "Waves", "Cost & Risk", "Approvals"],
    )
    st.sidebar.text_input("API base", value=API_BASE, disabled=True)

    if page == "Portfolio":
        page_portfolio()
    elif page == "Waves":
        page_waves()
    elif page == "Cost & Risk":
        page_cost_risk()
    else:
        page_approvals()


if __name__ == "__main__":
    main()
