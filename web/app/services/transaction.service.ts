import {Injectable, Injector} from '@angular/core';
import {HttpParams} from '@angular/common/http';
import {Observable} from 'rxjs';
import {PageMeta} from 'app/models/shared';
import {SecurityInsightsFilter, SecurityInsightsResponse, TransactionFilter, TransactionLog} from 'app/models/transaction';
import {APIService} from './api.service';
import {LocalStorageService} from 'app/services/local-storage.service';
import moment from 'moment';
import {API_DATA_FORMAT} from "app/app.config";

@Injectable({
    providedIn: 'root'
})
export class TransactionService extends APIService<TransactionLog, number> {
    private config;
    protected _API_DATA_FORMAT :string;
    constructor(
        protected override injector: Injector
    ) {
        super(injector, 'trn')
        this._API_DATA_FORMAT = injector.get(API_DATA_FORMAT)
        this.config = this.localStorage.get("ui_config");
    }

    // Lazy injection method for LocalStorageService
    private get localStorage(): LocalStorageService {
        return this.injector.get(LocalStorageService);
    }

    getTpm(filter: TransactionFilter): Observable<any> {
        let t_list = []
        if (filter.filters)
            for (let i = 0; i < filter.filters.length; i++) {
                const item: any = filter.filters[i];
                t_list.push(typeof item === 'string' ? JSON.parse(item) : item);
            }
        /*
              const f = {
            "logtime_start": moment(filter.start).subtract(1, 'day').startOf('day').format(this._API_DATA_FORMAT),
            'logtime_end': moment(filter.end).endOf('day').format(this._API_DATA_FORMAT),
            'filters': t_list
        };
        * */
        const f = {
            "logtime_start": moment(filter.start).utc().format(this._API_DATA_FORMAT),
            'logtime_end': moment(filter.end).utc().format(this._API_DATA_FORMAT),
            'filters': t_list
        };
        return this.httpClient.post<any>(this.END_POINT + '/stats/tpm', f);
    }

    private buildFilterPayload(filter: TransactionFilter): Record<string, any> {
        const f_list = [];
        if (filter.filters) {
            for (let i = 0; i < filter.filters.length; i++) {
                const item: any = filter.filters[i];
                f_list.push(typeof item === 'string' ? JSON.parse(item) : item);
            }
        }
        return {
            logtime_start: moment(filter.start).utc().format(this._API_DATA_FORMAT),
            logtime_end: moment(filter.end).utc().format(this._API_DATA_FORMAT),
            filters: f_list
        };
    }

    search(filter: TransactionFilter, pagination?: PageMeta): Observable<any> {
        const f = this.buildFilterPayload(filter);
        let options = {
            params: new HttpParams()
        }
        if (pagination) {
            options.params = options.params.append("page", pagination.page);
            options.params = options.params.append("size", pagination.per_page);
        }
        return this.httpClient.post<any>(this.END_POINT, f, options);
    }

    exportJson(filter: TransactionFilter): Observable<Blob> {
        const f = this.buildFilterPayload(filter);
        return this.httpClient.post(`${this.END_POINT}/export`, f, {
            responseType: 'blob'
        });
    }

    getSecurityInsights(filter: SecurityInsightsFilter): Observable<SecurityInsightsResponse> {
        const body: Record<string, any> = {
            logtime_start: moment(filter.start).utc().format(this._API_DATA_FORMAT),
            logtime_end: moment(filter.end).utc().format(this._API_DATA_FORMAT),
        };
        if (filter.service) body['service'] = filter.service;
        if (filter.route_name) body['route_name'] = filter.route_name;
        if (filter.sensor) body['sensor'] = filter.sensor;
        if (filter.audit_mode) body['audit_mode'] = filter.audit_mode;
        if (filter.decision && filter.decision !== 'all') body['decision'] = filter.decision;
        return this.httpClient.post<SecurityInsightsResponse>(`${this.END_POINT}/stats/insights`, body);
    }
}