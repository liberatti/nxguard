export type TlsSecurityLevel = 'modern' | 'strict' | 'recommended' | 'compatible' | 'legacy';

export type TlsCipherStrength = 'strong' | 'compatible' | 'weak';

export interface TlsProtocolInfo {
    name: string;
    label: string;
    strength: TlsCipherStrength;
    deprecated: boolean;
}

export interface TlsCipherInfo {
    openssl_name: string;
    iana_name: string;
    kex: string;
    auth: string;
    encryption: string;
    mac: string;
    min_tls: string;
    strength: TlsCipherStrength;
}

export interface Tls13CipherInfo {
    name: string;
    encryption: string;
    mac: string;
    strength: TlsCipherStrength;
}

export interface TlsCurveInfo {
    name: string;
    bits: number;
    strength: TlsCipherStrength;
}

export interface TlsCatalog {
    protocols: TlsProtocolInfo[];
    ciphers: TlsCipherInfo[];
    tls13_ciphersuites: Tls13CipherInfo[];
    ecdh_curves: TlsCurveInfo[];
    session_timeouts: string[];
}

export interface TlsProfile {
    _id?: number | string;
    name: string;
    description?: string;
    security_level?: TlsSecurityLevel;
    protocols: string[];
    ciphers: string[];
    tls13_ciphersuites: string[];
    ecdh_curves: string[];
    prefer_server_ciphers: boolean;
    session_tickets: boolean;
    session_timeout: string;
    ocsp_stapling: boolean;
    builtin?: boolean;
    is_default?: boolean;
    has_weak_ciphers?: boolean;
    in_use?: number;
}
