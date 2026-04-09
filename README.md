# Atlas Wealth

Aplicacion de finanzas personales construida con Streamlit para registrar snapshots de patrimonio, ingresos, gastos y ahorro por fecha.

## Que incluye

- Registro de patrimonio por fecha con categorias de activos y pasivos.
- Pestana de ingresos y gastos con ahorro del periodo y ahorro acumulado.
- Dashboard dark con KPIs, evolucion temporal, composicion y cambios entre snapshots.
- Edicion y borrado de movimientos desde la propia app.
- Persistencia automatica en Google Sheets si detecta credenciales en `st.secrets`.
- Fallback local en `data/net_worth_entries.csv` y `data/income_expense_entries.csv` si no hay configuracion online.

## Ejecutar en local

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

## Configurar Google Sheets

1. Crea un Google Sheet nuevo.
2. Crea una Service Account en Google Cloud con acceso a Google Sheets API.
3. Comparte el Google Sheet con el email de esa Service Account.
4. Copia el `spreadsheet_id` del Sheet.
5. En Streamlit Cloud, abre `App settings > Secrets` y pega una configuracion como esta:

```toml
[google_sheets]
spreadsheet_id = "TU_SPREADSHEET_ID"

[gcp_service_account]
type = "service_account"
project_id = "tu-project-id"
private_key_id = "..."
private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
client_email = "tu-service-account@tu-project-id.iam.gserviceaccount.com"
client_id = "..."
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"
auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
client_x509_cert_url = "https://www.googleapis.com/robot/v1/metadata/x509/..."
universe_domain = "googleapis.com"
```

La app creara automaticamente dos pestañas/worksheets si no existen:

- `net_worth_entries`
- `income_expense_entries`

## Despliegue

1. Sube este proyecto a GitHub.
2. En Streamlit Community Cloud crea una nueva app conectando el repo.
3. Selecciona `app.py` como archivo principal.
4. Añade los secrets de Google Sheets.
5. Despliega.

## Notas

- Si no configuras Google Sheets, la app sigue funcionando en local con CSV.
- El boton `Cargar demo` escribe los datos en el backend activo, ya sea Google Sheets o CSV local.
