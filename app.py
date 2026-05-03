from __future__ import annotations

from pathlib import Path
from typing import Iterable

import gspread
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


st.set_page_config(
    page_title="Atlas Wealth",
    page_icon=":material/monitoring:",
    layout="wide",
    initial_sidebar_state="expanded",
)


DATA_DIR = Path("data")
NET_WORTH_FILE = DATA_DIR / "net_worth_entries.csv"
FLOW_FILE = DATA_DIR / "income_expense_entries.csv"
NET_WORTH_SHEET = "net_worth_entries"
FLOW_SHEET = "income_expense_entries"

ASSET_FIELDS = {
    "cash": "Cash",
    "stocks": "Acciones",
    "funds": "Fondos",
    "real_estate": "Real Estate",
    "venture_capital": "Venture Capital",
    "crypto": "Cripto",
    "other_assets": "Otros activos",
}

LIABILITY_FIELDS = {
    "debt": "Deuda",
    "mortgage": "Hipoteca",
    "other_liabilities": "Otras obligaciones",
}

FLOW_INCOME_FIELDS = {
    "salary": "Salario",
    "business": "Negocio",
    "investments_income": "Rentas e inversiones",
    "other_income": "Otros ingresos",
}

FLOW_EXPENSE_FIELDS = {
    "fixed_expenses": "Gastos fijos",
    "variable_expenses": "Gastos variables",
    "taxes": "Impuestos",
    "debt_payments": "Pago de deuda",
    "other_expenses": "Otros gastos",
}

NET_WORTH_COLUMNS = ["date", *ASSET_FIELDS.keys(), *LIABILITY_FIELDS.keys(), "notes"]
FLOW_COLUMNS = ["date", *FLOW_INCOME_FIELDS.keys(), *FLOW_EXPENSE_FIELDS.keys(), "notes"]


def inject_styles() -> None:
    st.markdown(
        """
        <style>
            :root {
                --panel: rgba(12, 18, 28, 0.78);
                --panel-strong: rgba(16, 23, 34, 0.94);
                --text: #eef3f8;
                --muted: #9aa8b7;
                --line: rgba(176, 190, 205, 0.18);
                --accent: #2dd4bf;
                --accent-2: #38bdf8;
                --wealth: #7dd3fc;
                --savings: #86efac;
                --cash: #facc15;
                --danger: #fb7185;
                --shadow: 0 18px 56px rgba(0, 0, 0, 0.28);
            }

            .stApp {
                background:
                    linear-gradient(160deg, #060910 0%, #0c111a 54%, #101622 100%);
                color: var(--text);
            }

            section[data-testid="stSidebar"] {
                background: rgba(4, 11, 20, 0.9);
                border-right: 1px solid var(--line);
            }

            .block-container {
                padding-top: 2rem;
                padding-bottom: 2rem;
            }

            .hero {
                padding: 1.45rem 1.5rem 1.25rem 1.5rem;
                border: 1px solid var(--line);
                border-radius: 8px;
                background: linear-gradient(135deg, rgba(16, 23, 34, 0.96), rgba(9, 14, 22, 0.82));
                box-shadow: var(--shadow);
                margin-bottom: 1.4rem;
                overflow: hidden;
                position: relative;
            }

            .hero::after {
                content: "";
                position: absolute;
                inset: 0;
                background: linear-gradient(120deg, transparent 15%, rgba(77, 208, 200, 0.06), transparent 70%);
                pointer-events: none;
            }

            .eyebrow {
                color: var(--accent-2);
                letter-spacing: 0;
                font-size: 0.72rem;
                text-transform: uppercase;
                margin-bottom: 0.7rem;
                font-weight: 700;
            }

            .hero h1 {
                font-size: clamp(2rem, 3.2vw, 3.1rem);
                margin: 0;
                line-height: 1.04;
                letter-spacing: 0;
            }

            .hero p {
                color: var(--muted);
                max-width: 760px;
                margin-top: 0.8rem;
                margin-bottom: 0;
                font-size: 1rem;
            }

            div[data-testid="metric-container"] {
                background: linear-gradient(180deg, rgba(10, 24, 43, 0.9), rgba(7, 17, 31, 0.86));
                border: 1px solid var(--line);
                border-radius: 8px;
                padding: 0.9rem 1rem;
                box-shadow: var(--shadow);
            }

            div[data-testid="stPlotlyChart"] {
                background: var(--panel);
                border: 1px solid var(--line);
                border-radius: 8px;
                padding: 0.8rem;
                box-shadow: var(--shadow);
            }

            div[data-testid="stForm"] {
                background: var(--panel-strong);
                border: 1px solid var(--line);
                border-radius: 8px;
                padding: 1rem 1rem 0.35rem 1rem;
                box-shadow: var(--shadow);
            }

            .focus-strip {
                display: grid;
                grid-template-columns: repeat(3, minmax(0, 1fr));
                gap: 0.85rem;
                margin: 0.2rem 0 1.2rem 0;
            }

            .focus-card {
                border: 1px solid var(--line);
                border-radius: 8px;
                padding: 0.9rem 1rem;
                background: rgba(16, 23, 34, 0.72);
                box-shadow: var(--shadow);
            }

            .focus-label {
                color: var(--muted);
                font-size: 0.78rem;
                text-transform: uppercase;
                letter-spacing: 0;
                margin-bottom: 0.25rem;
            }

            .focus-value {
                color: var(--text);
                font-size: 1.25rem;
                font-weight: 750;
                line-height: 1.2;
            }

            .focus-note {
                color: var(--muted);
                font-size: 0.86rem;
                margin-top: 0.25rem;
            }

            @media (max-width: 900px) {
                .focus-strip {
                    grid-template-columns: 1fr;
                }
            }

            .caption-note {
                color: var(--muted);
                font-size: 0.92rem;
                margin-top: 0.4rem;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def ensure_local_storage() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if not NET_WORTH_FILE.exists():
        pd.DataFrame(columns=NET_WORTH_COLUMNS).to_csv(NET_WORTH_FILE, index=False)

    if not FLOW_FILE.exists():
        pd.DataFrame(columns=FLOW_COLUMNS).to_csv(FLOW_FILE, index=False)


def get_backend_mode() -> str:
    try:
        google_settings = st.secrets.get("google_sheets", {})
        service_account = st.secrets.get("gcp_service_account", {})
    except StreamlitSecretNotFoundError:
        return "local_csv"
    if google_settings.get("spreadsheet_id") and service_account:
        return "google_sheets"
    return "local_csv"


@st.cache_resource(show_spinner=False)
def get_google_spreadsheet():
    credentials = dict(st.secrets["gcp_service_account"])
    spreadsheet_id = st.secrets["google_sheets"]["spreadsheet_id"]
    client = gspread.service_account_from_dict(credentials)
    return client.open_by_key(spreadsheet_id)


def ensure_google_worksheet(name: str, columns: list[str]) -> None:
    spreadsheet = get_google_spreadsheet()
    try:
        worksheet = spreadsheet.worksheet(name)
    except gspread.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(title=name, rows=1000, cols=max(len(columns), 12))
        worksheet.update("A1", [columns])
        return

    header = worksheet.row_values(1)
    if header != columns:
        worksheet.clear()
        worksheet.update("A1", [columns])


def parse_table(df: pd.DataFrame, numeric_cols: Iterable[str]) -> pd.DataFrame:
    if df.empty:
        return df

    parsed = df.copy()
    parsed["date"] = pd.to_datetime(parsed["date"])
    for col in numeric_cols:
        parsed[col] = pd.to_numeric(parsed[col], errors="coerce").fillna(0.0)
    parsed["notes"] = parsed["notes"].fillna("")
    return parsed.sort_values("date").reset_index(drop=True)


def serialize_table(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=columns)

    serializable = df.copy()
    serializable["date"] = pd.to_datetime(serializable["date"]).dt.strftime("%Y-%m-%d")
    return serializable[columns].fillna("")


def read_table(columns: list[str], numeric_cols: list[str], local_file: Path, sheet_name: str) -> pd.DataFrame:
    if get_backend_mode() == "google_sheets":
        ensure_google_worksheet(sheet_name, columns)
        worksheet = get_google_spreadsheet().worksheet(sheet_name)
        records = worksheet.get_all_records()
        df = pd.DataFrame(records)
        if df.empty:
            return pd.DataFrame(columns=columns)
        for col in columns:
            if col not in df.columns:
                df[col] = ""
        return parse_table(df[columns], numeric_cols)

    ensure_local_storage()
    return parse_table(pd.read_csv(local_file), numeric_cols)


def write_table(df: pd.DataFrame, columns: list[str], local_file: Path, sheet_name: str, clear_cache) -> None:
    serializable = serialize_table(df, columns)

    if get_backend_mode() == "google_sheets":
        ensure_google_worksheet(sheet_name, columns)
        worksheet = get_google_spreadsheet().worksheet(sheet_name)
        values = [columns, *serializable.astype(str).values.tolist()]
        worksheet.clear()
        worksheet.update("A1", values)
    else:
        ensure_local_storage()
        serializable.to_csv(local_file, index=False)

    clear_cache()


@st.cache_data(show_spinner=False)
def load_net_worth_data() -> pd.DataFrame:
    return read_table(NET_WORTH_COLUMNS, [*ASSET_FIELDS.keys(), *LIABILITY_FIELDS.keys()], NET_WORTH_FILE, NET_WORTH_SHEET)


def save_net_worth_data(df: pd.DataFrame) -> None:
    write_table(df, NET_WORTH_COLUMNS, NET_WORTH_FILE, NET_WORTH_SHEET, load_net_worth_data.clear)


@st.cache_data(show_spinner=False)
def load_flow_data() -> pd.DataFrame:
    return read_table(FLOW_COLUMNS, [*FLOW_INCOME_FIELDS.keys(), *FLOW_EXPENSE_FIELDS.keys()], FLOW_FILE, FLOW_SHEET)


def save_flow_data(df: pd.DataFrame) -> None:
    write_table(df, FLOW_COLUMNS, FLOW_FILE, FLOW_SHEET, load_flow_data.clear)


def currency(value: float) -> str:
    rounded = round(float(value))
    if rounded < 0:
        return f"({abs(rounded):,.0f}) EUR"
    return f"{rounded:,.0f} EUR"


def number_text(value: float) -> str:
    rounded = round(float(value))
    if rounded < 0:
        return f"({abs(rounded):,.0f})"
    return f"{rounded:,.0f}"


def storage_caption(path_hint: str) -> str:
    if get_backend_mode() == "google_sheets":
        return "Los datos se guardan en Google Sheets mediante Streamlit Secrets."
    return f"Los datos se guardan localmente en <code>{path_hint}</code>."


def render_storage_status() -> None:
    if get_backend_mode() == "google_sheets":
        st.sidebar.success("Persistencia activa en Google Sheets")
    else:
        st.sidebar.info("Persistencia local en CSV. Configura Google Sheets para produccion.")


def compute_net_worth_totals(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    enriched = df.copy()
    enriched["total_assets"] = enriched[list(ASSET_FIELDS.keys())].sum(axis=1)
    enriched["total_liabilities"] = enriched[list(LIABILITY_FIELDS.keys())].sum(axis=1)
    enriched["net_worth"] = enriched["total_assets"] - enriched["total_liabilities"]
    return enriched


def compute_flow_totals(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    enriched = df.copy()
    enriched["total_income"] = enriched[list(FLOW_INCOME_FIELDS.keys())].sum(axis=1)
    enriched["total_expenses"] = enriched[list(FLOW_EXPENSE_FIELDS.keys())].sum(axis=1)
    enriched["savings"] = enriched["total_income"] - enriched["total_expenses"]
    enriched["cumulative_savings"] = enriched["savings"].cumsum()
    return enriched


def render_hero(title: str, eyebrow: str, description: str) -> None:
    st.markdown(
        f"""
        <section class="hero">
            <div class="eyebrow">{eyebrow}</div>
            <h1>{title}</h1>
            <p>{description}</p>
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_focus_strip(items: list[tuple[str, str, str]]) -> None:
    cards = "\n".join(
        f"""
        <div class="focus-card">
            <div class="focus-label">{label}</div>
            <div class="focus-value">{value}</div>
            <div class="focus-note">{note}</div>
        </div>
        """
        for label, value, note in items
    )
    st.markdown(f'<section class="focus-strip">{cards}</section>', unsafe_allow_html=True)


def period_text(start: pd.Timestamp, end: pd.Timestamp) -> str:
    if start == end:
        return start.strftime("%d/%m/%Y")
    return f'{start.strftime("%d/%m/%Y")} - {end.strftime("%d/%m/%Y")}'


def add_net_worth_form(existing_df: pd.DataFrame) -> None:
    st.sidebar.markdown("## Nuevo snapshot de patrimonio")
    with st.sidebar.form("net_worth_form", clear_on_submit=False):
        entry_date = st.date_input("Fecha del patrimonio", key="nw_date")
        st.markdown("### Activos")
        asset_values = {
            field: st.number_input(label, min_value=0.0, value=0.0, step=1000.0, format="%.0f", key=f"nw_{field}")
            for field, label in ASSET_FIELDS.items()
        }
        st.markdown("### Pasivos")
        liability_values = {
            field: st.number_input(label, min_value=0.0, value=0.0, step=1000.0, format="%.0f", key=f"nw_{field}")
            for field, label in LIABILITY_FIELDS.items()
        }
        notes = st.text_area("Notas", placeholder="Ejemplo: bonus anual, compra de ETF, amortizacion de hipoteca...", key="nw_notes")
        submitted = st.form_submit_button("Guardar snapshot", use_container_width=True)

    if submitted:
        new_row = {"date": pd.Timestamp(entry_date), **asset_values, **liability_values, "notes": notes.strip()}
        updated = pd.concat([existing_df, pd.DataFrame([new_row])], ignore_index=True)
        save_net_worth_data(updated.sort_values("date").reset_index(drop=True))
        st.sidebar.success("Snapshot guardado.")
        st.rerun()


def add_flow_form(existing_df: pd.DataFrame) -> None:
    st.sidebar.markdown("## Nuevo periodo de cash flow")
    with st.sidebar.form("flow_form", clear_on_submit=False):
        entry_date = st.date_input("Fecha de ingresos y gastos", key="flow_date")
        st.markdown("### Ingresos")
        income_values = {
            field: st.number_input(label, min_value=0.0, value=0.0, step=100.0, format="%.0f", key=f"flow_{field}")
            for field, label in FLOW_INCOME_FIELDS.items()
        }
        st.markdown("### Gastos")
        expense_values = {
            field: st.number_input(label, min_value=0.0, value=0.0, step=100.0, format="%.0f", key=f"flow_{field}")
            for field, label in FLOW_EXPENSE_FIELDS.items()
        }
        notes = st.text_area("Notas del periodo", placeholder="Ejemplo: bonus, viaje, impuestos, gasto extraordinario...", key="flow_notes")
        submitted = st.form_submit_button("Guardar movimiento", use_container_width=True)

    if submitted:
        new_row = {"date": pd.Timestamp(entry_date), **income_values, **expense_values, "notes": notes.strip()}
        updated = pd.concat([existing_df, pd.DataFrame([new_row])], ignore_index=True)
        save_flow_data(updated.sort_values("date").reset_index(drop=True))
        st.sidebar.success("Movimiento guardado.")
        st.rerun()


def format_record_label(row: pd.Series, prefix: str) -> str:
    date_text = pd.to_datetime(row["date"]).strftime("%Y-%m-%d")
    notes = str(row.get("notes", "")).strip()
    return f"{date_text} | {prefix}{' | ' + notes if notes else ''}"


def render_net_worth_manager(existing_df: pd.DataFrame) -> None:
    if existing_df.empty:
        return

    st.markdown("### Gestionar snapshots")
    labels = {
        idx: format_record_label(row, "Patrimonio")
        for idx, row in existing_df.sort_values("date", ascending=False).iterrows()
    }
    selected_idx = st.selectbox(
        "Selecciona un snapshot para editar o borrar",
        options=list(labels.keys()),
        format_func=lambda idx: labels[idx],
        key="nw_manage_select",
    )
    selected = existing_df.loc[selected_idx]

    with st.form("net_worth_edit_form", clear_on_submit=False):
        entry_date = st.date_input("Fecha", value=pd.to_datetime(selected["date"]), key="edit_nw_date")
        st.markdown("### Activos")
        asset_values = {
            field: st.number_input(
                label,
                min_value=0.0,
                value=float(selected[field]),
                step=1000.0,
                format="%.0f",
                key=f"edit_nw_{field}",
            )
            for field, label in ASSET_FIELDS.items()
        }
        st.markdown("### Pasivos")
        liability_values = {
            field: st.number_input(
                label,
                min_value=0.0,
                value=float(selected[field]),
                step=1000.0,
                format="%.0f",
                key=f"edit_nw_{field}",
            )
            for field, label in LIABILITY_FIELDS.items()
        }
        notes = st.text_area("Notas", value=str(selected.get("notes", "")), key="edit_nw_notes")
        save_col, delete_col = st.columns(2)
        save_clicked = save_col.form_submit_button("Guardar cambios", use_container_width=True)
        delete_clicked = delete_col.form_submit_button("Borrar snapshot", use_container_width=True)

    if save_clicked:
        updated = existing_df.copy()
        updated.loc[selected_idx, ["date", *ASSET_FIELDS.keys(), *LIABILITY_FIELDS.keys(), "notes"]] = [
            pd.Timestamp(entry_date),
            *(asset_values[field] for field in ASSET_FIELDS),
            *(liability_values[field] for field in LIABILITY_FIELDS),
            notes.strip(),
        ]
        save_net_worth_data(updated.sort_values("date").reset_index(drop=True))
        st.success("Snapshot actualizado.")
        st.rerun()

    if delete_clicked:
        updated = existing_df.drop(index=selected_idx).reset_index(drop=True)
        save_net_worth_data(updated)
        st.warning("Snapshot borrado.")
        st.rerun()


def render_flow_manager(existing_df: pd.DataFrame) -> None:
    if existing_df.empty:
        return

    st.markdown("### Gestionar movimientos")
    labels = {
        idx: format_record_label(row, "Cash flow")
        for idx, row in existing_df.sort_values("date", ascending=False).iterrows()
    }
    selected_idx = st.selectbox(
        "Selecciona un movimiento para editar o borrar",
        options=list(labels.keys()),
        format_func=lambda idx: labels[idx],
        key="flow_manage_select",
    )
    selected = existing_df.loc[selected_idx]

    with st.form("flow_edit_form", clear_on_submit=False):
        entry_date = st.date_input("Fecha", value=pd.to_datetime(selected["date"]), key="edit_flow_date")
        st.markdown("### Ingresos")
        income_values = {
            field: st.number_input(
                label,
                min_value=0.0,
                value=float(selected[field]),
                step=100.0,
                format="%.0f",
                key=f"edit_flow_{field}",
            )
            for field, label in FLOW_INCOME_FIELDS.items()
        }
        st.markdown("### Gastos")
        expense_values = {
            field: st.number_input(
                label,
                min_value=0.0,
                value=float(selected[field]),
                step=100.0,
                format="%.0f",
                key=f"edit_flow_{field}",
            )
            for field, label in FLOW_EXPENSE_FIELDS.items()
        }
        notes = st.text_area("Notas", value=str(selected.get("notes", "")), key="edit_flow_notes")
        save_col, delete_col = st.columns(2)
        save_clicked = save_col.form_submit_button("Guardar cambios", use_container_width=True)
        delete_clicked = delete_col.form_submit_button("Borrar movimiento", use_container_width=True)

    if save_clicked:
        updated = existing_df.copy()
        updated.loc[selected_idx, ["date", *FLOW_INCOME_FIELDS.keys(), *FLOW_EXPENSE_FIELDS.keys(), "notes"]] = [
            pd.Timestamp(entry_date),
            *(income_values[field] for field in FLOW_INCOME_FIELDS),
            *(expense_values[field] for field in FLOW_EXPENSE_FIELDS),
            notes.strip(),
        ]
        save_flow_data(updated.sort_values("date").reset_index(drop=True))
        st.success("Movimiento actualizado.")
        st.rerun()

    if delete_clicked:
        updated = existing_df.drop(index=selected_idx).reset_index(drop=True)
        save_flow_data(updated)
        st.warning("Movimiento borrado.")
        st.rerun()


def render_net_worth_kpis(df: pd.DataFrame) -> None:
    latest = df.iloc[-1]
    first = df.iloc[0]
    previous = df.iloc[-2] if len(df) > 1 else None

    net_delta = latest["net_worth"] - previous["net_worth"] if previous is not None else 0.0
    accumulated_delta = latest["net_worth"] - first["net_worth"]
    cash_delta = latest["cash"] - previous["cash"] if previous is not None else 0.0
    total_growth_pct = (accumulated_delta / first["net_worth"] * 100) if first["net_worth"] else 0.0
    growth_pct = (net_delta / previous["net_worth"] * 100) if previous is not None and previous["net_worth"] else 0.0

    render_focus_strip(
        [
            (
                "Riqueza acumulada",
                currency(latest["net_worth"]),
                f'{currency(accumulated_delta)} desde {first["date"].strftime("%d/%m/%Y")}',
            ),
            (
                "Cash disponible",
                currency(latest["cash"]),
                f"{currency(cash_delta)} vs snapshot anterior",
            ),
            (
                "Crecimiento total",
                f"{total_growth_pct:,.1f}%".replace(",", "."),
                period_text(first["date"], latest["date"]),
            ),
        ]
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Patrimonio neto", currency(latest["net_worth"]), currency(net_delta))
    c2.metric("Cash", currency(latest["cash"]), currency(cash_delta))
    c3.metric("Acumulado desde inicio", currency(accumulated_delta), f"{total_growth_pct:,.1f}%".replace(",", "."))
    c4.metric("Variacion periodo", f"{growth_pct:,.1f}%".replace(",", "."), latest["date"].strftime("%d/%m/%Y"))


def render_flow_kpis(df: pd.DataFrame) -> None:
    latest = df.iloc[-1]
    first = df.iloc[0]
    previous = df.iloc[-2] if len(df) > 1 else None

    savings_delta = latest["savings"] - previous["savings"] if previous is not None else 0.0
    savings_rate = (latest["savings"] / latest["total_income"] * 100) if latest["total_income"] else 0.0
    average_savings = df["savings"].mean()
    total_income = df["total_income"].sum()
    cumulative_rate = (latest["cumulative_savings"] / total_income * 100) if total_income else 0.0

    render_focus_strip(
        [
            (
                "Savings acumulado",
                currency(latest["cumulative_savings"]),
                f'{len(df)} periodos desde {first["date"].strftime("%d/%m/%Y")}',
            ),
            (
                "Savings del periodo",
                currency(latest["savings"]),
                f"{currency(savings_delta)} vs periodo anterior",
            ),
            (
                "Savings rate acumulado",
                f"{cumulative_rate:,.1f}%".replace(",", "."),
                f"Media por periodo: {currency(average_savings)}",
            ),
        ]
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Savings acumulado", currency(latest["cumulative_savings"]))
    c2.metric("Ahorro del periodo", currency(latest["savings"]), currency(savings_delta))
    c3.metric("Savings rate periodo", f"{savings_rate:,.1f}%".replace(",", "."))
    c4.metric("Savings rate acumulado", f"{cumulative_rate:,.1f}%".replace(",", "."))


def apply_chart_style(fig: go.Figure, title: str, yaxis_title: str = "", show_legend: bool = True) -> None:
    fig.update_layout(
        title=title,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend_title_text="",
        margin=dict(l=20, r=20, t=56, b=20),
        hovermode="x unified",
        showlegend=show_legend,
        xaxis=dict(
            title="",
            tickformat="%b %Y",
            hoverformat="%d/%m/%Y",
            showgrid=False,
            zeroline=False,
        ),
        yaxis=dict(
            title=yaxis_title,
            gridcolor="rgba(173, 194, 218, 0.10)",
            zeroline=False,
            separatethousands=True,
            tickformat=",.0f",
        ),
    )


def render_net_worth_charts(df: pd.DataFrame) -> None:
    trend_chart = go.Figure()
    trend_chart.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["net_worth"],
            name="Riqueza acumulada",
            mode="lines+markers",
            line=dict(color="#7dd3fc", width=5),
            marker=dict(size=9, color="#e0f2fe", line=dict(color="#07111f", width=2)),
            fill="tozeroy",
            fillcolor="rgba(125, 211, 252, 0.16)",
            customdata=[currency(value) for value in df["net_worth"]],
            hovertemplate="%{x|%d/%m/%Y}<br>Riqueza acumulada: %{customdata}<extra></extra>",
        )
    )
    trend_chart.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["cash"],
            name="Cash",
            mode="lines+markers",
            line=dict(color="#facc15", width=3),
            marker=dict(size=8, color="#fef08a", line=dict(color="#07111f", width=2)),
            customdata=[currency(value) for value in df["cash"]],
            hovertemplate="%{x|%d/%m/%Y}<br>Cash: %{customdata}<extra></extra>",
        )
    )
    apply_chart_style(trend_chart, "Evolucion de riqueza acumulada y cash", "Euros")
    st.plotly_chart(trend_chart, use_container_width=True)

    net_worth_change = df[["date", "net_worth"]].copy()
    net_worth_change["change"] = net_worth_change["net_worth"].diff().fillna(0.0)
    change_chart = go.Figure(
        go.Bar(
            x=net_worth_change["date"],
            y=net_worth_change["change"],
            name="Incremento",
            marker_color=[
                "#86efac" if value >= 0 else "#fb7185"
                for value in net_worth_change["change"]
            ],
            customdata=[currency(value) for value in net_worth_change["change"]],
            hovertemplate="%{x|%d/%m/%Y}<br>Incremento: %{customdata}<extra></extra>",
        )
    )
    apply_chart_style(change_chart, "Incremento de riqueza por snapshot", "Euros", show_legend=False)

    latest = df.iloc[-1]
    composition = pd.DataFrame(
        {
            "Categoria": [*ASSET_FIELDS.values(), *LIABILITY_FIELDS.values()],
            "Valor": [*(latest[field] for field in ASSET_FIELDS), *(-latest[field] for field in LIABILITY_FIELDS)],
        }
    )
    composition = composition[composition["Valor"] != 0]
    composition["Tipo"] = composition["Valor"].apply(lambda value: "Activo" if value > 0 else "Pasivo")

    bar_chart = px.bar(
        composition,
        x="Categoria",
        y="Valor",
        color="Tipo",
        color_discrete_map={"Activo": "#4dd0c8", "Pasivo": "#fb7185"},
    )
    apply_chart_style(bar_chart, "Composicion del ultimo snapshot", "Euros")
    bar_chart.update_layout(hovermode="closest")
    bar_chart.update_xaxes(tickangle=-25)

    cols = st.columns((1.25, 1))
    cols[0].plotly_chart(change_chart, use_container_width=True)
    cols[1].plotly_chart(bar_chart, use_container_width=True)

    asset_mix = pd.DataFrame({"Categoria": list(ASSET_FIELDS.values()), "Valor": [latest[k] for k in ASSET_FIELDS]})
    asset_mix = asset_mix[asset_mix["Valor"] > 0]
    if asset_mix.empty:
        donut = go.Figure()
        donut.update_layout(
            title="Peso de los activos",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            annotations=[dict(text="Sin activos", showarrow=False, font=dict(size=18))],
        )
    else:
        donut = go.Figure(
            data=[
                go.Pie(
                    labels=asset_mix["Categoria"],
                    values=asset_mix["Valor"],
                    hole=0.62,
                    marker=dict(colors=["#4dd0c8", "#67e8f9", "#99f6e4", "#22d3ee", "#2dd4bf", "#0ea5e9", "#14b8a6"]),
                    textinfo="label+percent",
                )
            ]
        )
        donut.update_layout(
            title="Peso de los activos",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=20, r=20, t=56, b=20),
            showlegend=False,
        )

    waterfall = go.Figure(
        go.Waterfall(
            x=net_worth_change["date"].dt.strftime("%b %Y"),
            y=net_worth_change["change"],
            connector={"line": {"color": "rgba(173, 194, 218, 0.35)"}},
            increasing={"marker": {"color": "#4dd0c8"}},
            decreasing={"marker": {"color": "#fb7185"}},
            totals={"marker": {"color": "#67e8f9"}},
        )
    )
    apply_chart_style(waterfall, "Acumulacion puente de patrimonio", "Euros", show_legend=False)
    waterfall.update_xaxes(type="category")

    cols = st.columns(2)
    cols[0].plotly_chart(donut, use_container_width=True)
    cols[1].plotly_chart(waterfall, use_container_width=True)


def render_flow_charts(df: pd.DataFrame) -> None:
    flow_chart = go.Figure()
    flow_chart.add_trace(
        go.Bar(
            x=df["date"],
            y=df["savings"],
            name="Savings del periodo",
            marker_color=[
                "rgba(134, 239, 172, 0.58)" if value >= 0 else "rgba(251, 113, 133, 0.58)"
                for value in df["savings"]
            ],
            customdata=[currency(value) for value in df["savings"]],
            hovertemplate="%{x|%d/%m/%Y}<br>Savings del periodo: %{customdata}<extra></extra>",
        )
    )
    flow_chart.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["cumulative_savings"],
            name="Savings acumulado",
            mode="lines+markers",
            line=dict(color="#86efac", width=5),
            marker=dict(size=9, color="#dcfce7", line=dict(color="#07111f", width=2)),
            fill="tozeroy",
            fillcolor="rgba(134, 239, 172, 0.14)",
            customdata=[currency(value) for value in df["cumulative_savings"]],
            hovertemplate="%{x|%d/%m/%Y}<br>Savings acumulado: %{customdata}<extra></extra>",
        )
    )
    apply_chart_style(flow_chart, "Evolucion de savings acumulado", "Euros")
    st.plotly_chart(flow_chart, use_container_width=True)

    latest = df.iloc[-1]
    latest_breakdown = pd.DataFrame(
        {
            "Categoria": [
                *FLOW_INCOME_FIELDS.values(),
                *FLOW_EXPENSE_FIELDS.values(),
            ],
            "Valor": [
                *(latest[field] for field in FLOW_INCOME_FIELDS),
                *(-latest[field] for field in FLOW_EXPENSE_FIELDS),
            ],
        }
    )
    latest_breakdown = latest_breakdown[latest_breakdown["Valor"] != 0]
    latest_breakdown["Tipo"] = latest_breakdown["Valor"].apply(lambda value: "Ingreso" if value > 0 else "Gasto")

    bar_chart = px.bar(
        latest_breakdown,
        x="Categoria",
        y="Valor",
        color="Tipo",
        color_discrete_map={"Ingreso": "#4dd0c8", "Gasto": "#fb7185"},
    )
    apply_chart_style(bar_chart, "Detalle del ultimo periodo", "Euros")
    bar_chart.update_layout(hovermode="closest")
    bar_chart.update_xaxes(tickangle=-25)

    income_expense_chart = go.Figure()
    income_expense_chart.add_trace(
        go.Bar(
            x=df["date"],
            y=df["total_income"],
            name="Ingresos",
            marker_color="rgba(125, 211, 252, 0.52)",
            customdata=[currency(value) for value in df["total_income"]],
            hovertemplate="%{x|%d/%m/%Y}<br>Ingresos: %{customdata}<extra></extra>",
        )
    )
    income_expense_chart.add_trace(
        go.Bar(
            x=df["date"],
            y=-df["total_expenses"],
            name="Gastos",
            marker_color="rgba(251, 113, 133, 0.52)",
            customdata=[currency(value) for value in df["total_expenses"]],
            hovertemplate="%{x|%d/%m/%Y}<br>Gastos: %{customdata}<extra></extra>",
        )
    )
    apply_chart_style(income_expense_chart, "Ingresos y gastos que explican el savings", "Euros")
    income_expense_chart.update_layout(barmode="relative")

    cols = st.columns((1.25, 1))
    cols[0].plotly_chart(income_expense_chart, use_container_width=True)
    cols[1].plotly_chart(bar_chart, use_container_width=True)

    savings_rate_df = df[["date", "total_income", "savings"]].copy()
    savings_rate_df["savings_rate"] = savings_rate_df.apply(
        lambda row: (row["savings"] / row["total_income"] * 100) if row["total_income"] else 0.0,
        axis=1,
    )
    area_chart = px.area(savings_rate_df, x="date", y="savings_rate", color_discrete_sequence=["#4dd0c8"])
    apply_chart_style(area_chart, "Savings rate por periodo", "%", show_legend=False)
    area_chart.update_traces(line=dict(color="#4dd0c8", width=3), fillcolor="rgba(77, 208, 200, 0.22)")

    waterfall = go.Figure(
        go.Waterfall(
            x=df["date"].dt.strftime("%b %Y"),
            y=df["savings"],
            connector={"line": {"color": "rgba(173, 194, 218, 0.35)"}},
            increasing={"marker": {"color": "#4dd0c8"}},
            decreasing={"marker": {"color": "#fb7185"}},
            totals={"marker": {"color": "#67e8f9"}},
        )
    )
    apply_chart_style(waterfall, "Aportes al savings acumulado", "Euros", show_legend=False)
    waterfall.update_xaxes(type="category")

    cols = st.columns(2)
    cols[0].plotly_chart(area_chart, use_container_width=True)
    cols[1].plotly_chart(waterfall, use_container_width=True)


def render_net_worth_table(df: pd.DataFrame) -> None:
    display = df[["date", "net_worth", "total_assets", "total_liabilities", "notes"]].copy()
    display = display.sort_values("date", ascending=False)
    display["date"] = display["date"].dt.strftime("%Y-%m-%d")
    display = display.rename(
        columns={
            "date": "Fecha",
            "net_worth": "Patrimonio neto",
            "total_assets": "Activos",
            "total_liabilities": "Pasivos",
            "notes": "Notas",
        }
    )
    for col in ["Patrimonio neto", "Activos", "Pasivos"]:
        display[col] = display[col].map(currency)
    st.markdown("### Historial")
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.markdown(
        f'<div class="caption-note">{storage_caption("data/net_worth_entries.csv")}</div>',
        unsafe_allow_html=True,
    )


def render_flow_table(df: pd.DataFrame) -> None:
    display = df[["date", "total_income", "total_expenses", "savings", "cumulative_savings", "notes"]].copy()
    display = display.sort_values("date", ascending=False)
    display["date"] = display["date"].dt.strftime("%Y-%m-%d")
    display = display.rename(
        columns={
            "date": "Fecha",
            "total_income": "Ingresos",
            "total_expenses": "Gastos",
            "savings": "Ahorro",
            "cumulative_savings": "Ahorro acumulado",
            "notes": "Notas",
        }
    )
    for col in ["Ingresos", "Gastos", "Ahorro", "Ahorro acumulado"]:
        display[col] = display[col].map(currency)
    st.markdown("### Historial de cash flow")
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.markdown(
        f'<div class="caption-note">{storage_caption("data/income_expense_entries.csv")}</div>',
        unsafe_allow_html=True,
    )


def seed_demo_data() -> None:
    net_worth_demo = pd.DataFrame(
        [
            {
                "date": "2024-12-31",
                "cash": 18000,
                "stocks": 54000,
                "funds": 23000,
                "real_estate": 165000,
                "venture_capital": 8000,
                "crypto": 6500,
                "other_assets": 4000,
                "debt": 9000,
                "mortgage": 112000,
                "other_liabilities": 0,
                "notes": "Base inicial",
            },
            {
                "date": "2025-06-30",
                "cash": 22000,
                "stocks": 61000,
                "funds": 26000,
                "real_estate": 169000,
                "venture_capital": 11000,
                "crypto": 8400,
                "other_assets": 4500,
                "debt": 7000,
                "mortgage": 108000,
                "other_liabilities": 0,
                "notes": "Aportaciones y revalorizacion",
            },
            {
                "date": "2025-12-31",
                "cash": 26000,
                "stocks": 74000,
                "funds": 32000,
                "real_estate": 172000,
                "venture_capital": 15000,
                "crypto": 9800,
                "other_assets": 6000,
                "debt": 5000,
                "mortgage": 104000,
                "other_liabilities": 0,
                "notes": "Cierre anual",
            },
        ]
    )
    net_worth_demo.to_csv(NET_WORTH_FILE, index=False)

    flow_demo = pd.DataFrame(
        [
            {
                "date": "2025-01-31",
                "salary": 5200,
                "business": 0,
                "investments_income": 180,
                "other_income": 0,
                "fixed_expenses": 1650,
                "variable_expenses": 980,
                "taxes": 900,
                "debt_payments": 450,
                "other_expenses": 220,
                "notes": "Mes base",
            },
            {
                "date": "2025-02-28",
                "salary": 5200,
                "business": 350,
                "investments_income": 180,
                "other_income": 0,
                "fixed_expenses": 1650,
                "variable_expenses": 1120,
                "taxes": 900,
                "debt_payments": 450,
                "other_expenses": 340,
                "notes": "Viaje y algo mas de gasto variable",
            },
            {
                "date": "2025-03-31",
                "salary": 5200,
                "business": 700,
                "investments_income": 220,
                "other_income": 1200,
                "fixed_expenses": 1650,
                "variable_expenses": 990,
                "taxes": 1100,
                "debt_payments": 450,
                "other_expenses": 180,
                "notes": "Bonus trimestral",
            },
        ]
    )
    flow_demo.to_csv(FLOW_FILE, index=False)
    load_net_worth_data.clear()
    load_flow_data.clear()


def render_net_worth_tab() -> None:
    existing_df = load_net_worth_data()
    add_net_worth_form(existing_df)
    df = compute_net_worth_totals(load_net_worth_data())

    if df.empty:
        render_hero(
            "Atlas Wealth",
            "Personal Wealth Operating System",
            "Un dashboard dark, limpio y visual para seguir la evolucion de tu patrimonio. Carga la demo o anade tu primer snapshot para empezar.",
        )
        st.info("Todavia no hay registros. Anade tu primer snapshot en el panel lateral para activar el dashboard.")
        return

    latest = df.iloc[-1]
    render_hero(
        "Atlas Wealth",
        "Acumulacion de riqueza",
        f'Visualiza si tu patrimonio neto y tu cash crecen con el tiempo. Ultimo corte: <strong>{latest["date"].strftime("%d %b %Y")}</strong>.',
    )
    render_net_worth_kpis(df)
    render_net_worth_charts(df)
    render_net_worth_table(df)
    render_net_worth_manager(load_net_worth_data())


def render_flow_tab() -> None:
    existing_df = load_flow_data()
    add_flow_form(existing_df)
    df = compute_flow_totals(load_flow_data())

    if df.empty:
        render_hero(
            "Ingresos, gastos y ahorro",
            "Cash Flow & Savings",
            "Registra tus ingresos y gastos por periodo para ver tu ahorro y su acumulacion de forma visual. Carga la demo o anade tu primer movimiento en la barra lateral.",
        )
        st.info("Todavia no hay movimientos de ingresos y gastos. Anade tu primer periodo en el panel lateral.")
        return

    latest = df.iloc[-1]
    render_hero(
        "Ingresos, gastos y ahorro",
        "Acumulacion de savings",
        f'El objetivo aqui es ver cuanto dinero retienes y como se acumula periodo a periodo. Ultimo periodo: <strong>{latest["date"].strftime("%d %b %Y")}</strong>.',
    )
    render_flow_kpis(df)
    render_flow_charts(df)
    render_flow_table(df)
    render_flow_manager(load_flow_data())


def main() -> None:
    inject_styles()
    ensure_local_storage()

    st.sidebar.markdown("# Atlas Wealth")
    st.sidebar.caption("Control visual de patrimonio y cash flow")
    render_storage_status()

    if st.sidebar.button("Cargar demo", use_container_width=True):
        seed_demo_data()
        st.sidebar.success("Demo cargada.")
        st.rerun()

    wealth_tab, flow_tab = st.tabs(["Patrimonio", "Ingresos y gastos"])
    with wealth_tab:
        render_net_worth_tab()
    with flow_tab:
        render_flow_tab()


if __name__ == "__main__":
    main()
