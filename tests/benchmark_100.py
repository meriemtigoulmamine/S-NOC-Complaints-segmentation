#!/usr/bin/env python3
"""
End-to-end load benchmark: pre-creates 50 accounts (locking 10 of them),
injects 100 mixed-type emails into the ingester, then polls docker logs
until all emails are reported as processed.
"""
import time
import random
import requests
import subprocess

# Local test endpoints: ingester API and SNOC backend (docker-compose port mapping).
API = "http://localhost:13098/ingest"
BACKEND = "http://localhost:13099/api/accounts"
# Sender must be whitelisted for requests to proceed past the whitelist check.
SENDER = "alaagnt01@gmail.com"
TOTAL = 100

# 8-digit POS code and 9-digit OTP generators (f-strings with random ints).
def gen8(): return f"{random.randint(10_000_000, 99_999_999)}"
def gen9(): return f"{random.randint(100_000_000, 999_999_999)}"

# Random data pools used to build realistic request bodies.
REGIONS = ["Algiers", "Oran", "Constantine", "Setif", "Annaba"]
STORES = ["Epicerie", "Superette", "Station", "Pharmacie", "Cafe",
          "Boutique", "Restaurant", "Hotel", "Clinique", "Garage"]

print("[1/3] Creating 50 accounts (for OTP/Pwd/Unlock)...")
# Pre-create accounts so OTP/Pwd/Unlock requests have valid targets.
created = []
for i in range(50):
    pos = gen8()
    r = requests.post(BACKEND, json={
        "pos_code": pos, "pos_name": f"Test {i}", "region": random.choice(REGIONS),
        "phone": f"0550{pos[:6]}", "email": SENDER
    }, timeout=5)
    created.append(pos)
    print(".", end="", flush=True)

print(f"\n[1/3] Locking 10 accounts...")
# Lock the first 10 created accounts so unlock requests have something to unlock.
for pos in created[:10]:
    requests.post(f"{BACKEND}/{pos}/lock", json={}, timeout=5)
    print(".", end="", flush=True)

print(f"\n[2/3] Injecting {TOTAL} emails...")
t0 = time.time()
# Inject a deterministic mix (i % 4) of the four request types: VPN, OTP, Pwd, Unlock.
for i in range(TOTAL):
    pos = gen8()
    region = random.choice(REGIONS)
    case = i % 4
    if case == 0:  # VPN
        body = f"Need VPN for POS {pos}. Store: {random.choice(STORES)}. Region: {region}."
        sub = "VPN Access"
    elif case == 1:  # OTP
        p = random.choice(created)
        body = f"Change OTP to {gen9()} for POS {p}"
        sub = "OTP Update"
    elif case == 2:  # Password Reset
        p = random.choice(created)
        body = f"Reset password for POS {p}"
        sub = "Reset Password"
    else:  # Unlock
        p = random.choice(created[:10])
        body = f"Unlock POS {p} in {region}"
        sub = "Unlock Account"
    requests.post(API, json={"requester_email": SENDER, "subject": sub, "body": body}, timeout=5)
    print(".", end="", flush=True)

print(f"\nInjected {TOTAL} emails in {(time.time()-t0)*1000:.0f}ms")

print("[3/3] Waiting for processing...")
t0 = time.time()
done = 0
# Poll the snoc-agent container logs for "processed in" markers until all 100 are done.
while done < TOTAL:
    r = subprocess.run(["docker", "compose", "logs", "snoc-agent", "--tail", "500"],
                       capture_output=True, text=True, timeout=10)
    done = r.stdout.count("processed in")
    elapsed = int(time.time() - t0)
    print(f"\r  [{elapsed}s] {done}/{TOTAL} done  ", end="", flush=True)
    time.sleep(5)

total = time.time() - t0
print(f"\n{'='*45}")
print(f"  BENCHMARK: 100 emails")
print(f"{'='*45}")
print(f"  Total time:  {total:.1f}s")
print(f"  Avg/email:   {total/100:.2f}s")
print(f"  Throughput:  {100*60/total:.1f} emails/min")
print(f"{'='*45}")
