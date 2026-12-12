#!/bin/sh

#Bootstrap File for ycast docker container
#Variables
#YC_VERSION version of ycast software
#YC_STATIONS path an name of the indiviudual stations.yml e.g. /ycast/stations/stations.yml
#YC_DEBUG turn ON or OFF debug output of ycast server else only start /bin/sh
#YC_PORT port ycast server listens to, e.g. 8010
#YC_VAR_PATH path to the var folder of ycast, e.g. /opt/ycast/var
#PUID / PGID runtime user/group IDs to drop privileges to (default 1000:1000)

PUID="${PUID:-1000}"
PGID="${PGID:-1000}"
export HOME="${YC_VAR_PATH:-/opt/ycast/var}"

run_ycast() {
	if [ "$(id -u)" -eq 0 ]; then
		mkdir -p "$YC_VAR_PATH"
		chown -R "${PUID}:${PGID}" "$YC_VAR_PATH"
		exec su-exec "${PUID}:${PGID}" python3 -m ycast "$@"
	else
		exec python3 -m ycast "$@"
	fi
}

if [ "$YC_DEBUG" = "OFF" ]; then
	run_ycast -c "$YC_STATIONS" -p "$YC_PORT" --var-path "$YC_VAR_PATH"

elif [ "$YC_DEBUG" = "ON" ]; then
	run_ycast -c "$YC_STATIONS" -p "$YC_PORT" --var-path "$YC_VAR_PATH" -d

else
	exec /bin/sh

fi
