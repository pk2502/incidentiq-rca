# Spot-check: augmentation batches 2-4 (train)

120 hand-written training examples (70 abstention, 50 medium). A random 10% sample (seed 7) is below.
For each, ask: does the new answer follow **only** from the evidence shown?

---

## IIQ-0172-A (abstain)

**Original**
- Symptoms: Index lag increasing; documents not appearing in search for 30+ minutes
- Recent changes: Increased document field size to support long-form descriptions.
  - `E1` Elasticsearch cluster health: YELLOW; 1 shard unassigned
  - `E2` Disk space on node-idx-02: 96% full; read-only block enabled
  - `E3` Write throughput dropped to 0 ops/sec
- Answer: `disk_storage_exhaustion` / high / cites ['E1', 'E2', 'E3']

**New example**
- Symptoms: Index lag increasing; documents not appearing in search for 30+ minutes
- Recent changes: No recent changes.
  - `E1` Elasticsearch cluster health: YELLOW; 1 shard unassigned
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: E1 shows the cluster in yellow state with one unassigned shard, which can reduce capacity, but a single unassigned replica does not usually stop indexing. The lag could come from disk limits, node failures, mapping problems or slow ingestion, and no change is recorded. The root cause cannot be determined without node and indexing details.
- Next steps: Check why the shard is unassigned using the allocation explain API; Check disk usage and index blocks on each data node; Check indexing errors and write throughput

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0612-A (abstain)

**Original**
- Symptoms: Logs are missing for a 30-minute window across all services
- Recent changes: Changed the log retention policy from 30 days to 90 days without increasing disk allocation.
  - `E1` Ingestion rate: 0 events/sec between 14:00 and 14:30
  - `E2` ERROR: Disk quota exceeded for /data/logs
  - `E3` INFO: Auto-recovery triggered at 14:31
  - `E4` CPU usage: 10%
- Answer: `disk_storage_exhaustion` / high / cites ['E1', 'E2', 'E4']

**New example**
- Symptoms: Logs are missing for a 30-minute window across all services
- Recent changes: None
  - `E1` Ingestion rate: 0 events/sec between 14:00 and 14:30
  - `E2` INFO: Auto-recovery triggered at 14:31
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: E1 shows ingestion stopped completely between 14:00 and 14:30, and E2 shows it recovered automatically at 14:31. A full stop followed by self-recovery could come from a full disk that was cleaned up, a process that crashed and restarted, or a network outage, and the evidence does not show which. The root cause cannot be determined.
- Next steps: Check the aggregator's error logs between 14:00 and 14:31; Check disk usage history on the log volume; Check what the auto-recovery step actually did

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0580-A (abstain)

**Original**
- Symptoms: Text generation produces gibberish; token probabilities sum to <1.0
- Recent changes: Quantized model weights from FP16 to INT4 for performance optimization
  - `EVD-001` [ERROR] Softmax output invalid: quantization scale factor applied twice to attention heads
  - `EVD-002` Perplexity score skyrocketed from 12.5 to 8500.0 post-quantization
  - `EVD-003` Inference engine config 'double_quantize' set to true, conflicting with pre-quantized weights
- Answer: `configuration_error` / high / cites ['EVD-001', 'EVD-002', 'EVD-003']

**New example**
- Symptoms: Text generation produces gibberish; token probabilities sum to <1.0
- Recent changes: Quantized model weights from FP16 to INT4 for performance optimization
  - `EVD-001` Perplexity score skyrocketed from 12.5 to 8500.0 post-quantization
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: EVD-001 shows perplexity jumping from 12.5 to 8,500 after the move to INT4, so the quantization change is clearly involved, but the evidence does not show how. Bad calibration, a mismatch between the weights and the engine's quantization settings, an unsupported kernel or a faulty conversion would all produce this. The specific root cause cannot be determined without engine logs.
- Next steps: Check inference engine logs for quantization or scaling warnings; Compare the engine's quantization settings with how the weights were quantized; Evaluate the INT4 weights with a reference implementation

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0418-A (abstain)

**Original**
- Symptoms: Audio dropout every 10 seconds; connection disconnecting on movement
- Recent changes: Updated Bluetooth stack to version 5.3; changed codec default from AAC to LDAC
  - `EVD-1901` [10:12:45] WARN: Buffer underrun; LDAC bitrate 990kbps exceeds available bandwidth on congested channel
  - `EVD-1902` Signal strength (RSSI) stable, but packet retransmission rate spiked to 30%
  - `EVD-1903` LDAC adaptive mode disabled, forcing high-bitrate transmission in interference-heavy environments
- Answer: `configuration_error` / high / cites ['EVD-1901', 'EVD-1902', 'EVD-1903']

**New example**
- Symptoms: Audio dropout every 10 seconds; connection disconnecting on movement
- Recent changes: Updated Bluetooth stack to version 5.3; changed codec default from AAC to LDAC
  - `EVD-1901` Signal strength (RSSI) stable, but packet retransmission rate spiked to 30%
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: EVD-1901 shows a 30% packet retransmission rate with stable signal strength, so the dropouts are not caused by weak signal. The Bluetooth stack update and the switch to the LDAC codec happened together, and either could explain retransmissions, as could radio interference in the environment. The evidence does not separate these possibilities.
- Next steps: Test with the previous codec on the new Bluetooth stack; Check bitrate and buffer logs during a dropout; Scan for interference on the channels in use

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0061-A (abstain)

**Original**
- Symptoms: Cycle stopping mid-wash; error code 'dE' (Door Error) displayed when door is closed; app showing 'Offline'
- Recent changes: Updated motor control firmware; calibrated door lock sensor sensitivity; changed Wi-Fi keep-alive interval
  - `EVD-001` MCU log: 'Door lock sensor reading 0 (Open) despite solenoid engaged; safety interlock triggered'
  - `EVD-002` Wi-Fi RSSI stable at -50dBm, but TCP keep-alive packets dropped due to router firewall rule
  - `EVD-003` Sensor threshold set to 'High Sensitivity', causing false positives from minor vibrations during spin cycle
- Answer: `hardware_firmware_failure` / high / cites ['EVD-001', 'EVD-003']

**New example**
- Symptoms: Cycle stopping mid-wash; error code 'dE' (Door Error) displayed when door is closed; app showing 'Offline'
- Recent changes: Updated motor control firmware; calibrated door lock sensor sensitivity; changed Wi-Fi keep-alive interval
  - `EVD-001` Wi-Fi RSSI stable at -50dBm, but TCP keep-alive packets dropped due to router firewall rule
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: EVD-001 explains why the app shows the machine as offline (keep-alive packets dropped by a router firewall rule), but it does not explain the door error that stops the cycle. Three changes were made together, including the motor firmware and the door lock sensor calibration, and nothing here shows which is responsible. The cause of the door error cannot be determined from this evidence.
- Next steps: Read the MCU log for door lock sensor values when the error occurs; Revert the door sensor calibration on one unit and run a test cycle; Fix the firewall rule separately so connectivity is not confused with the door issue

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0168-A (abstain)

**Original**
- Symptoms: Model accuracy plateaus at 60% despite increasing dataset size; validation loss oscillates wildly.
- Recent changes: Data augmentation pipeline added random rotation up to 360 degrees; learning rate scheduler changed to cosine annealing.
  - `E001` Label mismatch: rotated images retained original bounding box coordinates
  - `E002` Gradient norm exploding during backpropagation steps
  - `E003` Class distribution skewed 90:10 after augmentation filtering
- Answer: `ml_model_data_issue` / high / cites ['E001', 'E002', 'E003']

**New example**
- Symptoms: Model accuracy plateaus at 60% despite increasing dataset size; validation loss oscillates wildly.
- Recent changes: Data augmentation pipeline added random rotation up to 360 degrees; learning rate scheduler changed to cosine annealing.
  - `E001` Gradient norm exploding during backpropagation steps
- Answer: `insufficient_evidence` / **low** / cites []
- Explanation: E001 shows exploding gradient norms, which would explain the unstable validation loss, but not what causes them. Two changes were made together, aggressive rotation augmentation and a new learning rate schedule, and labelling or data problems could also make training unstable. The evidence does not separate these, so the root cause cannot be determined.
- Next steps: Retrain with the previous learning rate schedule and the new augmentation, then the reverse; Inspect augmented samples to check that labels still match the images; Track per-class loss to see whether instability is concentrated in some classes

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0165-M (medium)

**Original**
- Symptoms: System fails to boot after factory reset with 'BitLocker Recovery Key Required' prompt despite TPM being cleared.
- Recent changes: BIOS update enabled 'Secure Boot' by default; Windows Autopilot profile modified to enforce encryption.
  - `E001` TPM PCR7 mismatch: boot configuration data altered post-reset
  - `E002` Encryption status shows 'Waiting for Activation' in pre-boot environment
  - `E003` Volume master key inaccessible due to sealed TPM binding
- Answer: `security_policy_misconfiguration` / high / cites ['E001', 'E003']

**New example**
- Symptoms: System fails to boot after factory reset with 'BitLocker Recovery Key Required' prompt despite TPM being cleared.
- Recent changes: BIOS update enabled 'Secure Boot' by default; Windows Autopilot profile modified to enforce encryption.
  - `E001` Encryption status shows 'Waiting for Activation' in pre-boot environment
  - `E002` Volume master key inaccessible due to sealed TPM binding
- Answer: `security_policy_misconfiguration` / **medium** / cites ['E001', 'E002']
- Explanation: E002 shows the volume key cannot be released because of the TPM binding, and E001 shows encryption waiting for activation before boot. With Secure Boot newly enabled by the BIOS update and encryption enforced by the Autopilot profile, a change in boot configuration likely broke the TPM seal. The measured boot values are not shown, so confidence is medium.
- Next steps: Compare TPM PCR values before and after the Secure Boot change; Suspend BitLocker before BIOS updates on remaining devices; Recover affected devices with their recovery keys and re-seal to the TPM

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0012-M (medium)

**Original**
- Symptoms: Invoices are being generated with incorrect totals for customers in the EU region.
- Recent changes: Updated the tax calculation library to version 2.1.0 to support new EU regulations.
  - `E1` Currency conversion: 100 USD -> 92 EUR (Rate: 0.92).
  - `E2` Log: 'Applying VAT 20% to total: 92 EUR'.
  - `E3` Log: 'Applying VAT 20% again: 110.4 EUR'
- Answer: `software_bug` / high / cites ['E2', 'E3']

**New example**
- Symptoms: Invoices are being generated with incorrect totals for customers in the EU region.
- Recent changes: Updated the tax calculation library to version 2.1.0 to support new EU regulations.
  - `E1` Currency conversion: 100 USD -> 92 EUR (Rate: 0.92).
  - `E2` Log: 'Applying VAT 20% to total: 92 EUR'.
- Answer: `software_bug` / **medium** / cites ['E2']
- Explanation: E1 shows the currency conversion and E2 shows 20% VAT applied to the converted total, both of which look correct on their own. Since the tax calculation library was updated, a change in how or how often tax is applied is the likely cause of the incorrect EU totals. No log shows the step where the total goes wrong, so confidence is medium.
- Next steps: Log each step of the invoice calculation for an affected EU customer; Compare totals from the previous and new tax library versions; Add a test that checks VAT is applied exactly once

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0512-M (medium)

**Original**
- Symptoms: Slow response times for users with many followers
- Recent changes: Increased the maximum number of followers allowed per user.
  - `E1` DEBUG: Query execution time: 2.5s for user_id=123 (10k followers)
  - `E2` DEBUG: Query execution time: 10ms for user_id=456 (10 followers)
  - `E3` EXPLAIN: Sequential scan on followers table
- Answer: `database_performance` / high / cites ['E1', 'E2', 'E3']

**New example**
- Symptoms: Slow response times for users with many followers
- Recent changes: Increased the maximum number of followers allowed per user.
  - `E1` DEBUG: Query execution time: 2.5s for user_id=123 (10k followers)
  - `E2` DEBUG: Query execution time: 10ms for user_id=456 (10 followers)
- Answer: `database_performance` / **medium** / cites ['E1', 'E2']
- Explanation: E1 and E2 show the same query taking 2.5 seconds for a user with 10,000 followers and 10 ms for a user with 10 followers, so query time grows with follower count. Since the follower limit was raised, the followers query likely does not scale, for example because it scans rows instead of using an index. The query plan is not shown, so confidence is medium.
- Next steps: Run EXPLAIN on the followers query for a large account; Check which indexes exist on the followers table; Add an index or paginate the query and re-measure

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0343-M (medium)

**Original**
- Symptoms: Stale price feeds causing liquidation errors; oracle data lag
- Recent changes: Updated consensus mechanism for validator nodes
  - `ev_701` Error: Price update rejected due to timestamp deviation > 15s
  - `ev_702` Block production time averaged 12s, exceeding the 10s target
  - `ev_703` Three out of five validator nodes reported synchronization delays
- Answer: `deployment_regression` / high / cites ['ev_701', 'ev_702', 'ev_703']

**New example**
- Symptoms: Stale price feeds causing liquidation errors; oracle data lag
- Recent changes: Updated consensus mechanism for validator nodes
  - `ev_701` Block production time averaged 12s, exceeding the 10s target
  - `ev_702` Three out of five validator nodes reported synchronization delays
- Answer: `deployment_regression` / **medium** / cites ['ev_701', 'ev_702']
- Explanation: ev_701 shows block production averaging 12 seconds against a 10-second target, and ev_702 shows three of five validators reporting synchronization delays, both after the consensus mechanism update. Slower blocks would delay oracle price updates and explain stale feeds. No rejected price updates are shown, so confidence is medium.
- Next steps: Check oracle logs for rejected or delayed price updates; Compare block times before and after the consensus update; Roll back the consensus change on a test network and measure

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0599-M (medium)

**Original**
- Symptoms: Critical error logs missing from dashboard; alerting system silent during outage.
- Recent changes: Updated Fluentd configuration to parse new JSON format; rotated log shipping credentials.
  - `E001` ERROR [Fluentd] Parse error: Unexpected token at position 42 in log stream 'app-prod'.
  - `E002` Log ingestion rate dropped to 0 events/sec for cluster 'us-east-1'.
  - `E003` WARN [AuthModule] Authentication failed for log forwarder: Invalid API key provided.
- Answer: `auth_credential_error` / high / cites ['E002', 'E003']

**New example**
- Symptoms: Critical error logs missing from dashboard; alerting system silent during outage.
- Recent changes: Updated Fluentd configuration to parse new JSON format; rotated log shipping credentials.
  - `E001` ERROR [Fluentd] Parse error: Unexpected token at position 42 in log stream 'app-prod'.
  - `E002` WARN [AuthModule] Authentication failed for log forwarder: Invalid API key provided.
- Answer: `auth_credential_error` / **medium** / cites ['E002']
- Explanation: E002 shows the log forwarder failing to authenticate with an invalid API key, which would stop logs from being shipped, and the credentials were rotated recently. E001 shows a separate parse error after the Fluentd format change, which could also drop some logs. There is no ingestion data showing whether delivery stopped entirely, so the credential problem is the more likely cause but confidence is medium.
- Next steps: Check ingestion rates per cluster to see whether delivery stopped entirely; Update the forwarder with the rotated API key; Fix the Fluentd parser for the new JSON format

Verdict: ☐ OK ☐ Fix: ____

---

## IIQ-0843-M (medium)

**Original**
- Symptoms: Search index is lagging by 4 hours; documents are not appearing in search results in real-time.
- Recent changes: Enabled 'detailed-highlighting' feature which increased the size of indexed documents by 40%.
  - `E1` Kafka consumer lag for 'index-topic' is 12.5 million messages.
  - `E2` WARN: Elasticsearch bulk request failed: 429 Too Many Requests (Circuit Breaker triggered).
  - `E3` Elasticsearch JVM Heap usage at 94%.
  - `E4` Indexing thread sleep: backing off for 5000ms due to pressure.
- Answer: `capacity_resource_exhaustion` / high / cites ['E1', 'E2', 'E3', 'E4']

**New example**
- Symptoms: Search index is lagging by 4 hours; documents are not appearing in search results in real-time.
- Recent changes: Enabled 'detailed-highlighting' feature which increased the size of indexed documents by 40%.
  - `E1` Kafka consumer lag for 'index-topic' is 12.5 million messages.
  - `E2` Elasticsearch JVM Heap usage at 94%.
  - `E3` Indexing thread sleep: backing off for 5000ms due to pressure.
- Answer: `capacity_resource_exhaustion` / **medium** / cites ['E1', 'E2', 'E3']
- Explanation: E1 shows 12.5 million messages of consumer lag, E2 shows the Elasticsearch heap at 94%, and E3 shows indexing threads backing off because of pressure. Together with the 40% increase in document size, this points to the cluster lacking capacity to index the larger documents. No rejection errors from Elasticsearch confirm it, so confidence is medium.
- Next steps: Check Elasticsearch for rejected bulk requests or circuit breaker trips; Compare heap usage with and without detailed highlighting enabled; Add capacity or reduce document size before re-enabling the feature

Verdict: ☐ OK ☐ Fix: ____

---
