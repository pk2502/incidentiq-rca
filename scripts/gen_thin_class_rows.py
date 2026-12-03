"""Generate new synthetic_expansion rows for the three thinnest classes:
  database_connection_exhaustion (+11), dns_error (+9), ml_model_data_issue (+9)
Starting IIQ id: 891. All rows go to train split, in_scope, high confidence.
Output: data/augment/thin_class_rows.csv
Usage: python3 -I scripts/gen_thin_class_rows.py data/augment/thin_class_rows.csv
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from taxonomy import INSTRUCTION, CATEGORY

out_path = sys.argv[1]

COLS = ["incident_id", "split", "origin", "aug_type", "source_id", "data_provenance",
        "domain_scope", "service", "n_evidence", "root_cause", "incident_category",
        "confidence", "eval_eligible", "prompt", "completion"]

def row(iid, service, root_cause, incident, completion_dict):
    comp = dict(completion_dict)
    comp["root_cause"] = root_cause
    comp["incident_category"] = CATEGORY[root_cause]
    comp["confidence"] = "high"
    return {
        "incident_id": iid,
        "split": "train",
        "origin": "synthetic_expansion",
        "aug_type": "",
        "source_id": "",
        "data_provenance": "synthetic",
        "domain_scope": "in_scope",
        "service": service,
        "n_evidence": len(incident["evidence"]),
        "root_cause": root_cause,
        "incident_category": CATEGORY[root_cause],
        "confidence": "high",
        "eval_eligible": "False",
        "prompt": INSTRUCTION + "\n" + json.dumps(incident, ensure_ascii=False),
        "completion": json.dumps(comp, ensure_ascii=False),
    }

records = []

# ─────────────────────────────────────────────
# database_connection_exhaustion  (+11, IIQ-0891..0901)
# ─────────────────────────────────────────────

records.append(row("IIQ-0891", "recommendation-engine",
    "database_connection_exhaustion",
    {
        "service": "recommendation-engine",
        "symptoms": "P95 latency on /recommendations jumped from 80ms to 4s; 'too many connections' errors in logs.",
        "recent_changes": "Deployed v3.2.0 adding personalisation feature with per-request DB lookups.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "ERROR: too many connections for role 'reco_user' (max 100, current 100)"},
            {"id": "E2", "kind": "metric", "text": "DB active connections: spiked from 20 to 100 at 14:05 UTC, sustained"},
            {"id": "E3", "kind": "log",    "text": "New feature branch opens a new DB connection per scoring request, never closes it"},
            {"id": "E4", "kind": "metric", "text": "Request rate unchanged at 300 rps; latency spike coincides with v3.2.0 deploy"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "v3.2.0 introduced per-request DB connection creation without pooling or cleanup. At 300 rps the connection count immediately hit the 100-connection role limit (E1, E2). The deployment timestamp matches the latency spike (E4), and the code path is confirmed in E3. All latency is queuing for a free connection slot.",
     "next_steps": ["Revert to v3.1.x to restore service while the fix is prepared.",
                    "Refactor the personalisation feature to draw from the existing PgBouncer pool instead of opening raw connections.",
                    "Add a connection-count alert at 80% of the role limit to catch this earlier."]}
))

records.append(row("IIQ-0892", "analytics-aggregator",
    "database_connection_exhaustion",
    {
        "service": "analytics-aggregator",
        "symptoms": "Nightly aggregation job fails after 10 minutes; dashboard shows stale metrics.",
        "recent_changes": "Increased parallelism of aggregation workers from 4 to 32 to reduce job duration.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "FATAL: remaining connection slots are reserved for non-replication superuser connections"},
            {"id": "E2", "kind": "metric", "text": "PostgreSQL max_connections=200; active connections at job start: 196"},
            {"id": "E3", "kind": "config", "text": "aggregator.workers=32; each worker opens 2 connections (read + write)"},
            {"id": "E4", "kind": "log",    "text": "32 workers × 2 connections = 64 new connections requested; only 4 slots available"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Increasing workers from 4 to 32 caused the job to request 64 simultaneous DB connections (E3, E4). With only 4 free slots available at job start (E2), workers immediately exhausted the pool and PostgreSQL rejected further connections with the reserved-slot error (E1). The fix requires either reducing parallelism or increasing max_connections with matching PgBouncer pool sizing.",
     "next_steps": ["Reduce aggregator.workers to 8 (16 connections) to stay within the available pool.",
                    "Increase PostgreSQL max_connections and tune PgBouncer pool_size to support 64 connections safely.",
                    "Pre-flight check: query pg_stat_activity before job start and abort if free slots < required connections."]}
))

records.append(row("IIQ-0893", "elasticsearch-sync-worker",
    "database_connection_exhaustion",
    {
        "service": "elasticsearch-sync-worker",
        "symptoms": "Index rebuild job hangs indefinitely; Elasticsearch documents falling behind by 2h+.",
        "recent_changes": "No application changes; RDS instance was scaled down from db.r5.4xlarge to db.r5.2xlarge.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "RDS max_connections reduced from 5000 to 2500 after instance downsize"},
            {"id": "E2", "kind": "metric", "text": "search-indexer-worker pool_size=3000 (unchanged); connections refused after resize"},
            {"id": "E3", "kind": "log",    "text": "OperationalError: FATAL: sorry, too many clients already"},
            {"id": "E4", "kind": "log",    "text": "Index rebuild acquired 2500 connections and hung waiting for 501 more"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Downsizing the RDS instance reduced the automatically computed max_connections from 5000 to 2500 (E1). The indexer's connection pool was sized to 3000, so it immediately exhausted the new limit and hung waiting for connections that would never be granted (E2, E3, E4). This is an infrastructure–application configuration mismatch, not an application bug.",
     "next_steps": ["Update search-indexer-worker pool_size to 2000 (80% of new max_connections).",
                    "Either restore db.r5.4xlarge or accept the reduced pool and re-test throughput.",
                    "Document max_connections as a derived value that must be re-evaluated after any RDS resize."]}
))

records.append(row("IIQ-0894", "event-sourcing-service",
    "database_connection_exhaustion",
    {
        "service": "event-sourcing-service",
        "symptoms": "Event writes returning 503 intermittently; consumer lag growing on all topics.",
        "recent_changes": "Added a second read replica and updated application connection string to round-robin both replicas.",
        "evidence": [
            {"id": "E1", "kind": "config", "text": "Connection string targets primary + 2 replicas; PgBouncer pool_size=50 per host"},
            {"id": "E2", "kind": "metric", "text": "Primary DB connections: 148/150 (max_connections=150)"},
            {"id": "E3", "kind": "log",    "text": "Write requests connect directly to primary bypassing PgBouncer; pool not used for writes"},
            {"id": "E4", "kind": "metric", "text": "503 rate correlates with write volume spikes, not read volume"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Write connections bypass PgBouncer and connect directly to the primary (E3), so the primary's max_connections=150 is the hard ceiling for write throughput. During spikes, write demand alone exhausts the primary's connection slots (E2, E4). The PgBouncer pool added for read replicas (E1) does not protect the primary write path.",
     "next_steps": ["Route all write connections through a dedicated PgBouncer pool targeting the primary.",
                    "Raise primary max_connections to 300 and tune shared_buffers accordingly.",
                    "Add a PgBouncer saturation alert on the primary pool."]}
))

records.append(row("IIQ-0895", "content-delivery-api",
    "database_connection_exhaustion",
    {
        "service": "content-delivery-api",
        "symptoms": "API returns 500 errors for 15% of requests during peak hours (12:00–14:00 UTC).",
        "recent_changes": "Traffic doubled after a marketing campaign launched yesterday.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "DB connection pool utilization: 100% from 11:55 UTC; queue depth 200+"},
            {"id": "E2", "kind": "log",    "text": "HikariCP: Connection is not available, request timed out after 30000ms"},
            {"id": "E3", "kind": "metric", "text": "Requests per second: 1200 (up from 600 baseline); pool_size=20 (unchanged)"},
            {"id": "E4", "kind": "metric", "text": "Average query duration unchanged at 15ms; pool size is the bottleneck"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Traffic doubling from the campaign (E3) exposed the static pool size of 20 as a throughput ceiling. At 1200 rps with 15ms average query time, the pool must sustain ~18 concurrent connections at minimum — leaving zero headroom for spikes (E4). The pool queue grew to 200+ and requests timed out (E1, E2). Query performance is healthy; only connection count is the constraint.",
     "next_steps": ["Increase HikariCP pool_size to 50 and validate DB server can support the additional connections.",
                    "Enable connection pool metrics in Datadog to alert at 80% utilization.",
                    "Evaluate read replicas to offload read traffic and reduce primary pool pressure."]}
))

records.append(row("IIQ-0896", "audit-log-writer",
    "database_connection_exhaustion",
    {
        "service": "audit-log-writer",
        "symptoms": "Audit logs missing for 3-hour window; compliance alert triggered.",
        "recent_changes": "Kubernetes HPA scaled audit-log-writer from 2 to 20 pods during a traffic spike.",
        "evidence": [
            {"id": "E1", "kind": "config", "text": "Each pod initialises a connection pool of size 10 on startup"},
            {"id": "E2", "kind": "metric", "text": "20 pods × 10 connections = 200 connections; PostgreSQL max_connections=100"},
            {"id": "E3", "kind": "log",    "text": "FATAL: role 'audit_writer' connection limit exceeded"},
            {"id": "E4", "kind": "metric", "text": "10 of 20 pods failed to acquire connections and silently dropped writes"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "HPA scale-out to 20 pods caused connection demand to reach 200 (E1, E2), double the PostgreSQL limit of 100. Half the pods could not acquire connections and silently discarded audit writes (E3, E4), creating the compliance gap. The pool-per-pod design does not account for horizontal scaling.",
     "next_steps": ["Set HPA max replicas to 8 to cap connections at 80 (safe headroom below the 100 limit).",
                    "Move to a central PgBouncer pool shared across all pods to decouple pod count from connection count.",
                    "Make audit writes fail loudly (alert + dead-letter queue) rather than silently dropping."]}
))

records.append(row("IIQ-0897", "graph-query-service",
    "database_connection_exhaustion",
    {
        "service": "graph-query-service",
        "symptoms": "Graph traversal queries timing out; 'connection refused' in 20% of requests.",
        "recent_changes": "Migrated from Neo4j Community (single instance) to Neo4j Cluster (3 nodes) last week.",
        "evidence": [
            {"id": "E1", "kind": "config", "text": "Neo4j Community default bolt.thread_pool_max_count=400; Cluster default=100 per node"},
            {"id": "E2", "kind": "metric", "text": "Application connection pool size=350; cluster cannot accept more than 300 total (100×3)"},
            {"id": "E3", "kind": "log",    "text": "org.neo4j.driver: Unable to acquire connection from the pool within 5000ms"},
            {"id": "E4", "kind": "metric", "text": "Errors started immediately after cluster cutover; query volume unchanged"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The migration reduced the total available bolt connections from 400 (single Community node) to 300 (100 per cluster node × 3). The application pool of 350 exceeds the new cluster capacity (E1, E2). Errors appeared immediately on cutover with no change in query volume (E4), confirming this is a configuration mismatch introduced by the migration, not a load increase.",
     "next_steps": ["Reduce application bolt pool size to 250 to stay within cluster limits.",
                    "Or increase Neo4j Cluster bolt.thread_pool_max_count to 150 per node after load testing.",
                    "Document connection limits as part of the migration runbook for future infrastructure changes."]}
))

records.append(row("IIQ-0898", "user-session-store",
    "database_connection_exhaustion",
    {
        "service": "user-session-store",
        "symptoms": "Login failures spiking; users redirected to error page on sign-in.",
        "recent_changes": "Enabled debug logging on all production pods to investigate an unrelated slowness issue.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "DEBUG mode enabled synchronous DB health-check ping every 100ms per pod"},
            {"id": "E2", "kind": "metric", "text": "50 pods × 10 pings/sec = 500 connections/sec; pool exhausted within seconds of debug enable"},
            {"id": "E3", "kind": "log",    "text": "FATAL: connection pool exhausted; login requests queued > 30s"},
            {"id": "E4", "kind": "metric", "text": "Login error rate 0% before debug enable; 40% immediately after"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Enabling debug logging activated a health-check ping every 100ms per pod (E1). Across 50 pods this generated 500 connection requests per second, overwhelming the connection pool in seconds (E2, E3). Login errors appeared immediately after the debug flag was set and disappeared when it was cleared (E4), confirming the debug configuration as the direct cause.",
     "next_steps": ["Disable debug logging immediately to restore service.",
                    "Remove or rate-limit the synchronous DB ping in debug mode; use an async health probe instead.",
                    "Gate debug-mode DB probes behind a feature flag that cannot be enabled on more than 2 pods simultaneously."]}
))

records.append(row("IIQ-0899", "job-queue-dispatcher",
    "database_connection_exhaustion",
    {
        "service": "job-queue-dispatcher",
        "symptoms": "Background jobs not being dispatched; queue depth growing unboundedly.",
        "recent_changes": "Upgraded job framework from Sidekiq 6 to Sidekiq 7; default concurrency changed.",
        "evidence": [
            {"id": "E1", "kind": "config", "text": "Sidekiq 7 default concurrency: 10 per process; 30 processes deployed = 300 threads"},
            {"id": "E2", "kind": "config", "text": "Database pool size in database.yml: 5 (unchanged from Sidekiq 6 era, was 3 processes)"},
            {"id": "E3", "kind": "log",    "text": "ActiveRecord::ConnectionTimeoutError: could not obtain a database connection within 5.000 seconds"},
            {"id": "E4", "kind": "metric", "text": "Job dispatch rate dropped to 0 at 09:12 UTC, matching Sidekiq 7 rollout"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The Sidekiq 7 upgrade changed default concurrency from 5 to 10 and the deployment grew to 30 processes, creating 300 worker threads (E1). The database.yml pool size of 5 was sized for the previous 3-process setup and was never updated. With 300 threads competing for 5 connections, nearly all jobs time out waiting for a connection (E2, E3). The timing aligns exactly with the Sidekiq 7 rollout (E4).",
     "next_steps": ["Set database pool size in database.yml to at least concurrency + 5 (15 per process).",
                    "Cap Sidekiq concurrency at 5 per process until pool size is updated.",
                    "Add a startup check that asserts pool_size >= concurrency + 2."]}
))

records.append(row("IIQ-0900", "feature-flag-service",
    "database_connection_exhaustion",
    {
        "service": "feature-flag-service",
        "symptoms": "Feature flag evaluations failing; all flags defaulting to off, impacting 8 downstream services.",
        "recent_changes": "Added a cache-miss fallback that queries the database directly when Redis is unavailable.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "Redis cluster unreachable since 11:40 UTC (separate incident)"},
            {"id": "E2", "kind": "metric", "text": "DB connections: jumped from 5 to 500 in 30 seconds after Redis outage began"},
            {"id": "E3", "kind": "log",    "text": "FATAL: remaining connection slots reserved for non-replication superuser"},
            {"id": "E4", "kind": "config", "text": "Cache-miss fallback has no connection limit; each flag evaluation opens a new connection"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "When Redis became unavailable (E1), all 500 rps of flag evaluation requests fell through to the DB fallback. The fallback opens a new connection per request with no pooling or rate limit (E4), causing connections to spike from 5 to 500 within 30 seconds (E2) and exhaust the DB server (E3). The fallback design amplified the Redis outage into a DB outage.",
     "next_steps": ["Rate-limit the DB fallback to a maximum of 20 concurrent connections using a semaphore.",
                    "Return cached (stale) flag values during cache outages rather than falling through to the DB.",
                    "Treat Redis unavailability as a circuit-breaker trigger: serve last-known values, alert on-call."]}
))

records.append(row("IIQ-0901", "ml-inference-logger",
    "database_connection_exhaustion",
    {
        "service": "ml-inference-logger",
        "symptoms": "Inference requests succeeding but audit trail missing; compliance dashboard showing gaps.",
        "recent_changes": "Switched from async batch logging to synchronous per-request logging for audit accuracy.",
        "evidence": [
            {"id": "E1", "kind": "config", "text": "Logging changed to synchronous; each inference request holds a DB connection for ~200ms"},
            {"id": "E2", "kind": "metric", "text": "At 500 rps × 200ms = 100 concurrent connections needed; pool_size=20"},
            {"id": "E3", "kind": "log",    "text": "SQLAlchemy: QueuePool limit of size 20 overflow 10 reached, connection timed out"},
            {"id": "E4", "kind": "metric", "text": "Log write success rate: 60%; 40% of audit records silently lost"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Switching to synchronous logging means each request holds a connection open for the full 200ms log write duration (E1). At 500 rps this requires 100 concurrent connections, five times the pool size of 20 (E2). Once the pool and overflow are exhausted, SQLAlchemy silently drops 40% of log writes rather than blocking the inference path (E3, E4). The audit gaps are a direct consequence of under-sizing the connection pool for the new synchronous design.",
     "next_steps": ["Increase pool_size to 120 and set overflow to 20 to handle peak load.",
                    "Alternatively, revert to async batch logging with a durable write-ahead queue to guarantee delivery.",
                    "Ensure log failures raise alerts rather than being silently swallowed."]}
))

# ─────────────────────────────────────────────
# dns_error  (+9, IIQ-0902..0910)
# ─────────────────────────────────────────────

records.append(row("IIQ-0902", "payment-processing-service",
    "dns_error",
    {
        "service": "payment-processing-service",
        "symptoms": "Payment processing failures for 12% of transactions; timeout errors on card network calls.",
        "recent_changes": "Migrated VPC DNS resolver from AWS Route 53 to an internal CoreDNS cluster last night.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "DNS resolution time for card-network.internal: increased from 2ms to 1800ms after migration"},
            {"id": "E2", "kind": "log",    "text": "dial tcp: lookup card-network.internal: no such host (intermittent)"},
            {"id": "E3", "kind": "config", "text": "CoreDNS ConfigMap missing forwarder entry for .internal zone; falls back to public resolvers"},
            {"id": "E4", "kind": "metric", "text": "Failure rate correlates with DNS timeout pattern; card network reachable via direct IP"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The CoreDNS ConfigMap omits a forwarder for the .internal zone (E3), causing payment-gateway to fall through to public resolvers that cannot resolve private hostnames. This produces intermittent NXDOMAIN errors (E2) and 1800ms resolution latency when the fallback times out (E1). The card network is reachable via direct IP (E4), confirming the problem is DNS-only and not network connectivity.",
     "next_steps": ["Add the .internal zone forwarder to the CoreDNS ConfigMap pointing to the internal DNS server.",
                    "Validate resolution of all .internal hostnames from each payment-gateway pod after the fix.",
                    "Add a DNS resolution health check to the payment-gateway readiness probe to catch this in future migrations."]}
))

records.append(row("IIQ-0903", "ingress-proxy-service",
    "dns_error",
    {
        "service": "ingress-proxy-service",
        "symptoms": "Intermittent 502 errors on 5% of upstream calls; errors non-deterministic across services.",
        "recent_changes": "Increased api-gateway pod count from 10 to 50 via HPA scale-out.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "kube-dns pods: 2; CPU at 100% after scale-out; DNS query queue depth 5000+"},
            {"id": "E2", "kind": "log",    "text": "dial tcp: i/o timeout resolving upstream-service.default.svc.cluster.local"},
            {"id": "E3", "kind": "metric", "text": "502 rate directly proportional to DNS query rate; stable when DNS query rate drops"},
            {"id": "E4", "kind": "config", "text": "ndots:5 in pod resolv.conf; each call generates up to 6 DNS lookups per request"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Scaling to 50 pods with ndots:5 (E4) multiplied DNS query volume by 5× (up to 6 lookups per request). Two kube-dns pods at 100% CPU cannot drain the query queue (E1), causing resolution timeouts that manifest as 502s on upstream calls (E2). The correlation between DNS query rate and error rate (E3) confirms DNS saturation as the root cause, not upstream service availability.",
     "next_steps": ["Scale kube-dns to at least 5 replicas immediately.",
                    "Set ndots:2 in api-gateway pod spec to reduce lookups per request from 6 to 2.",
                    "Enable NodeLocal DNSCache to reduce kube-dns load for in-cluster resolution."]}
))

records.append(row("IIQ-0904", "microservice-mesh-proxy",
    "dns_error",
    {
        "service": "microservice-mesh-proxy",
        "symptoms": "Service-to-service calls failing after a Kubernetes cluster upgrade; mTLS handshake timeouts.",
        "recent_changes": "Kubernetes upgraded from 1.28 to 1.30; CoreDNS also upgraded as part of the cluster upgrade.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "SERVFAIL responses for *.svc.cluster.local from CoreDNS after upgrade"},
            {"id": "E2", "kind": "config", "text": "CoreDNS 1.11 changed default cache TTL policy; negative cache TTL now 0 (was 30s)"},
            {"id": "E3", "kind": "metric", "text": "DNS query rate increased 40× after upgrade; coreDNS CPU spiked to 300%"},
            {"id": "E4", "kind": "log",    "text": "mTLS handshakes fail because sidecar cannot resolve peer service address"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "CoreDNS 1.11 changed the negative cache TTL to 0, disabling negative caching (E2). This caused every SERVFAIL to be re-queried immediately, creating a feedback loop that increased DNS query volume by 40× and saturated CoreDNS (E3). With CoreDNS overloaded, in-cluster DNS resolution returned SERVFAILs (E1), and the mesh proxy sidecar could not resolve peer addresses for mTLS (E4).",
     "next_steps": ["Set negative TTL back to 30s in the CoreDNS ConfigMap: `cache 30`.",
                    "Scale CoreDNS to handle the elevated query rate while the TTL fix propagates.",
                    "Pin CoreDNS version in the upgrade runbook and test DNS behaviour in a staging cluster before production upgrades."]}
))

records.append(row("IIQ-0905", "data-export-service",
    "dns_error",
    {
        "service": "data-export-service",
        "symptoms": "Scheduled exports to S3 failing with connection errors; manual triggers also affected.",
        "recent_changes": "Company rebranded; AWS account alias changed and internal DNS zone renamed from corp.internal to newcorp.internal.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "socket.gaierror: [Errno -2] Name or service not known: s3.corp.internal"},
            {"id": "E2", "kind": "config", "text": "data-export-service S3 endpoint hardcoded to s3.corp.internal in ConfigMap"},
            {"id": "E3", "kind": "metric", "text": "DNS lookups for s3.corp.internal returning NXDOMAIN since zone rename at 02:00 UTC"},
            {"id": "E4", "kind": "log",    "text": "s3.newcorp.internal resolves correctly; S3 bucket accessible via new hostname"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The DNS zone rename from corp.internal to newcorp.internal (E3) made the hardcoded S3 endpoint in the ConfigMap unresolvable (E1, E2). The service has been trying to connect to a hostname that no longer exists in DNS. The new hostname resolves correctly (E4), confirming this is a DNS configuration mismatch caused by the rename, not an S3 or network issue.",
     "next_steps": ["Update the S3 endpoint in the ConfigMap from s3.corp.internal to s3.newcorp.internal and redeploy.",
                    "Scan all ConfigMaps and Secrets for remaining corp.internal references.",
                    "Add a CNAME alias corp.internal → newcorp.internal during a transition period to catch missed references."]}
))

records.append(row("IIQ-0906", "cdn-origin-fetcher",
    "dns_error",
    {
        "service": "cdn-origin-fetcher",
        "symptoms": "Cache miss requests returning 503; CDN edge nodes unable to reach origin.",
        "recent_changes": "Origin server migrated to a new IP; DNS A record updated with TTL 86400.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "CDN edge nodes in AP-Southeast still resolving old origin IP 24h after DNS update"},
            {"id": "E2", "kind": "log",    "text": "TCP connection refused to 203.0.113.42 (old IP, now decommissioned)"},
            {"id": "E3", "kind": "config", "text": "TTL was 86400s before migration; edge nodes cached old record and have not expired it"},
            {"id": "E4", "kind": "metric", "text": "US and EU edges resolving new IP correctly; AP-Southeast edges updated DNS resolver 6h before migration"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The origin DNS record had a TTL of 86400 seconds (24h). AP-Southeast edge nodes that cached the record just before or at migration time are still serving the old IP 24 hours later (E1, E3). The old IP has been decommissioned, so origin fetches from those edges fail with connection refused (E2). US and EU edges that received the update earlier are unaffected (E4).",
     "next_steps": ["Temporarily re-route AP-Southeast edge traffic to a US or EU origin via CDN geo-steering rules.",
                    "Lower the DNS TTL to 300s before any future IP migrations; restore to 86400 after full propagation.",
                    "Keep the old IP reachable (even as a redirect) for one full TTL period after migration."]}
))

records.append(row("IIQ-0907", "auth-token-validator",
    "dns_error",
    {
        "service": "auth-token-validator",
        "symptoms": "JWT validation failing for 100% of requests; all API calls returning 401.",
        "recent_changes": "JWKS endpoint moved from auth.internal/jwks to auth-v2.internal/jwks.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "requests.exceptions.ConnectionError: Failed to resolve 'auth.internal'"},
            {"id": "E2", "kind": "config", "text": "JWKS_URI env var still set to https://auth.internal/jwks in auth-token-validator deployment"},
            {"id": "E3", "kind": "metric", "text": "DNS resolution for auth.internal: NXDOMAIN since old zone decommissioned at 08:00 UTC"},
            {"id": "E4", "kind": "log",    "text": "auth-v2.internal resolves correctly; JWKS endpoint accessible at new URL"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The JWKS_URI environment variable still points to the decommissioned auth.internal hostname (E2), which now returns NXDOMAIN (E3). The validator cannot fetch the public keys needed to verify JWTs, causing every validation attempt to fail (E1) and all API calls to return 401. The new endpoint is reachable at auth-v2.internal (E4); only the configuration is stale.",
     "next_steps": ["Update JWKS_URI to https://auth-v2.internal/jwks and redeploy auth-token-validator.",
                    "Cache the last successfully fetched JWKS with a short TTL so key rotation still works but a momentary DNS failure does not cause a 100% outage.",
                    "Add a startup probe that validates JWKS_URI is resolvable before the pod becomes ready."]}
))

records.append(row("IIQ-0908", "log-shipping-agent",
    "dns_error",
    {
        "service": "log-shipping-agent",
        "symptoms": "Log ingestion into central SIEM dropping to zero; security audit gaps accumulating.",
        "recent_changes": "SIEM provider changed their ingest endpoint from logs.siem-v1.com to ingest.siem-v2.com.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "Fluentd: getaddrinfo ENOTFOUND logs.siem-v1.com"},
            {"id": "E2", "kind": "config", "text": "Fluentd output plugin target hardcoded to logs.siem-v1.com; not updated after provider migration"},
            {"id": "E3", "kind": "metric", "text": "logs.siem-v1.com DNS record removed by provider at 00:00 UTC; NXDOMAIN since then"},
            {"id": "E4", "kind": "log",    "text": "Test curl to ingest.siem-v2.com:443 succeeds; authentication works with existing API key"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The SIEM provider decommissioned the v1 ingest DNS record at midnight (E3). Fluentd is hardcoded to the old hostname (E2) and has been failing DNS resolution since then (E1), dropping all log shipment. The new endpoint is reachable and authentication works (E4); only the Fluentd configuration needs updating.",
     "next_steps": ["Update the Fluentd output plugin target to ingest.siem-v2.com and restart the agent on all nodes.",
                    "Buffer logs locally (file buffer) during the fix window to avoid permanent loss of the accumulated gap.",
                    "Subscribe to provider maintenance notices to get advance warning of future endpoint changes."]}
))

records.append(row("IIQ-0909", "service-discovery-proxy",
    "dns_error",
    {
        "service": "service-discovery-proxy",
        "symptoms": "Service mesh routing broken; 30% of cross-namespace calls failing with unknown host errors.",
        "recent_changes": "Split a monolithic namespace into three domain namespaces (platform, data, frontend) as part of a restructure.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "dial tcp: lookup orders-service.default.svc.cluster.local: no such host"},
            {"id": "E2", "kind": "config", "text": "Service consumers still reference <service>.default.svc.cluster.local after services moved to platform/data/frontend namespaces"},
            {"id": "E3", "kind": "metric", "text": "NXDOMAIN rate: 0 before restructure; 1200/min after"},
            {"id": "E4", "kind": "log",    "text": "orders-service.platform.svc.cluster.local resolves correctly"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Services were moved to new namespaces but consuming services still use the old .default.svc.cluster.local DNS names (E2). Kubernetes DNS only resolves services in their actual namespace, so the old names return NXDOMAIN (E1, E3). The services are reachable at their new namespaced FQDNs (E4); the problem is stale DNS references in consumer configuration.",
     "next_steps": ["Create ExternalName Services in the default namespace pointing to each service's new FQDN as a bridge during the migration.",
                    "Update all consumer ConfigMaps and service mesh virtual services to use the new FQDNs.",
                    "Remove the ExternalName bridges after all consumers are updated."]}
))

records.append(row("IIQ-0910", "webhook-delivery-worker",
    "dns_error",
    {
        "service": "webhook-delivery-worker",
        "symptoms": "Webhook deliveries failing for all customers using custom domains; hosted domains unaffected.",
        "recent_changes": "Switched outbound DNS resolver from Google 8.8.8.8 to an internal filtering resolver.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "socket.gaierror: [Errno -2] Name or service not known for customer domain api.customer-corp.com"},
            {"id": "E2", "kind": "config", "text": "Internal filtering resolver blocks resolution of external domains not on the allowlist"},
            {"id": "E3", "kind": "metric", "text": "NXDOMAIN rate for external domains: 0% before resolver switch; 100% after"},
            {"id": "E4", "kind": "log",    "text": "Resolution succeeds when querying 8.8.8.8 directly; only internal resolver affected"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The internal filtering resolver is configured to block resolution of external domains not on a corporate allowlist (E2). Webhook-delivery-worker resolves customer-supplied domain names, which are inherently external and not pre-allowlisted. After the resolver switch, all external domain lookups return NXDOMAIN (E1, E3), while resolution via the previous public resolver still works (E4).",
     "next_steps": ["Configure the webhook-delivery-worker pods to use a separate DNS policy (or dnsConfig) that bypasses the filtering resolver.",
                    "Or add a wildcard allowlist rule in the filtering resolver for outbound webhook delivery workloads.",
                    "Ensure the resolver change is rolled back for affected pods immediately while a permanent fix is designed."]}
))

# ─────────────────────────────────────────────
# ml_model_data_issue  (+9, IIQ-0911..0919)
# ─────────────────────────────────────────────

records.append(row("IIQ-0911", "recommendation-ranker",
    "ml_model_data_issue",
    {
        "service": "recommendation-ranker",
        "symptoms": "Click-through rate dropped 35% after model retraining; recommendations dominated by a single category.",
        "recent_changes": "Retrained ranking model on last 7 days of data instead of 90 days after a data warehouse incident.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "Training data: 7-day window covers a holiday period with 80% of purchases in gifts category"},
            {"id": "E2", "kind": "metric", "text": "Post-deploy: gifts category accounts for 72% of recommendations across all user segments"},
            {"id": "E3", "kind": "log",    "text": "Model feature importance: category_id weight increased 4× vs previous model version"},
            {"id": "E4", "kind": "metric", "text": "A/B test: users on old model show 2.3× higher CTR on non-gift categories"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Shortening the training window to 7 days captured a holiday period where gifts dominated purchasing behaviour (E1). The model learned an overfit representation where category_id=gifts has 4× higher feature weight than any other category (E3). This caused 72% of recommendations across all segments to be gifts-related (E2), regardless of user history. The A/B test confirms the bias is model-induced, not user preference (E4).",
     "next_steps": ["Roll back to the previous model version immediately.",
                    "Retrain using the standard 90-day window, excluding or down-weighting the holiday anomaly period.",
                    "Add a category-distribution check to the model validation pipeline that alerts when any single category exceeds 30% of recommendations."]}
))

records.append(row("IIQ-0912", "churn-prediction-service",
    "ml_model_data_issue",
    {
        "service": "churn-prediction-service",
        "symptoms": "Churn model scoring all new users as high-risk; retention campaign budget wasted.",
        "recent_changes": "Added new user cohort (users < 7 days old) to the training dataset for the first time.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "New users churn at 65% within 7 days (early drop-off); label: churned=1"},
            {"id": "E2", "kind": "metric", "text": "Feature 'days_since_signup' highly correlated with churned=1 when < 7; model assigns high churn score to all users with low tenure"},
            {"id": "E3", "kind": "metric", "text": "Post-deploy: 40% of scored users are new accounts; churn score > 0.8 for 95% of them"},
            {"id": "E4", "kind": "log",    "text": "SHAP analysis: days_since_signup is top feature with negative coefficient (lower = higher churn score)"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Including new users in the training data introduced a spurious correlation: low tenure predicts churn because new users churn at 65% (E1). The model learned days_since_signup as the dominant feature (E4), scoring all new accounts as high-risk (E2, E3). This is a data contamination problem — new-user early churn is a different phenomenon from the mature-user churn the model is intended to predict.",
     "next_steps": ["Retrain the model excluding users with tenure < 30 days.",
                    "If new-user churn prediction is a business need, train a separate model for the < 30-day cohort.",
                    "Add a feature distribution report to the training pipeline that flags when a single feature accounts for > 20% of model variance."]}
))

records.append(row("IIQ-0913", "document-classifier",
    "ml_model_data_issue",
    {
        "service": "document-classifier",
        "symptoms": "Classification accuracy dropped from 94% to 71% after a production data format change.",
        "recent_changes": "Document ingestion pipeline now strips HTML tags before passing text to the classifier.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "Training data was raw HTML; model learned to use tag patterns (e.g. <h1>, <table>) as class signals"},
            {"id": "E2", "kind": "metric", "text": "Post-stripping: inputs contain only plain text; HTML-derived features are absent at inference time"},
            {"id": "E3", "kind": "metric", "text": "Accuracy degradation affects all document classes equally, not a specific subset"},
            {"id": "E4", "kind": "log",    "text": "Retraining on plain-text corpus achieves 93% accuracy in offline evaluation"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The model was trained on raw HTML documents and learned structural tags as classification signals (E1). After the ingestion pipeline began stripping HTML, the model's most informative features were removed at inference time (E2), causing uniform accuracy degradation across all classes (E3). Offline experiments confirm that retraining on plain text restores accuracy to 93% (E4), confirming this is a train-serve skew issue.",
     "next_steps": ["Deploy the plain-text retrained model (E4) to production.",
                    "Apply the same HTML stripping to the training corpus going forward to maintain train-serve consistency.",
                    "Add a feature distribution comparison job that alerts when training and serving feature distributions diverge significantly."]}
))

records.append(row("IIQ-0914", "price-forecasting-model",
    "ml_model_data_issue",
    {
        "service": "price-forecasting-model",
        "symptoms": "Price forecasts systematically 20% higher than actuals; downstream procurement over-ordered by $2M last quarter.",
        "recent_changes": "Switched training data source from warehouse prices (ex-tax) to invoice prices (inc-tax) six months ago.",
        "evidence": [
            {"id": "E1", "kind": "config", "text": "Training target changed from warehouse_price to invoice_price; average tax rate is 18%"},
            {"id": "E2", "kind": "metric", "text": "Model predictions align with invoice_price values; procurement system compares against warehouse_price"},
            {"id": "E3", "kind": "metric", "text": "Forecast vs actual delta: consistently +18-22%, matching the tax rate range"},
            {"id": "E4", "kind": "log",    "text": "No data pipeline errors; model RMSE on holdout invoice_price data is within spec"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The training target was changed to invoice prices (including 18% tax) while the downstream procurement system still compares predictions against warehouse prices (excluding tax). The model is technically accurate for invoice prices (E4), but the label mismatch between training target and evaluation context causes a systematic ~20% overestimation (E2, E3). This is a data labelling/target definition error, not a model quality issue.",
     "next_steps": ["Revert the training target to warehouse_price to match the downstream comparison context.",
                    "Or update the procurement system to compare against invoice prices consistently.",
                    "Document the price definition (ex-tax/inc-tax) in the model card and enforce it as a schema constraint on the training dataset."]}
))

records.append(row("IIQ-0915", "nlp-intent-classifier",
    "ml_model_data_issue",
    {
        "service": "nlp-intent-classifier",
        "symptoms": "Intent classification accuracy collapsed for non-English inputs; English accuracy unchanged.",
        "recent_changes": "Training dataset deduplication job removed 40% of training samples before the last retraining run.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "Deduplication removed duplicates by exact text match; non-English samples were over-represented in duplicates (less lexical diversity)"},
            {"id": "E2", "kind": "metric", "text": "Post-dedup language distribution: English 85% (was 60%); Spanish/French/German each < 3% (was 10-12%)"},
            {"id": "E3", "kind": "metric", "text": "Intent classification F1 for Spanish: 0.41 (was 0.88); English F1: 0.91 (unchanged)"},
            {"id": "E4", "kind": "log",    "text": "Validation set was not rebalanced after deduplication; imbalance undetected until production metrics reviewed"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The deduplication job used exact text matching, which disproportionately removed non-English samples because they had less lexical diversity (E1). This shifted the training distribution from a balanced multilingual dataset to one dominated by English (E2). The model became effectively English-only, with Spanish F1 dropping from 0.88 to 0.41 (E3). The validation set was not rebalanced so the degradation went undetected until production (E4).",
     "next_steps": ["Roll back to the pre-deduplication model version for non-English locales.",
                    "Rerun deduplication with per-language stratification to preserve language balance.",
                    "Add per-language F1 metrics to the model evaluation report as release gates."]}
))

records.append(row("IIQ-0916", "anomaly-detection-pipeline",
    "ml_model_data_issue",
    {
        "service": "anomaly-detection-pipeline",
        "symptoms": "False positive anomaly alerts increased 10×; on-call engineers overwhelmed with non-actionable pages.",
        "recent_changes": "Extended the training window from 30 days to 365 days to capture seasonal patterns.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "365-day training window includes a major infrastructure migration 8 months ago; that period shows anomalous metric patterns"},
            {"id": "E2", "kind": "metric", "text": "Model learned migration-era metric patterns as 'normal'; current stable patterns flagged as anomalies"},
            {"id": "E3", "kind": "metric", "text": "False positive rate: 2% before window extension; 23% after"},
            {"id": "E4", "kind": "log",    "text": "Alerts cluster around metric dimensions that changed behaviour during the migration window"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The 365-day training window included a major infrastructure migration period 8 months ago that produced genuinely anomalous metric patterns (E1). The model incorporated those patterns into its learned normal distribution (E2), so current stable post-migration metrics are flagged as anomalies (E3, E4). Extending the window introduced a data quality problem: historically anomalous data was included in the normality baseline.",
     "next_steps": ["Retrain using a 30-day recent window to restore the pre-migration baseline.",
                    "If seasonality coverage is needed, use a 365-day window but explicitly exclude the migration period using a date-range mask.",
                    "Implement a training data quality check that flags periods with statistically unusual metric variance."]}
))

records.append(row("IIQ-0917", "speech-to-text-service",
    "ml_model_data_issue",
    {
        "service": "speech-to-text-service",
        "symptoms": "Word error rate increased from 8% to 31% for call-centre audio; accuracy on clean audio unchanged.",
        "recent_changes": "Retrained model using a new crowd-sourced dataset to improve accent coverage.",
        "evidence": [
            {"id": "E1", "kind": "metric", "text": "Crowd-sourced dataset: recorded in quiet home environments; average SNR 35dB"},
            {"id": "E2", "kind": "metric", "text": "Call-centre audio: SNR 12dB; background noise, hold music, codec compression artifacts"},
            {"id": "E3", "kind": "metric", "text": "Previous training data included 40% telephony-channel audio; new dataset has < 1%"},
            {"id": "E4", "kind": "log",    "text": "Offline eval on telephony test set: WER 29% (new model) vs 7% (old model)"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "The new crowd-sourced dataset is high-quality clean audio (SNR 35dB) but contains almost no telephony-channel samples (E1, E3). Call-centre audio has significantly lower SNR and codec artifacts (E2) that the model no longer has training signal for. Offline evaluation confirms the regression: WER of 29% vs 7% on the telephony test set (E4). The dataset improved accent diversity but removed noise robustness.",
     "next_steps": ["Roll back to the previous model for call-centre audio while the fix is prepared.",
                    "Augment the training set by adding at least 30% telephony-channel audio (existing corpus or simulated noise).",
                    "Add a domain-stratified evaluation report (clean audio vs telephony) as a training pipeline gate."]}
))

records.append(row("IIQ-0918", "image-moderation-model",
    "ml_model_data_issue",
    {
        "service": "image-moderation-model",
        "symptoms": "Moderation false negative rate spiked on mobile-uploaded images; desktop uploads moderated correctly.",
        "recent_changes": "Training dataset pipeline updated to auto-rotate images based on EXIF orientation metadata.",
        "evidence": [
            {"id": "E1", "kind": "log",    "text": "EXIF auto-rotation applied during training preprocessing but not at inference time"},
            {"id": "E2", "kind": "metric", "text": "Mobile images: 60% have EXIF rotation metadata (portrait orientation); desktop images: < 5%"},
            {"id": "E3", "kind": "metric", "text": "False negative rate: mobile 34% (up from 4%); desktop 5% (unchanged)"},
            {"id": "E4", "kind": "log",    "text": "Applying EXIF rotation at inference time reduces mobile false negative rate to 3% in offline test"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "EXIF auto-rotation was added to training preprocessing but not to the inference serving pipeline (E1), creating a train-serve skew. Training images are correctly oriented; inference images are served in their raw orientation. Mobile images are predominantly portrait and have EXIF rotation metadata (E2), so the model receives rotated images it was not trained on, causing a 30-point spike in false negatives for mobile uploads (E3). Applying rotation at inference restores accuracy (E4).",
     "next_steps": ["Apply EXIF auto-rotation to the inference pipeline immediately.",
                    "Add a preprocessing parity check that asserts training and serving pipelines apply identical transforms.",
                    "Backfill moderation checks for mobile uploads from the past 7 days."]}
))

records.append(row("IIQ-0919", "user-lifetime-value-model",
    "ml_model_data_issue",
    {
        "service": "user-lifetime-value-model",
        "symptoms": "LTV predictions for new users are 3× higher than realised; marketing CAC targets consistently missed.",
        "recent_changes": "Training label changed from 90-day LTV to 365-day LTV to improve long-term planning accuracy.",
        "evidence": [
            {"id": "E1", "kind": "config", "text": "365-day LTV labels require users to have 365+ days of history; training set filtered to users older than 365 days"},
            {"id": "E2", "kind": "metric", "text": "Users who survive 365 days have 3× higher average LTV than the general population (survivorship bias)"},
            {"id": "E3", "kind": "metric", "text": "Model trained on survivors predicts high LTV for all new users regardless of acquisition channel"},
            {"id": "E4", "kind": "log",    "text": "Validation was performed on the same survivor-filtered dataset; inflated metrics passed the release gate"}
        ]
    },
    {"supporting_evidence_ids": ["E1", "E2", "E3", "E4"],
     "explanation": "Filtering the training set to users with 365+ days of history introduced survivorship bias (E1, E2): only the highest-value users remain in the training data. The model learned patterns from this unrepresentative subset and applies them to all new users (E3). Validation on the same filtered set produced inflated metrics that cleared the release gate (E4). The result is systematic LTV overestimation for new users who have not yet demonstrated survival.",
     "next_steps": ["Retrain using 90-day LTV labels on the full user population (including churned users).",
                    "If 365-day LTV is required, use a time-consistent split: train on users whose signup cohort is at least 365 days old, evaluated on the next cohort.",
                    "Separate the validation set by signup cohort to detect survivorship bias before release."]}
))

# ─────────────────────────────────────────────
# Write output
# ─────────────────────────────────────────────
import pandas as pd

df_new = pd.DataFrame(records)[COLS]

# Sanity checks
assert df_new["incident_id"].is_unique, "duplicate incident_id"
assert df_new["prompt"].is_unique, "duplicate prompt"
assert (df_new["n_evidence"] == df_new["prompt"].apply(
    lambda p: len(json.loads(p.split("\n")[3])["evidence"]))).all(), "n_evidence mismatch"

# Verify completion keys and consistency
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(out_path)), "..", "scripts"))
from taxonomy import CATEGORY as CAT
KEYS = {"root_cause","incident_category","confidence","supporting_evidence_ids","explanation","next_steps"}
for _, r in df_new.iterrows():
    inc = json.loads(r["prompt"].split("\n")[3])
    c = json.loads(r["completion"])
    ev_ids = [str(e["id"]) for e in inc["evidence"]]
    assert set(c) == KEYS, f"{r.incident_id}: wrong keys"
    assert c["root_cause"] == r["root_cause"], f"{r.incident_id}: root_cause mismatch"
    assert CAT[c["root_cause"]] == c["incident_category"], f"{r.incident_id}: category mismatch"
    assert set(c["supporting_evidence_ids"]) <= set(ev_ids), f"{r.incident_id}: cites unknown id"
    assert len(c["supporting_evidence_ids"]) > 0, f"{r.incident_id}: cites nothing"

os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
df_new.to_csv(out_path, index=False)
print(f"Written {len(df_new)} rows to {out_path}")
print(df_new["root_cause"].value_counts().to_string())
