import {Injectable, Injector} from '@angular/core';
import {HttpParams} from '@angular/common/http';
import {Observable} from 'rxjs';
import {Service} from 'app/models/service';
import {Page, PageMeta} from 'app/models/shared';
import {APIService} from './api.service';

export interface ServiceFilterParams {
    active?: string;
    ssl?: string;
}

@Injectable({
    providedIn: 'root'
})
export class ServiceService extends APIService<Service, string> {

    constructor(
        protected override injector: Injector
    ) {
        super(injector, 'service')
    }

    searchFiltered(pagination?: PageMeta, query?: string, filters?: ServiceFilterParams): Observable<Page> {
        let params = new HttpParams();
        if (pagination) {
            params = params.append('page', pagination.page);
            params = params.append('size', pagination.per_page);
        }
        if (query && query.trim().length > 0) {
            params = params.append('query', query.trim());
        }
        if (filters?.active) {
            params = params.append('active', filters.active);
        }
        if (filters?.ssl) {
            params = params.append('ssl', filters.ssl);
        }
        return this.httpClient.get<Page>(this.END_POINT, { params });
    }
}