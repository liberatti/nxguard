import {Upstream} from "./upstream";
import {Service} from "./service";
import {Sensor} from "./sensor";

export interface TransactionSecMatch {
    unique_id: string;
    server_id: string;
    match: string;
    rule_code: string;
    ruleId?: string;
    message?: string;
    reference?: string;
    data: string;
    severity: string;
    file?: string;
    lineNumber?: string;
    tags?: string[];
    ver?: string;
    rev?: string;
    maturity?: string;
    accuracy?: string;
}

export interface TransactionProducer {
    name: string;
    connector: string;
    mode: string;
}

/** use */
export interface TransactionUserAgent {
    family: string;
    major: number;
    minor: number;
}

export interface TransactionFilter {
    start: Date;
    end: Date;
    filters?: Array<string>;
}

export interface TransactionTpmStat {
    logtime: string;
    count: number;
    bytes_in?: number;
    bytes_out?: number;
    actions?: Record<string, number>;
}

export interface TransactionHeader {
    name: string;
    content: string;
}

export interface TransactionHttp {
    request: TransactionRequest;
    response: TransactionResponse;
    version: string;
    duration: number;
    request_line: string;
}

export interface TransactionUploadedFile {
    name?: string;
    size?: number;
    filename?: string;
    [key: string]: any;
}

export interface TransactionAudit {
    engine?: string;
    connector?: string;
    mode?: string;
    components?: string[];
    rulesets?: string[];
    messages?: TransactionSecMatch[] | any[];
    stopwatch?: Record<string, number>;
    is_interrupted?: boolean;
    matched_rules?: any[];
    error_messages?: any[];
    handler?: string;
    server?: string;
    files?: Array<TransactionUploadedFile>;
}

export interface TransactionRequest {
    method: string;
    uri: string;
    headers: Array<TransactionHeader>;
    bytes: number;
    body?: string;
    files?: Array<TransactionUploadedFile>;
}

export interface TransactionResponse {
    status_code: number;
    headers: Array<TransactionHeader>;
    bytes: number;
    body?: string;
}

export interface TransactionDestination {
    ip: string;
    port?: number;
    host?: string;
}

export interface TransactionSource {
    ip: string;
    port: number;
    geo: TransactionGeo;
}

export interface TransactionGeo {
    addr: string;
    ans_number: string;
    country: string;
    organization: string;
    range_end: string;
    range_start: string;
    ip: string;
}

export interface TransactionReputation {
    score?: number;
    action?: string;
    trusted?: boolean;
    feed?: string;
    feeds?: string[];
    reasons?: string[];
}

export interface TransactionLog {
    _id: string;
    action: string;
    blocked_by?: string;
    logtime: Date;
    route_name: string;
    unique_id: string;
    server_id: string;
    http: TransactionHttp;
    destination: TransactionDestination;
    source: TransactionSource;
    user_agent: TransactionUserAgent;
    service: Service;
    upstream: Upstream | any;
    sensor: Sensor | any;
    isExpanded: boolean;
    limit_req_status: string;
    geoip_status: string;
    rbl_status: string;
    reputation?: TransactionReputation;
    mtls?: { enabled?: boolean; verified?: boolean };
    geoip?: { action?: string; country_code?: string };
    rate_limit?: { action?: string };
    ipxa?: string;
    score: number;
    audit?: TransactionAudit;
}

export type SecurityInsightsTimeRange = '15m' | '1h' | '24h' | '7d' | 'custom';
export type SecurityInsightsDecision = 'all' | 'blocked' | 'allowed';

export interface SecurityInsightsFilter {
    start: Date;
    end: Date;
    service?: string;
    route_name?: string;
    sensor?: string;
    audit_mode?: string;
    decision?: SecurityInsightsDecision;
}

export interface InsightBucket {
    key: string;
    count: number;
    blocked?: number;
}

export interface InsightTimelinePoint {
    bucket: string;
    allowed: number;
    blocked: number;
    warn: number;
    unknown: number;
    total: number;
    bytes_in?: number | null;
    bytes_out?: number | null;
}

export interface InsightRuleItem {
    rule_code: string;
    message: string;
    severity: string;
    count: number;
}

export interface ModsecModeSignal {
    mode: string;
    event_count: number;
    message_count: number;
}

export interface InsightCategoryItem {
    category_id: string;
    category_name: string;
    phase: number | null;
    provider: string;
    occurrences: number;
    unique_transactions: number;
    top_rules?: InsightRuleItem[];
}

export interface InsightSourceItem {
    source_ip: string;
    country: string;
    total_count: number;
    blocked_count: number;
    max_score: number | null;
    reputation_score: number | null;
    reputation_reasons: string[];
    reputation_known: boolean;
}

export interface ServiceRouteLatencyItem {
    service: string;
    route: string;
    event_count: number;
    avg_response_bytes: number | null;
    p95_non_upstream_ms: number | null;
}

export interface SilentSignalRouteItem {
    service: string;
    route: string;
    uri: string;
    audit_mode: string;
    max_score: number;
    rules: string[];
    count: number;
}

export interface SilentSignalGroup {
    service: string;
    max_score: number;
    total_count: number;
    route_count: number;
    routes: SilentSignalRouteItem[];
}

export interface DetectionOnlyRouteItem {
    route_id: number;
    route: string;
    type: string;
    paths: string[];
    sensor_id: number;
    sensor: string;
}

export interface DetectionOnlyServiceGroup {
    service_id: number;
    service: string;
    active: boolean;
    sensors: string[];
    route_count: number;
    routes: DetectionOnlyRouteItem[];
}

export interface SecurityInsightsResponse {
    total_events: number;
    known_decisions: number;
    granularity: 'minute' | 'hour' | 'day';
    ipxa_cache: {
        cached: number;
        present: number;
        hit_rate: number | null;
    };
    layer_signals: {
        reputation_blocks: number;
        reputation_present: number;
        geoip_blocks: number;
        geoip_present: number;
        rate_limit_blocks: number;
        rate_limit_present: number;
        mtls_failures: number;
        mtls_present: number;
        modsec_messages_by_mode: ModsecModeSignal[];
    };
    decisions: InsightBucket[];
    timeline: InsightTimelinePoint[];
    top_services: InsightBucket[];
    top_routes: InsightBucket[];
    top_sensors: InsightBucket[];
    audit_modes: InsightBucket[];
    blocked_by: InsightBucket[];
    top_rules: InsightRuleItem[];
    inspection_categories: InsightCategoryItem[];
    top_sources: InsightSourceItem[];
    service_route_latency: ServiceRouteLatencyItem[];
    silent_signals: SilentSignalGroup[];
    detection_only_routes?: DetectionOnlyServiceGroup[];
    http_methods: InsightBucket[];
    status_codes: InsightBucket[];
    geo_countries: InsightBucket[];
    reputation_actions: InsightBucket[];
    ipxa_statuses: InsightBucket[];
    rate_limit_actions: InsightBucket[];
    mtls_statuses: InsightBucket[];
    metrics: {
        avg_score: number | null;
        max_score: number | null;
        avg_duration_ms: number | null;
        estimated_non_upstream_latency_ms: number | null;
        bytes_in: number | null;
        bytes_out: number | null;
    };
    filter_options: {
        services: string[];
        routes: string[];
        sensors: string[];
        audit_modes: string[];
    };
}
