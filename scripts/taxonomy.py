"""IncidentIQ root-cause taxonomy v1: deterministic mapping of free-text root_cause labels.
Rules are applied in order; first match wins. Unmatched labels raise so nothing is silently bucketed."""
import re

CATEGORY = {
    "insufficient_evidence": "abstain",
    "configuration_error": "configuration",
    "deployment_regression": "change_management",
    "dependency_version_incompatibility": "change_management",
    "software_bug": "application",
    "concurrency_race_condition": "application",
    "memory_exhaustion": "infrastructure",
    "disk_storage_exhaustion": "infrastructure",
    "storage_io_failure": "infrastructure",
    "capacity_resource_exhaustion": "infrastructure",
    "hardware_firmware_failure": "infrastructure",
    "database_performance": "data_store",
    "database_connection_exhaustion": "data_store",
    "data_migration_schema_error": "data_store",
    "cache_failure": "data_store",
    "network_connectivity": "network",
    "dns_error": "network",
    "certificate_tls_error": "network",
    "time_sync_error": "network",
    "auth_credential_error": "security",
    "security_policy_misconfiguration": "security",
    "third_party_dependency_failure": "external",
    "ml_model_data_issue": "ml_system",
}

LABELS = sorted(CATEGORY)
INSTRUCTION = (
    "Diagnose this incident. Return JSON with root_cause, incident_category, confidence, "
    "supporting_evidence_ids, explanation, next_steps. Use only cited evidence and abstain if inconclusive "
    "(root_cause \"insufficient_evidence\", confidence \"low\").\n"
    "Allowed root_cause values: " + ", ".join(LABELS) + ".\n"
    "Allowed incident_category values: " + ", ".join(sorted(set(CATEGORY.values()))) + "."
)

# Exact overrides for labels where keyword order would mis-route.
OVERRIDES = {
    "misconfigured_rate_limiting": "configuration_error",
    "storage_policy_misconfiguration": "configuration_error",
    "pipeline_misconfiguration": "configuration_error",
    "network_storage_misconfiguration": "network_connectivity",
    "blocking_io_on_main_thread": "software_bug",
    "blocking_command_execution": "software_bug",
    "thread_pan_id_conflict": "network_connectivity",
    "application_deadlock": "concurrency_race_condition",
    "certificate_expiration_and_performance_regression": "certificate_tls_error",
    "multiple_infrastructure_failures": "capacity_resource_exhaustion",
    "hardware_failure_and_misconfiguration": "hardware_firmware_failure",
    "data_corruption_during_multi_part_upload": "storage_io_failure",
    "missing_dependency": "dependency_version_incompatibility",
    "missing_system_dependency": "dependency_version_incompatibility",
    "missing_environment_variable": "configuration_error",
    "missing_key_expiration": "cache_failure",
    "missing_external_api_timeout": "third_party_dependency_failure",
    "message_queue_visibility_timeout_exceeded": "configuration_error",
    "client_timeout_mismatch": "configuration_error",
    "firewall_idle_timeout_mismatch": "network_connectivity",
    "performance_degradation": "capacity_resource_exhaustion",
    "kafka_consumer_group_coordinator_unavailability": "concurrency_race_condition",
    "consumer_application_error": "software_bug",
    "inefficient_regular_expression": "software_bug",
    "type_mismatch": "software_bug",
    "electromagnetic_interference": "hardware_firmware_failure",
    "hardware_interference": "hardware_firmware_failure",
}

RULES = [
    ("insufficient_evidence", r"insufficient_evidence"),
    ("ml_model_data_issue", r"model_|training_|attention|data_augmentation|amp_inference"),
    ("time_sync_error", r"clock|ntp|time_sync|timezone"),
    ("certificate_tls_error", r"cert|tls|ssl|\bacm\b"),
    ("security_policy_misconfiguration", r"spf|dkim|email_auth"),
    ("dns_error", r"dns"),
    ("auth_credential_error", r"credential|auth|oauth|saml|jwks|iam_|permission|access_control|key_rotation|key_sync|encryption_key"),
    ("security_policy_misconfiguration", r"security|waf|selinux|seccomp|csp|content_security|scanner|false_positive|anti_cheat|geo_ip|ip_reputation|signature|tpm|policy_enforcement|fips|cookie|encryption_config"),
    ("data_migration_schema_error", r"schema|migration|replication|data_inconsistency|data_state|sharding|index_corruption|index_mapping"),
    ("database_connection_exhaustion", r"connection_pool|connection_limit|connection_exhaustion"),
    ("cache_failure", r"cache|redis"),
    ("database_performance", r"database_"),
    ("concurrency_race_condition", r"race|concurren|distributed_lock|optimistic|idempot|retry|rebalance|coordination|partition_ordering|scheduling_conflict|deadlock|lock_contention|resource_contention"),
    ("database_performance", r"index|query|statistics|unbounded_result"),
    ("memory_exhaustion", r"memory|oom|out_of_memory|metaspace|leak"),
    ("disk_storage_exhaustion", r"disk_space|disk_exhaustion|inode|storage_capacity|storage_quota|disk_quota|storage_fragmentation"),
    ("storage_io_failure", r"disk_io|storage_io|storage_backend|filesystem|storage_driver|checkpoint"),
    ("third_party_dependency_failure", r"external|third_party|upstream|service_dependency|integration_failure|billing|cloud_storage_throttling"),
    ("capacity_resource_exhaustion", r"resource|capacity|quota|limit_exceeded|saturation|throttl|gas_limit|entropy|buffer_overflow|dhcp_pool|queue_saturation"),
    ("network_connectivity", r"network|firewall|mtu|pmtud|partition|routing|load_balancer|proxy|nginx|cdn|bandwidth|congestion|interference|wireless|icmp|ipv6|cross_region|origin|health_check|http_header|apn|web_server"),
    ("hardware_firmware_failure", r"hardware|firmware|driver|bios|battery|thermal|cooling|sensor|power_management|usb|electromagnetic|display|bootloader|calibration|kernel_module|wear_leveling"),
    ("deployment_regression", r"regression|deployment|rollout|defective_change|change_induced|software_change|operating_system_update|container_image"),
    ("configuration_error", r"config|misconfig|setting|environment|timeout|policy|validator"),
    ("dependency_version_incompatibility", r"dependency|version|incompatib|compatib|protocol|codec|deprecated|backward|interface|mismatch"),
    ("software_bug", r"bug|defect|logic|code|loop|floating|type_mismatch|decoding|algorithm|regex|encoding|pipeline|preprocess|invalid|missing|compression|parser|shader|numerical|checksum"),
]


def slug(label: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", label.strip().lower())
    return s.strip("_")


def map_label(label: str) -> tuple[str, str]:
    s = slug(label)
    if s in OVERRIDES:
        return OVERRIDES[s], "override"
    for canon, pat in RULES:
        if re.search(pat, s):
            return canon, pat
    raise KeyError(f"unmapped root_cause: {label!r}")
