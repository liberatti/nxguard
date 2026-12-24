import { Component, Inject, signal } from '@angular/core';
import { finalize } from 'rxjs';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import {
    MAT_DIALOG_DATA,
    MatDialogActions,
    MatDialogContent,
    MatDialogRef,
} from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatTabsModule } from '@angular/material/tabs';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { Clipboard, ClipboardModule } from '@angular/cdk/clipboard';
import { HighlightModule } from 'ngx-highlightjs';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { TransactionLog } from 'app/models/transaction';
import {
    AiService,
    TransactionAnalyzeMode,
    TransactionAnalyzeResult,
    TransactionSecRuleSuggestion,
} from 'app/services/ai.service';

export interface MatchedRuleSummary {
    ruleId: string;
    message: string;
    severity: string;
    data: string;
    match: string;
    file: string;
    lineNumber: string;
    tags: string[];
    ver: string;
    rev: string;
    maturity: string;
    accuracy: string;
    reference: string;
}

@Component({
    selector: 'app-threat-detection-details-dialog',
    templateUrl: './threat-detection-details-dialog.component.html',
    styleUrl: './threat-detection-details-dialog.component.css',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        MatFormFieldModule,
        MatInputModule,
        MatCardModule,
        MatButtonModule,
        MatDialogContent,
        MatDialogActions,
        MatTabsModule,
        MatIconModule,
        MatTooltipModule,
        MatProgressSpinnerModule,
        MatSnackBarModule,
        ClipboardModule,
        HighlightModule,
        TranslatePipe,
    ],
})
export class ThreatDetectionDetailsDialogComponent {
    copied = false;
    readonly copiedSuggestionIndex = signal<number | null>(null);
    readonly selectedTabIndex = signal<number>(0);
    readonly aiLoading = signal<boolean>(false);
    readonly activeAiMode = signal<TransactionAnalyzeMode | null>(null);
    readonly aiResult = signal<TransactionAnalyzeResult | null>(null);
    readonly aiErrorKey = signal<string | null>(null);
    complementaryPrompt = '';

    private static readonly SEVERITY_LABELS: Record<string, string> = {
        '0': 'EMERGENCY', '1': 'ALERT', '2': 'CRITICAL', '3': 'ERROR',
        '4': 'WARNING', '5': 'NOTICE', '6': 'INFO', '7': 'DEBUG',
    };

    constructor(
        @Inject(MAT_DIALOG_DATA) public data: TransactionLog,
        public dialogRef: MatDialogRef<ThreatDetectionDetailsDialogComponent>,
        private clipboard: Clipboard,
        private snackBar: MatSnackBar,
        private aiService: AiService,
        private translate: TranslateService
    ) {}

    get sanitizedPayload(): TransactionLog {
        if (!this.data) return {} as TransactionLog;
        const copy = JSON.parse(JSON.stringify(this.data));
        if (copy.http?.request?.headers && Array.isArray(copy.http.request.headers)) {
            copy.http.request.headers = copy.http.request.headers.map((h: any) => {
                const { certificate, ...rest } = h;
                return rest;
            });
        }
        if (copy.http?.response?.headers && Array.isArray(copy.http.response.headers)) {
            copy.http.response.headers = copy.http.response.headers.map((h: any) => {
                const { certificate, ...rest } = h;
                return rest;
            });
        }
        return copy;
    }

    get matchedRules(): MatchedRuleSummary[] {
        const messages = this.data?.audit?.messages;
        if (!Array.isArray(messages)) return [];
        return messages.map((m: any) => {
            const rawSeverity = String(m?.severity ?? '').trim();
            return {
                ruleId: String(m?.ruleId || m?.rule_code || '-'),
                message: String(m?.message || m?.text || m?.match || ''),
                severity: ThreatDetectionDetailsDialogComponent.SEVERITY_LABELS[rawSeverity] || rawSeverity.toUpperCase(),
                data: String(m?.data || ''),
                match: String(m?.match || ''),
                file: String(m?.file || ''),
                lineNumber: String(m?.lineNumber || ''),
                tags: Array.isArray(m?.tags) ? m.tags : [],
                ver: String(m?.ver || ''),
                rev: String(m?.rev || ''),
                maturity: String(m?.maturity || ''),
                accuracy: String(m?.accuracy || ''),
                reference: String(m?.reference || ''),
            };
        });
    }

    get requestHeaders(): { name: string; value: string }[] {
        const headers = this.data?.http?.request?.headers;
        if (!Array.isArray(headers)) return [];
        return headers.map((h: any) => ({
            name: String(h?.name || ''),
            value: String(h?.content ?? h?.value ?? ''),
        }));
    }

    get responseHeaders(): { name: string; value: string }[] {
        const headers = this.data?.http?.response?.headers;
        if (!Array.isArray(headers)) return [];
        return headers.map((h: any) => ({
            name: String(h?.name || ''),
            value: String(h?.content ?? h?.value ?? ''),
        }));
    }

    get requestBody(): string {
        const body = this.data?.http?.request?.body;
        if (body === undefined || body === null || body === '') return '';
        return typeof body === 'string' ? body : JSON.stringify(body, null, 2);
    }

    get responseBody(): string {
        const body = this.data?.http?.response?.body;
        if (body === undefined || body === null || body === '') return '';
        return typeof body === 'string' ? body : JSON.stringify(body, null, 2);
    }

    get uploadedFiles(): any[] {
        const files = this.data?.http?.request?.files || this.data?.audit?.files;
        return Array.isArray(files) ? files : [];
    }

    get stopwatchEntries(): { key: string; value: any }[] {
        const sw = this.data?.audit?.stopwatch;
        if (!sw || typeof sw !== 'object') return [];
        return Object.entries(sw).map(([key, value]) => ({ key, value }));
    }

    get hasAuditMetadata(): boolean {
        const a = this.data?.audit;
        return !!(
            a?.engine ||
            a?.connector ||
            a?.mode ||
            (Array.isArray(a?.components) && a.components.length > 0) ||
            this.stopwatchEntries.length > 0
        );
    }

    get hasHttpDetails(): boolean {
        return !!(
            this.requestHeaders.length > 0 ||
            this.requestBody ||
            this.uploadedFiles.length > 0 ||
            this.responseHeaders.length > 0 ||
            this.responseBody
        );
    }

    get isBlockedTransaction(): boolean {
        const action = (this.data?.action || '').toLowerCase();
        const blockedBy = (this.data?.blocked_by || '').toLowerCase();
        return ['deny', 'block', 'blocked'].includes(action) || (!!blockedBy && blockedBy !== 'none');
    }

    get blockReasonKey(): string | null {
        if (!this.isBlockedTransaction) {
            return null;
        }
        if (this.matchedRules.length > 0) {
            return 'TRANSACTION.OVERVIEW.REASON_WAF_RULES';
        }
        if (this.data?.mtls?.enabled && this.data?.mtls?.verified === false) {
            return 'TRANSACTION.OVERVIEW.REASON_MTLS';
        }
        if (this.data?.geoip?.action === 'blocked') {
            return 'TRANSACTION.OVERVIEW.REASON_GEOIP';
        }
        if (this.data?.rate_limit?.action === 'blocked' || this.data?.http?.response?.status_code === 429) {
            return 'TRANSACTION.OVERVIEW.REASON_RATE_LIMIT';
        }
        if (this.data?.reputation?.action === 'blocked') {
            return 'TRANSACTION.OVERVIEW.REASON_REPUTATION';
        }
        const blockedBy = (this.data?.blocked_by || '').toLowerCase();
        if (blockedBy === 'sensor') {
            return 'TRANSACTION.OVERVIEW.REASON_SENSOR';
        }
        if (blockedBy === 'upstream') {
            return 'TRANSACTION.OVERVIEW.REASON_UPSTREAM';
        }
        return 'TRANSACTION.OVERVIEW.REASON_WAF_OR_ACCESS';
    }

    get mtlsStatusKey(): string | null {
        if (!this.data?.mtls?.enabled) {
            return null;
        }
        return this.data.mtls.verified
            ? 'TRANSACTION.OVERVIEW.MTLS_VERIFIED'
            : 'TRANSACTION.OVERVIEW.MTLS_FAILED';
    }

    get jsonData(): string {
        return JSON.stringify(this.sanitizedPayload, null, 4);
    }

    get aiSuggestions(): TransactionSecRuleSuggestion[] {
        const res = this.aiResult();
        if (!res) return [];
        if (Array.isArray(res.suggestions) && res.suggestions.length > 0) {
            return res.suggestions;
        }
        if (res.secrule) {
            return [{ variant: 'specific', title: '', description: '', secrule: res.secrule }];
        }
        return [];
    }

    analyzeWithAi(
        mode: TransactionAnalyzeMode,
        customPrompt?: string,
        previousSecrule?: string | null
    ): void {
        if (this.aiLoading()) return;
        this.selectedTabIndex.set(1);
        this.aiLoading.set(true);
        this.activeAiMode.set(mode);
        this.aiErrorKey.set(null);
        this.aiResult.set(null);
        if (!customPrompt) {
            this.complementaryPrompt = '';
        }

        const lang = this.translate.getCurrentLang() || this.translate.getFallbackLang() || 'en_US';
        this.aiService.analyzeTransaction(
            this.sanitizedPayload,
            mode,
            lang,
            customPrompt,
            previousSecrule
        ).pipe(
            finalize(() => this.aiLoading.set(false))
        ).subscribe({
            next: (res: TransactionAnalyzeResult) => {
                this.aiResult.set(res);
            },
            error: (err: any) => {
                const apiMsg = err?.error?.message;
                if (apiMsg === 'AI_NOT_CONFIGURED' || err?.status === 503) {
                    this.aiErrorKey.set('TRANSACTION.AI.NOT_CONFIGURED');
                } else {
                    this.aiErrorKey.set('TRANSACTION.AI.ERROR');
                }
            }
        });
    }

    regenerateWithPrompt(): void {
        const mode = this.activeAiMode();
        const prompt = this.complementaryPrompt.trim();
        if (!mode || mode === 'explain' || !prompt || this.aiLoading()) {
            return;
        }
        const prev = this.aiSuggestions.map(s => s.secrule).filter(Boolean).join('\n\n')
            || this.aiResult()?.secrule
            || null;
        this.analyzeWithAi(mode, prompt, prev);
    }

    copyToClipboard(): void {
        this.clipboard.copy(this.jsonData);
        this.copied = true;
        this.snackBar.open(this.translate.instant('TRANSACTION.COPIED'), 'OK', {
            duration: 2500,
            horizontalPosition: 'center',
            verticalPosition: 'bottom',
        });
        setTimeout(() => {
            this.copied = false;
        }, 2000);
    }

    copySecRule(secrule: string, index: number): void {
        if (!secrule) return;
        this.clipboard.copy(secrule);
        this.copiedSuggestionIndex.set(index);
        this.snackBar.open(this.translate.instant('TRANSACTION.AI.SECRULE_COPIED'), 'OK', {
            duration: 2500,
            horizontalPosition: 'center',
            verticalPosition: 'bottom',
        });
        setTimeout(() => {
            if (this.copiedSuggestionIndex() === index) {
                this.copiedSuggestionIndex.set(null);
            }
        }, 2000);
    }

    onDismiss(): void {
        this.dialogRef.close(false);
    }
}
