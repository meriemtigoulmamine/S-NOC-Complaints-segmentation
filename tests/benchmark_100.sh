#!/usr/bin/env bash
# Load benchmark: creates 50 accounts, locks 10, injects 100 mixed-type emails
# into the ingester, then waits for completion by polling docker logs.
set -e

API="http://localhost:13098/ingest"
BACKEND="http://localhost:13099/api/accounts"
SENDER="alaagnt01@gmail.com"

# Random 8-digit POS code and 9-digit OTP helpers.
generate_8digit() { printf "%08d" $((RANDOM % 90000000 + 10000000)); }
generate_9digit() { printf "%09d" $((RANDOM % 900000000 + 100000000)); }

echo "=== Step 1: Pre-creating 50 accounts (for OTP/Pwd/Unlock tests) ==="
# Pre-create accounts with unique POS codes so OTP/Pwd/Unlock requests have valid targets.
for i in $(seq 1 50); do
  POS=$(generate_8digit)
  NAME="Magasin Test $i"
  REGION=$(["Algiers","Oran","Constantine","Setif","Annaba"])
  curl -s -X POST "$BACKEND" \
    -H "Content-Type: application/json" \
    -d "{\"pos_code\":\"$POS\",\"pos_name\":\"$NAME\",\"region\":\"Algiers\",\"phone\":\"0550${POS:0:6}\",\"email\":\"$SENDER\"}" > /dev/null
  echo -n "."
done
echo ""

# Lock 10 accounts for unlock tests
echo "Locking 10 accounts..."
# Fetch the first 10 created accounts and (via the VPN endpoint) mark them as used/locked.
for POS in $(curl -s "$BACKEND" | python3 -c "
import sys,json
data=json.load(sys.stdin)
for a in data[:10]:
    print(a['pos_code'])
"); do
  curl -s -X POST "http://localhost:13099/api/accounts/vpn/" \
    -H "Content-Type: application/json" \
    -d "{\"pos_code\":\"$POS\",\"pos_name\":\"X\",\"region\":\"X\"}" > /dev/null
  echo -n "."
done
echo ""

echo "=== Step 2: Injecting 100 emails ==="
START_TIME=$(date +%s%N)

# Inject a deterministic mix (i % 4) of VPN/OTP/Password/Unlock requests.
for i in $(seq 1 100); do
  POS=$(generate_8digit)
  OTP=$(generate_9digit)
  REGIONS=("Algiers" "Oran" "Constantine" "Setif" "Annaba")
  REGION=${REGIONS[$((RANDOM % 5))]}
  NAMES=("Epicerie" "Superette" "Station" "Pharmacie" "Cafe" "Boutique" "Restaurant" "Hotel" "Clinique" "Garage")
  NAME="${NAMES[$((RANDOM % 10))]} $i"

  # Mix of request types: 40 VPN, 25 OTP, 20 Pwd, 15 Unlock
  CASE=$((i % 4))

  case $CASE in
    0) # VPN
      SUBJECT="VPN Access"
      BODY="Need VPN for POS $POS. Store: $NAME. Region: $REGION."
      ;;
    1) # OTP
      SUBJECT="OTP Update"
      BODY="Change OTP to $OTP for POS $POS"
      ;;
    2) # Password Reset
      SUBJECT="Reset Password"
      BODY="Reset password for POS $POS"
      ;;
    3) # Unlock
      SUBJECT="Unlock Account"
      BODY="Unlock POS $POS in $REGION"
      ;;
  esac

  curl -s -X POST "$API" \
    -H "Content-Type: application/json" \
    -d "{\"requester_email\":\"$SENDER\",\"subject\":\"$SUBJECT\",\"body\":\"$BODY\"}" > /dev/null
  echo -n "."
done
echo ""
INJECT_TIME=$((($(date +%s%N) - START_TIME) / 1000000))
echo "Injection took: ${INJECT_TIME}ms"

echo "=== Step 3: Waiting for completion ==="
START_WAIT=$(date +%s)
TOTAL=100
# Poll the snoc-agent container logs until 100 "processed in" markers are seen.
while true; do
  NOW=$(date +%s)
  ELAPSED=$((NOW - START_WAIT))

  COMPLETED=$(docker compose logs snoc-agent --tail 5 2>/dev/null | grep -c "completed\|failed\|escalated" || true)

  # Get count from docker logs for last batch
  RECENT=$(docker compose logs snoc-agent 2>/dev/null | grep -c "processed in" || true)
  echo "[${ELAPSED}s] $RECENT / $TOTAL emails processed"

  if [ "$RECENT" -ge "$TOTAL" ]; then
    break
  fi
  sleep 5
done

TOTAL_TIME=$(($(date +%s) - START_WAIT))
echo ""
echo "=============================="
echo " BENCHMARK RESULTS"
echo "=============================="
echo "Total emails: 100"
echo "Processing time: ${TOTAL_TIME}s"
echo "Avg per email: $(echo "scale=2; $TOTAL_TIME / 100" | bc)s"
echo "Emails/min: $(echo "scale=1; 100 * 60 / $TOTAL_TIME" | bc)"
echo "=============================="
