
export enum CertificateProviderType {
    MANAGED = 'MANAGED',
    EXTERNAL = 'EXTERNAL',
    SELF = 'SELF'
}

export interface CertificateMetadata {
    subject?: string;
    issuer?: string;
    issuer_cn?: string | null;
    serial_number?: string;
    fingerprint_sha256?: string;
    signature_algorithm?: string;
    key_type?: string;
    key_size?: number | null;
    version?: string;
    is_ca?: boolean;
}

export interface Certificate {
    _id: string;
    name: string;
    chain: string;
    certificate: string;
    private_key: string;
    ssl_client_ca: string;
    provider: CertificateProviderType;
    status?: string;
    subjects?: string[];
    not_before: Date;
    not_after: Date;
    force_renew: boolean;
    in_use?: number;
    metadata?: CertificateMetadata | null;
}