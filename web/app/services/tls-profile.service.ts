import { HttpParams } from '@angular/common/http';
import { Injectable, Injector } from '@angular/core';
import { Observable } from 'rxjs';
import { Page, PageMeta } from 'app/models/shared';
import { TlsCatalog, TlsProfile } from 'app/models/tls-profile';
import { APIService } from './api.service';

export interface TlsProfileFilterParams {
    security_level?: string;
    builtin?: string;
    in_use?: string;
}

@Injectable({
    providedIn: 'root'
})
export class TlsProfileService extends APIService<TlsProfile, string> {

    constructor(protected override injector: Injector) {
        super(injector, 'tls-profile');
    }

    searchFiltered(
        pagination?: PageMeta,
        query?: string,
        filters?: TlsProfileFilterParams
    ): Observable<Page> {
        let params = new HttpParams();
        if (pagination) {
            params = params.append('page', pagination.page);
            params = params.append('size', pagination.per_page);
        }
        if (query && query.trim().length > 0) {
            params = params.append('query', query.trim());
        }
        if (filters?.security_level) {
            params = params.append('security_level', filters.security_level);
        }
        if (filters?.builtin) {
            params = params.append('builtin', filters.builtin);
        }
        if (filters?.in_use) {
            params = params.append('in_use', filters.in_use);
        }
        return this.httpClient.get<Page>(this.END_POINT, { params });
    }

    getCatalog(): Observable<TlsCatalog> {
        return this.httpClient.get<TlsCatalog>(`${this.END_POINT}/catalog`);
    }
}
