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
    ipxa?: string;
    score: number;
    audit?: TransactionAudit;
}
