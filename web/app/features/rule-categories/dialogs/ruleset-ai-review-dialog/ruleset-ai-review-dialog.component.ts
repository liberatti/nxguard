import { Component, Inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { finalize } from 'rxjs';
import {
    MAT_DIALOG_DATA,
    MatDialogActions,
    MatDialogContent,
    MatDialogRef,
    MatDialogTitle,
} from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Clipboard, ClipboardModule } from '@angular/cdk/clipboard';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
    AiService,
    RulesetAnalyzeResult,
    RulesetFinding,
} from 'app/services/ai.service';
import { NotificationService } from 'app/services/notification.service';

export interface RulesetAiReviewDialogData {
    category: Record<string, any>;
    isEditable: boolean;
}

export interface AppliedRulesetSuggestion {
    action: 'modify' | 'delete' | 'consolidate';
    ruleId: string | number | null;
    suggestedRaw: string | null;
    removeRuleIds: Array<string | number>;
}

@Component({
    selector: 'app-ruleset-ai-review-dialog',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        MatDialogTitle,
        MatDialogContent,
        MatDialogActions,
        MatButtonModule,
        MatIconModule,
        MatFormFieldModule,
        MatInputModule,
        MatProgressSpinnerModule,
        MatTooltipModule,
        ClipboardModule,
        TranslatePipe,
    ],
    templateUrl: './ruleset-ai-review-dialog.component.html',
    styleUrl: './ruleset-ai-review-dialog.component.css',
})
export class RulesetAiReviewDialogComponent implements OnInit {
    readonly loading = signal<boolean>(false);
    readonly errorKey = signal<string | null>(null);
    readonly result = signal<RulesetAnalyzeResult | null>(null);
    readonly appliedIndexes = signal<Set<number>>(new Set());
    readonly copiedIndex = signal<number | null>(null);

    customPrompt = '';
    appliedSuggestions: AppliedRulesetSuggestion[] = [];

    constructor(
        @Inject(MAT_DIALOG_DATA) public data: RulesetAiReviewDialogData,
        private dialogRef: MatDialogRef<RulesetAiReviewDialogComponent>,
        private aiService: AiService,
        private translate: TranslateService,
        private clipboard: Clipboard,
        private notificationService: NotificationService
    ) {}

    ngOnInit(): void {
        this.runAnalysis();
    }

    runAnalysis(): void {
        if (this.loading()) return;
        this.loading.set(true);
        this.errorKey.set(null);

        const lang = this.translate.getCurrentLang() || this.translate.getFallbackLang() || 'en_US';
        this.aiService.analyzeRuleset(this.data.category, lang, this.customPrompt).pipe(
            finalize(() => this.loading.set(false))
        ).subscribe({
            next: (res: RulesetAnalyzeResult) => {
                this.result.set(res);
                this.appliedIndexes.set(new Set());
            },
            error: (err: any) => {
                const apiMsg = err?.error?.message;
                if (apiMsg === 'AI_NOT_CONFIGURED' || err?.status === 503) {
                    this.errorKey.set('RULECAT.AI_REVIEW.NOT_CONFIGURED');
                } else {
                    this.errorKey.set('RULECAT.AI_REVIEW.ERROR');
                }
            }
        });
    }

    canApplyFinding(finding: RulesetFinding): boolean {
        if (!this.data.isEditable) return false;
        const hasRuleId = finding.rule_id !== null && finding.rule_id !== undefined && finding.rule_id !== '';
        const hasRemovals = Array.isArray(finding.remove_rule_ids) && finding.remove_rule_ids.length > 0;
        const action = (finding.action || (finding.suggested_raw ? 'modify' : 'none')).toLowerCase();
        if (action === 'delete') {
            return hasRemovals || hasRuleId;
        }
        if (action === 'consolidate') {
            return (Boolean(finding.suggested_raw) && hasRuleId) || hasRemovals;
        }
        return Boolean(finding.suggested_raw) && hasRuleId;
    }

    getRemoveRuleIds(finding: RulesetFinding): Array<string | number> {
        if (Array.isArray(finding.remove_rule_ids) && finding.remove_rule_ids.length > 0) {
            return finding.remove_rule_ids;
        }
        if ((finding.action || '').toLowerCase() === 'delete' && finding.rule_id !== null && finding.rule_id !== undefined && finding.rule_id !== '') {
            return [finding.rule_id];
        }
        return [];
    }

    applyFinding(finding: RulesetFinding, index: number): void {
        if (!this.canApplyFinding(finding)) return;
        const rawAction = (finding.action || (finding.suggested_raw ? 'modify' : 'none')).toLowerCase();
        const action: 'modify' | 'delete' | 'consolidate' =
            rawAction === 'delete' ? 'delete' : rawAction === 'consolidate' ? 'consolidate' : 'modify';
        this.appliedSuggestions.push({
            action,
            ruleId: finding.rule_id,
            suggestedRaw: finding.suggested_raw || null,
            removeRuleIds: this.getRemoveRuleIds(finding),
        });
        const nextSet = new Set(this.appliedIndexes());
        nextSet.add(index);
        this.appliedIndexes.set(nextSet);
        this.notificationService.openSnackBar('RULECAT.AI_REVIEW.APPLIED_TO_FORM');
    }

    copySuggestedRaw(raw: string | null, index: number): void {
        if (!raw) return;
        this.clipboard.copy(raw);
        this.copiedIndex.set(index);
        this.notificationService.openSnackBar('TRANSACTION.AI.SECRULE_COPIED');
        setTimeout(() => {
            if (this.copiedIndex() === index) {
                this.copiedIndex.set(null);
            }
        }, 2000);
    }

    isCopied(index: number): boolean {
        return this.copiedIndex() === index;
    }

    isApplied(index: number): boolean {
        return this.appliedIndexes().has(index);
    }

    getOriginalRuleRaw(ruleId: string | number | null): string | null {
        if (ruleId === null || ruleId === undefined || ruleId === '') {
            return null;
        }
        const rawRules = this.data?.category?.['rules'];
        const rules: any[] = Array.isArray(rawRules) ? rawRules : [];
        const targetId = String(ruleId).trim();
        const found = rules.find(
            r => String(r?.code ?? '') === targetId || String(r?._id ?? '') === targetId
        );
        if (!found) {
            return null;
        }
        const raw = typeof found.raw === 'string' ? found.raw.trim() : '';
        return raw || null;
    }

    getSeverityClass(severity?: string): string {
        switch ((severity || '').toLowerCase()) {
            case 'high':
                return 'sev-high';
            case 'low':
                return 'sev-low';
            default:
                return 'sev-medium';
        }
    }

    onClose(): void {
        this.dialogRef.close(this.appliedSuggestions);
    }
}
