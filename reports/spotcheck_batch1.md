# Spot-check: augmentation batch 1 (test + val)

36 hand-written examples (20 abstention, 16 medium-confidence) plus 20 scripted distractor examples for test/val.
Please check these 6. For each, ask: does the new answer follow **only** from the evidence shown?

---

## IIQ-0524-A (abstain, test)


**Original**
- Symptoms: Inventory counts inconsistent between Warehouse and Storefront
- Recent changes: Enabled multi-region write replication for inventory DB
  - `E1` OptimisticLockException: Version conflict for SKU-9982
  - `E2` Retry queue depth: 15k messages
  - `E3` Failed to update SKU-9982: current version 5, expected version 4
  - `E4` Concurrent update attempts per SKU: 50/sec
- Answer: `concurrency_race_condition` / high / cites ['E1', 'E3', 'E4']

**New example**
- Symptoms: Inventory counts inconsistent between Warehouse and Storefront
- Recent changes: None
  - `E1` Retry queue depth: 15k messages
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: The only evidence is a retry queue depth of 15k messages (E1), which shows that inventory updates are being retried but not why. This is consistent with write conflicts, a slow or failing consumer, replication lag or a downstream outage, and nothing here distinguishes between them. No recent change points to a specific cause, so the root cause cannot be determined from the available evidence.
- Next steps: Inspect error logs for failed inventory updates to see why messages are retried; Compare record versions between Warehouse and Storefront for an affected SKU; Check replication and consumer lag metrics for the inventory pipeline

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0357-A (abstain, val)


**Original**
- Symptoms: Users receiving error code CE-33992-6 when attempting to sign in; account verification loops.
- Recent changes: Deployed new identity provider patch; updated DNS records for auth.api.playstation.net.
  - `E001` ERROR [AuthGateway] Upstream service unavailable: Connection refused to idp.internal:443.
  - `E002` DNS resolution time for auth domain increased to 5s; TTL expiration observed.
  - `E003` WARN [SessionMgr] Token validation failed: Clock skew detected between client and server > 300s.
- Answer: `deployment_regression` / high / cites ['E001']

**New example**
- Symptoms: Users receiving error code CE-33992-6 when attempting to sign in; account verification loops.
- Recent changes: Deployed new identity provider patch; updated DNS records for auth.api.playstation.net.
  - `E001` DNS resolution time for auth domain increased to 5s; TTL expiration observed.
  - `E002` WARN [SessionMgr] Token validation failed: Clock skew detected between client and server > 300s.
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: The evidence points in two directions: E001 shows DNS resolution for the auth domain slowing to 5 seconds, and E002 shows token validation failures from clock skew over 300 seconds. Either could cause sign-in loops, and two changes (an identity provider patch and DNS record updates) were made together. Neither signal is tied directly to the sign-in failures, so the root cause cannot be determined.
- Next steps: Check whether the identity provider is reachable from the auth gateway; Verify that the updated DNS records and their TTLs resolve correctly; Check time synchronization on the auth servers

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0096-A (abstain, val)


**Original**
- Symptoms: Scheduled jobs not triggering; system clock drifting
- Recent changes: Disabled NTP daemon to troubleshoot a separate networking issue
  - `T-1` System clock drift: +120 seconds
  - `T-2` INFO: Job 'daily_cleanup' scheduled for 02:00:00
  - `T-3` DEBUG: Current time is 02:02:00 - Job window expired
- Answer: `time_sync_error` / high / cites ['T-1', 'T-3']

**New example**
- Symptoms: Scheduled jobs not triggering
- Recent changes: No recent changes.
  - `T-1` INFO: Job 'daily_cleanup' scheduled for 02:00:00
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: The only evidence, T-1, shows the daily_cleanup job was scheduled for 02:00, but there is no log of the scheduler attempting or failing to run it. Jobs could be missed because of a stopped scheduler, a lock or leader-election problem, a clock or timezone issue, or a configuration change. The root cause cannot be determined from this evidence.
- Next steps: Check whether the scheduler process was running at 02:00 and what it logged; Compare the system clock and timezone with a reference time source; Review recent changes to job definitions and scheduler configuration

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0603-M (medium, test)


**Original**
- Symptoms: Intermittent 504 Gateway Timeouts during peak traffic; p99 latency increased from 200ms to 12s
- Recent changes: Updated database driver version from 42.2.1 to 42.5.0
  - `LOG_01` Connection pool saturation: 100/100 connections active for 45 seconds
  - `LOG_02` HikariPool-1 - Connection is not available, request timed out after 30000ms
  - `LOG_03` DB CPU utilization: 15%
  - `LOG_04` TCP Retransmission rate: 0.01%
- Answer: `database_connection_exhaustion` / high / cites ['LOG_01', 'LOG_02', 'LOG_03']

**New example**
- Symptoms: Intermittent 504 Gateway Timeouts during peak traffic; p99 latency increased from 200ms to 12s
- Recent changes: Updated database driver version from 42.2.1 to 42.5.0
  - `LOG_01` HikariPool-1 - Connection is not available, request timed out after 30000ms
  - `LOG_02` DB CPU utilization: 15%
  - `LOG_03` TCP Retransmission rate: 0.01%
- Answer: `database_connection_exhaustion` / **medium** / cites ['LOG_01', 'LOG_02', 'LOG_03']
- Explanation: LOG_01 shows requests timing out while waiting for a database connection from the pool, which explains the 504 errors and the latency spike. LOG_02 (database CPU at 15%) and LOG_03 (low TCP retransmissions) rule out database load and network problems. The driver upgrade may be holding connections longer, but there are no pool utilization metrics confirming the pool is exhausted, so confidence is medium.
- Next steps: Check connection pool active and idle counts during peak traffic; Enable connection leak detection to find connections not returned to the pool; Test the previous driver version under the same load

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0233-M (medium, test)


**Original**
- Symptoms: Update process hanging at 90%; device bricked requiring hard reset
- Recent changes: Released new firmware image with enhanced GPS algorithms; changed OTA server certificate
  - `OTA-001` Checksum validation failed for partition B; write operation aborted mid-stream
  - `CERT-002` SSL certificate pinning mismatch: Device rejected new server certificate chain
  - `MEM-003` Insufficient free space in recovery partition to stage new image before commit
- Answer: `disk_storage_exhaustion` / high / cites ['MEM-003', 'OTA-001']

**New example**
- Symptoms: Update process hanging at 90%; device bricked requiring hard reset
- Recent changes: Released new firmware image with enhanced GPS algorithms; changed OTA server certificate
  - `CERT-002` SSL certificate pinning mismatch: Device rejected new server certificate chain
  - `MEM-003` Insufficient free space in recovery partition to stage new image before commit
- Answer: `disk_storage_exhaustion` / **medium** / cites ['MEM-003']
- Explanation: MEM-003 shows the recovery partition lacks free space to stage the new image, which would explain an update that hangs near the end and leaves the device unbootable. CERT-002 shows a separate certificate pinning failure after the OTA server certificate change, which could also interrupt updates. There is no update log showing where the process stopped, so the storage problem is the more likely cause but confidence is medium.
- Next steps: Get the update log from an affected device to see the exact failure point; Compare free space in the recovery partition with the new image size; Fix the certificate pinning mismatch separately so it does not mask the result

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0484-M (medium, val)


**Original**
- Symptoms: Books failing to download; library list showing blank covers
- Recent changes: Migrated CDN provider; updated DRM license server endpoint
  - `EVD-4801` [05:30:10] ERROR: SSL handshake failed; certificate chain incomplete on new CDN edge
  - `EVD-4802` Download success rate 0% for files > 5MB; small metadata files succeed
  - `EVD-4803` DRM endpoint URL hardcoded in old firmware versions, incompatible with new license server protocol
- Answer: `certificate_tls_error` / high / cites ['EVD-4801', 'EVD-4802']

**New example**
- Symptoms: Books failing to download; library list showing blank covers
- Recent changes: Migrated CDN provider; updated DRM license server endpoint
  - `EVD-4801` [05:30:10] ERROR: SSL handshake failed; certificate chain incomplete on new CDN edge
  - `EVD-4802` DRM endpoint URL hardcoded in old firmware versions, incompatible with new license server protocol
- Answer: `certificate_tls_error` / **medium** / cites ['EVD-4801']
- Explanation: EVD-4801 shows SSL handshakes failing because the new CDN edge serves an incomplete certificate chain, which would stop book downloads after the CDN migration. EVD-4802 points to a second possible cause: old firmware has a hardcoded DRM endpoint that is incompatible with the new license server. Both changes were made together and there is no breakdown of failures by firmware version, so the certificate problem is the more likely cause but confidence is medium.
- Next steps: Verify the certificate chain served by the new CDN edge; Break down download failures by firmware version; Fix the certificate chain first, then check whether failures remain on old firmware

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0535-D (distractor, test)
Distractor ID(s): `E003` (borrowed from IIQ-0204). The answer must not cite it.

**Original**
- Symptoms: Valid license keys are rejected with 'Invalid Hardware ID' error after motherboard replacement; offline activation fails.
- Recent changes: Anti-tamper mechanism updated to bind license to TPM 2.0 unique ID instead of MAC address.
  - `E001` Hardware fingerprint mismatch: TPM EK hash differs from stored record
  - `E002` Activation server received 500+ requests with same user ID but new HWID
  - `E003` Local cache invalidated due to detected hardware change event
- Answer: `hardware_firmware_failure` / high / cites ['E001', 'E002', 'E003']

**New example**
- Symptoms: Valid license keys are rejected with 'Invalid Hardware ID' error after motherboard replacement; offline activation fails.
- Recent changes: Anti-tamper mechanism updated to bind license to TPM 2.0 unique ID instead of MAC address.
  - `E001` Hardware fingerprint mismatch: TPM EK hash differs from stored record
  - `E002` Activation server received 500+ requests with same user ID but new HWID
  - `E003` Automatic quarantine triggered for 15 internal IPs due to false positive behavioral analysis
  - `E004` Local cache invalidated due to detected hardware change event
- Answer: `hardware_firmware_failure` / **high** / cites ['E001', 'E002', 'E004']
- Explanation: The incident is caused by a mismatch between the stored license hardware fingerprint and the current system TPM 2.0 Endorsement Key hash. The recent anti-tamper update changed the binding logic from MAC address to TPM ID. The motherboard replacement inherently changed the TPM identity, which is confirmed by log E001 showing the hash difference. Log E004 indicates the local cache was invalidated due to this detected hardware change, and metric E002 shows repeated activation failures with the new HWID.
- Next steps: Trigger a license re-binding process to associate the existing license with the new TPM EK hash.; Verify TPM 2.0 status and initialization on the replaced motherboard.; Implement an administrative override workflow or grace period for verified hardware replacements.; Monitor activation server logs for further mismatch errors after the reset.

Verdict: ☐ OK ☐ Fix: ____

---
