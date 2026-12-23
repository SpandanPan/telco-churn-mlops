#!/usr/bin/env bash
# Start, stop and inspect the three Airflow processes for this repo.
#   airflow/ctl.sh up | down | status | dags | logs
set -uo pipefail
source "$(cd "$(dirname "$0")" && pwd)/env.sh"

PROCS=(dag-processor scheduler api-server)
RUN="$AIRFLOW_HOME/run"

need_venv() {
  command -v airflow >/dev/null 2>&1 || { echo "Airflow is not installed. Run: make setup"; exit 1; }
}

is_running() {  # $1 = process name
  local pidf="$RUN/$1.pid"
  [ -f "$pidf" ] && kill -0 "$(cat "$pidf")" 2>/dev/null
}

health() {
  curl -sf --max-time 3 "http://localhost:$AIRFLOW_PORT/api/v2/monitor/health" 2>/dev/null
}

cmd_up() {
  need_venv
  mkdir -p "$AIRFLOW_HOME" "$RUN"
  [ -f "$AIRFLOW_HOME/.jwt_secret" ] || python -c "import secrets;print(secrets.token_urlsafe(32))" > "$AIRFLOW_HOME/.jwt_secret"
  export AIRFLOW__API_AUTH__JWT_SECRET="$(cat "$AIRFLOW_HOME/.jwt_secret")"

  echo "migrating the metadata database ($AIRFLOW_HOME/airflow.db) ..."
  airflow db migrate > "$AIRFLOW_HOME/db-migrate.log" 2>&1 || { echo "db migrate failed; see $AIRFLOW_HOME/db-migrate.log"; exit 1; }

  for p in "${PROCS[@]}"; do
    if is_running "$p"; then echo "  $p already running (pid $(cat "$RUN/$p.pid"))"; continue; fi
    nohup airflow "$p" > "$AIRFLOW_HOME/$p.log" 2>&1 &
    echo $! > "$RUN/$p.pid"
    echo "  started $p (pid $!), log: airflow/home/$p.log"
  done

  printf "waiting for the API server on port %s " "$AIRFLOW_PORT"
  for _ in $(seq 1 60); do
    if health >/dev/null; then echo " ready"; echo; echo "Airflow UI: http://localhost:$AIRFLOW_PORT"; return 0; fi
    printf "."; sleep 2
  done
  echo; echo "API server did not answer yet. Check: make airflow-status  and  airflow/home/api-server.log"
}

cmd_down() {
  for p in "${PROCS[@]}"; do
    if is_running "$p"; then
      pid="$(cat "$RUN/$p.pid")"
      pkill -TERM -P "$pid" 2>/dev/null; kill -TERM "$pid" 2>/dev/null
      echo "  stopped $p (pid $pid)"
    else
      echo "  $p not running"
    fi
    rm -f "$RUN/$p.pid"
  done
}

cmd_status() {
  local ok=0
  for p in "${PROCS[@]}"; do
    if is_running "$p"; then echo "  ✔ $p running (pid $(cat "$RUN/$p.pid"))"; ok=$((ok+1))
    else echo "  ✘ $p NOT running  -> see airflow/home/$p.log"; fi
  done
  if h="$(health)"; then
    echo "  ✔ API healthy: http://localhost:$AIRFLOW_PORT"
    python - "$h" <<'PY'
import json, sys
h = json.loads(sys.argv[1])
for k in ("metadatabase", "scheduler", "dag_processor"):
    if k in h:
        print(f"      {k:<13} {h[k].get('status')}")
PY
  else
    echo "  ✘ API not answering on port $AIRFLOW_PORT"
  fi
  [ "$ok" -eq 3 ]
}

cmd_dags() {
  need_venv
  echo "DAGs Airflow found:"
  airflow dags list -o table 2>/dev/null | grep -v -E "^\s*$" || true
  echo
  echo "Import errors (a missing DAG or a broken-DAG banner shows up here):"
  out="$(airflow dags list-import-errors -o plain 2>/dev/null)"
  if [ -z "$(echo "$out" | grep -v -E '^\s*(bundle_name|filepath|error)?\s*$|No data found')" ]; then echo "  none"; else echo "$out"; fi
}

cmd_logs() { tail -n 40 "$AIRFLOW_HOME"/{dag-processor,scheduler,api-server}.log; }

case "${1:-}" in
  up) cmd_up ;;
  down) cmd_down ;;
  status) cmd_status ;;
  dags) cmd_dags ;;
  logs) cmd_logs ;;
  *) echo "usage: airflow/ctl.sh up|down|status|dags|logs"; exit 2 ;;
esac
