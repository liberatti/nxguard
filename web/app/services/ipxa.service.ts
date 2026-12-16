import { Injectable, Injector } from '@angular/core';
import { Observable, map } from 'rxjs';
import { APIService } from './api.service';

export interface IpxaConnectionTestResult {
    connected: boolean;
}

@Injectable({
    providedIn: 'root'
})
export class IpxaService extends APIService<IpxaConnectionTestResult, string> {

    constructor(protected override injector: Injector) {
        super(injector, 'ipxa');
    }

    testConnection(url: string, key: string): Observable<IpxaConnectionTestResult> {
        return this.httpClient.post<any>(`${this.END_POINT}/test`, {
            url,
            key
        }).pipe(
            map(res => res?.data ?? res)
        );
    }
}
