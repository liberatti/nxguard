import { Injectable, Injector } from '@angular/core';
import { Observable, map } from 'rxjs';
import { APIService } from './api.service';
import { TransactionLog } from 'app/models/transaction';

export type TransactionAnalyzeMode = 'explain' | 'suggest_block' | 'suggest_allow';

export interface TransactionSecRuleSuggestion {
    variant: 'permissive' | 'specific' | string;
    title?: string;
    description?: string;
    secrule: string;
}

export interface TransactionAnalyzeResult {
    mode: TransactionAnalyzeMode;
    provider?: string;
    explanation: string;
    secrule: string | null;
    suggestions?: TransactionSecRuleSuggestion[];
    model: string;
}

export interface RuleExplainResult {
    provider?: string;
    model: string;
    explanation: string;
}

export interface ApplyErrorExplainResult extends RuleExplainResult {
    target_route?: string | null;
    target_label?: string | null;
}

export interface RulesetFinding {
    rule_id: string | number | null;
    action?: 'modify' | 'delete' | 'consolidate' | 'none' | string;
    remove_rule_ids?: Array<string | number>;
    severity: 'high' | 'medium' | 'low' | string;
    category: 'syntax' | 'security' | 'redundancy' | 'performance' | string;
    issue: string;
    recommendation: string;
    suggested_raw: string | null;
}

export interface RulesetAnalyzeResult {
    provider?: string;
    model: string;
    summary: string;
    score: 'good' | 'needs_attention' | 'critical' | string;
    findings: RulesetFinding[];
}

@Injectable({
    providedIn: 'root'
})
export class AiService extends APIService<TransactionAnalyzeResult, string> {

    constructor(protected override injector: Injector) {
        super(injector, 'ai');
    }

    analyzeTransaction(
        transaction: TransactionLog,
        mode: TransactionAnalyzeMode,
        lang: string,
        customPrompt?: string,
        previousSecrule?: string | null
    ): Observable<TransactionAnalyzeResult> {
        const body: Record<string, any> = {
            transaction,
            mode,
            lang
        };
        if (customPrompt && customPrompt.trim()) {
            body['custom_prompt'] = customPrompt.trim();
        }
        if (previousSecrule && previousSecrule.trim()) {
            body['previous_secrule'] = previousSecrule.trim();
        }
        return this.httpClient.post<any>(`${this.END_POINT}/analyze`, body).pipe(
            map(res => (res && res.data) ? res.data : res)
        );
    }

    explainRule(rule: Record<string, any>, lang: string): Observable<RuleExplainResult> {
        return this.httpClient.post<any>(`${this.END_POINT}/explain-rule`, {
            rule,
            lang
        }).pipe(
            map(res => (res && res.data) ? res.data : res)
        );
    }

    explainApplyError(error: string, lang: string): Observable<ApplyErrorExplainResult> {
        return this.httpClient.post<any>(`${this.END_POINT}/explain-apply-error`, {
            error,
            lang
        }).pipe(
            map(res => (res && res.data) ? res.data : res)
        );
    }

    analyzeRuleset(
        category: Record<string, any>,
        lang: string,
        customPrompt?: string
    ): Observable<RulesetAnalyzeResult> {
        const body: Record<string, any> = {
            category,
            lang
        };
        if (customPrompt && customPrompt.trim()) {
            body['custom_prompt'] = customPrompt.trim();
        }
        return this.httpClient.post<any>(`${this.END_POINT}/analyze-ruleset`, body).pipe(
            map(res => (res && res.data) ? res.data : res)
        );
    }

    listModels(provider: string, apiKey: string): Observable<string[]> {
        return this.httpClient.post<any>(`${this.END_POINT}/models`, {
            provider,
            api_key: apiKey
        }).pipe(
            map(res => res?.data?.models ?? res?.models ?? [])
        );
    }
}
