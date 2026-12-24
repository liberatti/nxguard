
export interface ConfigLogging {
    mode: 'local' | 'elasticsearch' | string;
    type?: string;
    audit_log_parts?: string;
    index_url?: string;
    index_username?: string;
    index_password?: string;
    dashboard_url?: string;
    dashboard_username?: string;
    dashboard_password?: string;
    url?: string;
    username?: string;
    password?: string;
}

export interface ConfigPurge {
    enabled: boolean;
    purge_after: number;
}

export interface ConfigAuditSettings {
    retain_versions: number;
}

export interface ConfigIpxa {
    enabled?: boolean;
    url?: string;
    key?: string;
}

export interface ConfigIntegrations {
    logging_mode: string;
    elasticsearch: boolean;
    dashboards: boolean;
    ipxa: boolean;
    ai: boolean;
}

export type AiProvider = 'gemini' | 'groq' | 'openai';

export interface ConfigAi {
    provider?: AiProvider;
    api_key?: string;
    model?: string;
}

export interface IpxaStats {
    cache_size: number;
    feeds_bypass: number;
    feeds_reputation: number;
    geoip_entries: number;
    rbl_size: number;
}

export interface Config {
    _id: string;
    ca_certificate: string;
    ca_private: string;
    acme_directory_url: string;
    dns_resolver?: string;
    logging?: ConfigLogging;
    purge: ConfigPurge;
    audit?: ConfigAuditSettings;
    ipxa?: ConfigIpxa;
    ai?: ConfigAi;
    integrations?: ConfigIntegrations;
}
export interface EngineNode {
    _id: string;
    role: string;
    scn: string;
    status: string; // ACTIVE, ERROR
    last_check: string;
    version: string;
    net_recv: number;
    net_send: number;
}
export interface Health {
    nodes: EngineNode[];
}

export interface ConfigAuditHistoryItem {
    _id: number;
    scn: string;
    created_at: string;
    is_active: boolean;
    jcs_hash: string;
    counts: {
        services: number;
        upstreams: number;
        sensors: number;
        certificates: number;
    };
    deepdiff_summary?: DeepDiffSummary;
}

export interface DeepDiffChange {
    type: 'changed' | 'added' | 'removed';
    category: string;
    path: string;
    human_path: string;
    old_value?: any;
    new_value?: any;
}

export interface DeepDiffSummary {
    total: number;
    values_changed: number;
    items_added: number;
    items_removed: number;
    type_changes?: number;
}

export interface DeepDiffResult {
    available: boolean;
    raw: Record<string, any>;
    summary: DeepDiffSummary;
    changes: DeepDiffChange[];
}

export interface ConfigVersionDiff {
    target: {
        _id: number;
        scn: string;
        created_at: string;
        jcs_hash: string;
        raw_data: any;
    };
    base: {
        _id?: number;
        scn?: string;
        created_at?: string;
        jcs_hash?: string;
        raw_data?: any;
    };
    deepdiff?: DeepDiffResult;
}
