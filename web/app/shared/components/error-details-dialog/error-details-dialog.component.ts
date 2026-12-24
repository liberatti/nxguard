import { Component, Inject, OnDestroy, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { Clipboard } from '@angular/cdk/clipboard';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe } from '@ngx-translate/core';
import { APIErrorResponse } from 'app/models/shared';

export type ErrorKind = 'security' | 'validation' | 'generic';

export interface FieldError {
    field: string;
    messages: string[];
}

export interface SecurityBlockInfo {
    blockedBy: string;
    requestId: string;
    status: number | string;
    message: string;
}

@Component({
    selector: 'app-error-details-dialog',
    standalone: true,
    imports: [
        CommonModule,
        MatDialogModule,
        MatButtonModule,
        MatIconModule,
        MatExpansionModule,
        MatTooltipModule,
        TranslatePipe
    ],
    templateUrl: './error-details-dialog.component.html',
    styleUrl: './error-details-dialog.component.css'
})
export class ErrorDetailsDialogComponent implements OnInit, OnDestroy {
    errorKind: ErrorKind = 'generic';
    fieldErrors: FieldError[] = [];
    securityBlock: SecurityBlockInfo | null = null;
    genericDetail: string | null = null;
    copiedRequestId = false;
    copiedJson = false;

    private copyIdTimer: ReturnType<typeof setTimeout> | null = null;
    private copyJsonTimer: ReturnType<typeof setTimeout> | null = null;

    constructor(
        public dialogRef: MatDialogRef<ErrorDetailsDialogComponent>,
        @Inject(MAT_DIALOG_DATA) public data: APIErrorResponse,
        private clipboard: Clipboard,
        private router: Router
    ) {}

    ngOnInit(): void {
        this.classifyError();
    }

    ngOnDestroy(): void {
        if (this.copyIdTimer) {
            clearTimeout(this.copyIdTimer);
        }
        if (this.copyJsonTimer) {
            clearTimeout(this.copyJsonTimer);
        }
    }

    get headerIcon(): string {
        if (this.errorKind === 'security') {
            return 'shield';
        }
        if (this.errorKind === 'validation') {
            return 'rule';
        }
        return 'error_outline';
    }

    get titleKey(): string {
        if (this.errorKind === 'security') {
            return 'ERROR_DIALOG.TITLE_BLOCKED';
        }
        if (this.errorKind === 'validation') {
            return 'ERROR_DIALOG.TITLE_VALIDATION';
        }
        const code = Number(this.data?.code || 0);
        if (code === 403) {
            return 'ERROR_DIALOG.TITLE_FORBIDDEN';
        }
        if (code === 404) {
            return 'ERROR_DIALOG.TITLE_NOT_FOUND';
        }
        if (code >= 500) {
            return 'ERROR_DIALOG.TITLE_SERVER';
        }
        return 'ERROR_DIALOG.TITLE_REQUEST';
    }

    get subtitleKey(): string {
        if (this.errorKind === 'security') {
            return 'ERROR_DIALOG.SUBTITLE_SECURITY';
        }
        if (this.errorKind === 'validation') {
            return 'ERROR_DIALOG.SUBTITLE_VALIDATION';
        }
        return 'ERROR_DIALOG.SUBTITLE_GENERIC';
    }

    get blockedByDescriptionKey(): string {
        const source = (this.securityBlock?.blockedBy || '').toLowerCase();
        if (source === 'waf') {
            return 'ERROR_DIALOG.DESC_BLOCKED_WAF';
        }
        if (source === 'sensor') {
            return 'ERROR_DIALOG.DESC_BLOCKED_SENSOR';
        }
        if (source === 'upstream') {
            return 'ERROR_DIALOG.DESC_BLOCKED_UPSTREAM';
        }
        return 'ERROR_DIALOG.DESC_BLOCKED_GENERIC';
    }

    get genericDescriptionKey(): string {
        const code = Number(this.data?.code || 0);
        if (code === 403) {
            return 'ERROR_DIALOG.DESC_FORBIDDEN';
        }
        if (code === 404) {
            return 'ERROR_DIALOG.DESC_NOT_FOUND';
        }
        if (code >= 500) {
            return 'ERROR_DIALOG.DESC_SERVER';
        }
        return 'ERROR_DIALOG.DESC_GENERIC';
    }

    get blockedByLabel(): string {
        const raw = (this.securityBlock?.blockedBy || '').trim();
        if (!raw) {
            return 'GATEWAY';
        }
        return raw.toUpperCase();
    }

    get statusCodeLabel(): string {
        const code = this.securityBlock?.status ?? this.data?.code;
        return code !== undefined && code !== null && String(code) !== '' ? String(code) : 'ERR';
    }

    get rawJson(): string {
        return JSON.stringify(this.data, null, 2);
    }

    get shouldExpandRawJson(): boolean {
        return this.errorKind === 'generic' && !this.genericDetail && Boolean(this.data?.details);
    }

    copyRequestId(): void {
        const reqId = this.securityBlock?.requestId;
        if (!reqId) {
            return;
        }
        this.clipboard.copy(reqId);
        this.copiedRequestId = true;
        if (this.copyIdTimer) {
            clearTimeout(this.copyIdTimer);
        }
        this.copyIdTimer = setTimeout(() => {
            this.copiedRequestId = false;
        }, 2000);
    }

    copyJson(): void {
        this.clipboard.copy(this.rawJson);
        this.copiedJson = true;
        if (this.copyJsonTimer) {
            clearTimeout(this.copyJsonTimer);
        }
        this.copyJsonTimer = setTimeout(() => {
            this.copiedJson = false;
        }, 2000);
    }

    inspectInLogs(): void {
        const reqId = this.securityBlock?.requestId;
        if (!reqId) {
            return;
        }
        this.dialogRef.close();
        this.router.navigate(['/threat-detection'], {
            state: {
                prefillInsights: {
                    filters: [{ unique_id: reqId }]
                }
            }
        });
    }

    onClose(): void {
        this.dialogRef.close();
    }

    private classifyError(): void {
        const details = this.data?.details;
        const code = Number(this.data?.code || 0);

        if (this.isSecurityBlock(details, code)) {
            const obj = details as Record<string, any>;
            this.errorKind = 'security';
            this.securityBlock = {
                blockedBy: typeof obj['blocked_by'] === 'string' ? obj['blocked_by'] : '',
                requestId: obj['request_id'] ? String(obj['request_id']) : '',
                status: obj['status'] ?? (code || ''),
                message: typeof obj['message'] === 'string'
                    ? obj['message']
                    : (this.data?.message || '')
            };
            this.fieldErrors = [];
            return;
        }

        if (details && typeof details === 'object' && !Array.isArray(details)) {
            const obj = details as Record<string, any>;
            const hasFieldStructure = Object.values(obj).some(
                v => Array.isArray(v) || (typeof v === 'object' && v !== null)
            );
            if (hasFieldStructure || code === 400 || code === 422) {
                const parsed = this.parseValidationErrors(obj);
                if (parsed.length > 0) {
                    this.errorKind = 'validation';
                    this.fieldErrors = parsed;
                    return;
                }
            }
            const fallbackMsg = typeof obj['message'] === 'string'
                ? obj['message']
                : (typeof obj['error'] === 'string' ? obj['error'] : null);
            this.errorKind = 'generic';
            this.genericDetail = this.isDistinctDetail(fallbackMsg) ? fallbackMsg : null;
            return;
        }

        if (typeof details === 'string' && details.trim()) {
            this.errorKind = 'generic';
            this.genericDetail = this.isDistinctDetail(details.trim()) ? details.trim() : null;
            return;
        }

        this.errorKind = 'generic';
        this.genericDetail = null;
    }

    private isSecurityBlock(details: any, code: number): boolean {
        if (!details || typeof details !== 'object' || Array.isArray(details)) {
            return false;
        }
        const blockedBy = details['blocked_by'];
        if (typeof blockedBy === 'string' && blockedBy.trim().length > 0) {
            return true;
        }
        const status = Number(details['status'] ?? code);
        return Boolean(details['request_id']) && (status === 403 || status === 429);
    }

    private isDistinctDetail(candidate: string | null): boolean {
        if (!candidate) {
            return false;
        }
        const normalized = candidate.trim().toLowerCase();
        const headerMsg = (this.data?.message || '').trim().toLowerCase();
        return normalized.length > 0 && normalized !== headerMsg;
    }

    private parseValidationErrors(details: any, prefix = ''): FieldError[] {
        let result: FieldError[] = [];
        if (!details) return result;

        if (typeof details === 'string') {
            result.push({ field: prefix || 'error', messages: [details] });
            return result;
        }

        if (Array.isArray(details)) {
            result.push({ field: prefix || 'general', messages: details.map(d => String(d)) });
            return result;
        }

        if (typeof details === 'object' && details !== null) {
            for (const key of Object.keys(details)) {
                const val = details[key];
                const currentPath = prefix ? `${prefix}.${key}` : key;

                if (Array.isArray(val)) {
                    result.push({ field: currentPath, messages: val.map(m => String(m)) });
                } else if (typeof val === 'object' && val !== null) {
                    result = result.concat(this.parseValidationErrors(val, currentPath));
                } else if (val !== undefined && val !== null && val !== '') {
                    result.push({ field: currentPath, messages: [String(val)] });
                }
            }
        }
        return result;
    }
}
