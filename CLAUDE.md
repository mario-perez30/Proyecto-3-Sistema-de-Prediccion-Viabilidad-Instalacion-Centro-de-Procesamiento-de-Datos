# p3-planificacion-cpd
Proyecto gestionado por el Cerebro (Obsidian). Nota hub: `Proyectos/p3-planificacion-cpd/p3-planificacion-cpd.md` del vault.
Las reglas viven en el vault (`_sistema/`); este archivo solo guarda lo específico del repo.
Ficha: `p3-planificacion-cpd - Briefing` · Plan: `p3-planificacion-cpd - Workflow` (vault).

## Qué es
Mapa de España por municipios: clic → nota de viabilidad 1-10 para un CPD (10 dimensiones) y CAPEX/OPEX según el CPD configurado en el panel lateral. Defensa: 12/12/2026.

## Git
- Se trabaja solo en la rama `arnau/desarrollo` (repo del equipo `mario-perez30/Proyecto-3-...`).
- No tocar `main` ni `desarrollo`; no abrir PR sin que el usuario lo pida.
- Commits en Conventional Commits en español (`feat(etl): ...`), con la línea Co-Authored-By.

## Comandos
```bash
uv sync --all-groups                 # entorno (Python 3.12)
uv run pytest -m "not red"           # tests sin red (los de red llevan @pytest.mark.red)
uv run ruff check . && uv run ruff format .
uv run mkdocs serve                  # web de documentación (documentacion/)
uv run mkdocs build --strict         # comprobar la web
uv run streamlit run src/p3_planificacion_cpd/app/main.py   # dashboard (fase F4)
```

## Estructura
- `src/p3_planificacion_cpd/`: `rutas.py`, `ingesta/`, `geo/`, `limpieza/`, `almacen/`, `scoring/` (M1), `costes/` (M2), `forecast/` (M3), `validacion/` (M4), `app/`.
- `config/`: supuestos y pesos en YAML, enums. Nada de números mágicos en el código.
- `data/{bronze,silver,gold}` + `data/almacen.duckdb`: fuera de git, se regeneran con el pipeline.
- `notebooks/` (EDA), `reports/` (calidad, métricas), `tests/` (misma estructura que `src/`).
- `documentacion/`: web MkDocs. `bitacora.md` registra **todas** las decisiones (aceptadas, rechazadas, con cambios) y su motivo; cada página de `modelos/` explica qué modelo se eligió, por qué y cómo se entrenó.
- `docs/briefing/`: enunciado y apuntes de clase (fuera de git).

## Convenciones
- Claves en `.env` (`AEMET_API_KEY`); nunca en código, logs ni documentación.
- El dashboard solo lee de `data/gold/`; no hace ingeniería de datos.
- Cada tarea añade sus decisiones a la bitácora antes de darse por terminada.
