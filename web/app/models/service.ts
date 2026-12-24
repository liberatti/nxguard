import { StaticServer } from "./static";
import { Sensor } from "./sensor";
import { Upstream } from "./upstream";
import { Certificate } from "./certificate";
import { TlsProfile } from "./tls-profile";

export enum ProtocolType {
    HTTP = 'HTTP',
    HTTPS = 'HTTPS',
    FASTCGI = 'FASTCGI',
    AJP = 'AJP'
}

export enum RouteType {
    UPSTREAM = 'UPSTREAM',
    STATIC = 'STATIC',
    REDIRECT = 'REDIRECT'
}

export enum UpstreamType {
    BACKEND = 'BACKEND',
    STATIC = 'STATIC',
    FASTCGI = 'FASTCGI',
    AJP = 'AJP'
}

export enum SessionPersistenceType {
    NONE = 'NONE',
    COOKIE = 'COOKIE',
}

export interface TargetEntity {
    host: string;
    port: number;
    weight: number;
    healthy?: boolean;
}

export interface SessionPersistenceEntity {
    type: SessionPersistenceType;
    cookie_name: string;
    cookie_domain: string;
    cookie_path: string;
    cookie_expire: number;
}

export type HeaderDirection = 'RESPONSE' | 'REQUEST';

export interface Header {
    name: string;
    content: string;
    direction?: HeaderDirection;
}

export interface Bind {
    port: number;
    protocol: ProtocolType;
    ssl_upgrade: boolean;
    ssl_upgrade_port: number;
}

export interface Redirect {
    code: number;
    url: string;
}

export interface Route {
    _id?: string;
    service_id?: string | number;
    name: string;
    type: RouteType;
    upstream?: Upstream;
    static?: StaticServer;
    redirect?: Redirect;
    monitor_only: boolean;
    preserve_host?: boolean;
    upstream_host?: string | null;
    sensor: Sensor;
    paths: Array<string>;
    methods: Array<string>;
    allowed_methods?: Array<string> | string;
    allowed_content_type?: Array<string> | string;
    cache_methods: Array<string>;
}

export interface Service {
    _id?: string;
    name: string;
    bindings: Array<Bind>
    headers: Array<Header>;
    routes: Array<Route>;
    body_limit: number;
    timeout: number;
    buffer: number;
    compression_types: Array<string>;
    rate_limit_per_sec: number;
    sans: string[];
    tls_profile?: TlsProfile | null;
    certificate: Certificate;
    ssl_client_ca: string;
    ssl_client_auth: boolean;
}