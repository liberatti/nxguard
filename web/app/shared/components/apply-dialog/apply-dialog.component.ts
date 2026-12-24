import { Clipboard, ClipboardModule } from '@angular/cdk/clipboard';
import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, Inject, OnInit, Optional } from '@angular/core';
import { Router } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatListModule } from '@angular/material/list';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { AiService, ApplyErrorExplainResult } from 'app/services/ai.service';
import { ConfigService } from 'app/services/config.service';

export interface ChangeItem {
    _id?: number;
    name: string;
}

@Component({
    selector: 'app-apply-dialog',
    templateUrl: './apply-dialog.component.html',
    styleUrl: './apply-dialog.component.css',
    standalone: true,
    imports: [
        CommonModule,
        ClipboardModule,
        MatCardModule,
        MatButtonModule,
        MatDialogModule,
        MatChipsModule,
        MatIconModule,
        MatListModule,
        MatProgressBarModule,
        MatProgressSpinnerModule,
        MatTooltipModule,
        TranslatePipe
    ],
})
export class ApplyDialogComponent implements OnInit {
    changes: ChangeItem[] = [];
    loadingChanges: boolean = true;
    applying: boolean = false;
    applied: boolean = false;
    success: boolean = false;
    error: string = '';
    errorSummary: string = '';
    errorLines: string[] = [];
    copiedError: boolean = false;
    explainingError: boolean = false;
    errorExplanation: string = '';
    explainErrorMsg: string = '';
    errorTargetRoute: string | null = null;
    errorTargetLabel: string | null = null;

    constructor(
        public dialogRef: MatDialogRef<ApplyDialogComponent>,
        private configService: ConfigService,
        private aiService: AiService,
        private translate: TranslateService,
        private router: Router,
        private clipboard: Clipboard,
        private cdr: ChangeDetectorRef,
        @Optional() @Inject(MAT_DIALOG_DATA) public data: any
    ) {
        if (data?.changes && Array.isArray(data.changes) && data.changes.length > 0) {
            this.changes = data.changes.map((c: any) => (typeof c === 'string' ? { name: c } : c));
            this.loadingChanges = false;
        }
    }

    ngOnInit(): void {
        this.loadChanges();
    }

    loadChanges(): void {
        if (this.changes.length === 0) {
            this.loadingChanges = true;
        }
        this.configService.getChanges().subscribe({
            next: (res) => {
                if (res && res.data && Array.isArray(res.data)) {
                    this.changes = res.data;
                } else if (Array.isArray(res)) {
                    this.changes = res.map((c: any) => (typeof c === 'string' ? { name: c } : c));
                } else if (res && Array.isArray(res.changes)) {
                    this.changes = res.changes.map((c: any) => (typeof c === 'string' ? { name: c } : c));
                }
                this.loadingChanges = false;
                this.cdr.detectChanges();
            },
            error: () => {
                this.configService.healthCheck().subscribe({
                    next: (data) => {
                        if (data && data.apply_pendding && Array.isArray(data.apply_pendding)) {
                            this.changes = data.apply_pendding.map((name: string) => ({ name }));
                        }
                        this.loadingChanges = false;
                        this.cdr.detectChanges();
                    },
                    error: () => {
                        this.loadingChanges = false;
                        this.cdr.detectChanges();
                    }
                });
            }
        });
    }

    onApply(): void {
        this.applying = true;
        this.applied = false;
        this.success = false;
        this.error = '';
        this.errorSummary = '';
        this.errorLines = [];
        this.copiedError = false;
        this.explainingError = false;
        this.errorExplanation = '';
        this.explainErrorMsg = '';
        this.errorTargetRoute = null;
        this.errorTargetLabel = null;
        this.dialogRef.updateSize('560px');
        this.dialogRef.disableClose = true;
        this.cdr.detectChanges();

        this.configService.applyConfig().subscribe({
            next: () => {
                this.applying = false;
                this.applied = true;
                this.success = true;
                this.dialogRef.disableClose = false;
                this.cdr.detectChanges();
            },
            error: (err) => {
                this.applying = false;
                this.applied = true;
                this.success = false;
                const rawError = err?.error?.message || err?.message || 'An error occurred during configuration apply';
                this.parseError(String(rawError));
                this.dialogRef.updateSize('880px');
                this.dialogRef.disableClose = false;
                this.cdr.detectChanges();
            }
        });
    }

    private parseError(raw: string): void {
        this.error = raw;
        const listMatch = raw.match(/^(.*?):\s*\[([\s\S]+)\]\s*$/);
        if (listMatch) {
            this.errorSummary = listMatch[1].trim();
            const inner = listMatch[2];
            const items: string[] = [];
            const itemRegex = /'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)"/g;
            let m: RegExpExecArray | null;
            while ((m = itemRegex.exec(inner)) !== null) {
                const text = (m[1] ?? m[2] ?? '').replace(/\\'/g, "'").replace(/\\"/g, '"').trim();
                if (text) {
                    items.push(text);
                }
            }
            this.errorLines = items.length > 0 ? items : [inner.trim()];
        } else {
            this.errorSummary = '';
            this.errorLines = raw.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
        }
    }

    copyError(): void {
        const text = this.errorLines.length > 0
            ? (this.errorSummary ? `${this.errorSummary}\n${this.errorLines.join('\n')}` : this.errorLines.join('\n'))
            : this.error;
        if (!text) return;
        this.clipboard.copy(text);
        this.copiedError = true;
        this.cdr.detectChanges();
        setTimeout(() => {
            this.copiedError = false;
            this.cdr.detectChanges();
        }, 2000);
    }

    explainErrorWithAi(): void {
        if (this.explainingError) return;
        const text = this.errorLines.length > 0
            ? (this.errorSummary ? `${this.errorSummary}\n${this.errorLines.join('\n')}` : this.errorLines.join('\n'))
            : this.error;
        if (!text) return;

        this.explainingError = true;
        this.errorExplanation = '';
        this.explainErrorMsg = '';
        this.errorTargetRoute = null;
        this.errorTargetLabel = null;
        this.cdr.detectChanges();

        const lang = this.translate.getCurrentLang() || this.translate.getFallbackLang() || 'en_US';
        this.aiService.explainApplyError(text, lang).subscribe({
            next: (res: ApplyErrorExplainResult) => {
                this.explainingError = false;
                this.errorExplanation = res?.explanation || '';
                this.errorTargetRoute = res?.target_route || null;
                this.errorTargetLabel = res?.target_label || null;
                this.cdr.detectChanges();
            },
            error: (err: any) => {
                this.explainingError = false;
                const apiMsg = err?.error?.message;
                this.explainErrorMsg = apiMsg === 'AI_NOT_CONFIGURED' || err?.status === 503
                    ? 'RULECAT.AI_REVIEW.NOT_CONFIGURED'
                    : 'APPLY_DIALOG.EXPLAIN_ERROR_UNAVAILABLE';
                this.cdr.detectChanges();
            }
        });
    }

    navigateToTarget(): void {
        if (!this.errorTargetRoute) return;
        const route = this.errorTargetRoute;
        this.dialogRef.close(false);
        this.router.navigateByUrl(route);
    }

    getModuleIcon(name: string): string {
        switch (name) {
            case 'service': return 'alt_route';
            case 'upstream': return 'hub';
            case 'certificate': return 'lock';
            case 'sensor': return 'sensors';
            case 'feed': return 'rss_feed';
            default: return 'settings';
        }
    }

    getChangeTitleKey(name: string): string {
        return `VIEW.${(name || '').toUpperCase()}.TITLE`;
    }

    closeDialog(): void {
        this.dialogRef.close(this.success);
    }
}
