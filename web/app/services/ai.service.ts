import { Injectable, Injector } from '@angular/core';
import { Observable, map } from 'rxjs';
import { APIService } from './api.service';
import { TransactionLog } from 'app/models/transaction';

export type TransactionAnalyzeMode = 'explain' | 'suggest_block' | 'suggest_allow';

export interface TransactionAnalyzeResult {
    mode: TransactionAnalyzeMode;
    provider?: string;
    explanation: string;
    secrule: string | null;
    model: string;
}

export interface RuleExplainResult {
    provider?: string;
    model: string;
    explanation: string;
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
        lang: string
    ): Observable<TransactionAnalyzeResult> {
        return this.httpClient.post<any>(`${this.END_POINT}/analyze`, {
            transaction,
            mode,
            lang
        }).pipe(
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

    listModels(provider: string, apiKey: string): Observable<string[]> {
        return this.httpClient.post<any>(`${this.END_POINT}/models`, {
            provider,
            api_key: apiKey
        }).pipe(
            map(res => res?.data?.models ?? res?.models ?? [])
        );
    }
}
