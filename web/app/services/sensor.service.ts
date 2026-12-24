import {Injectable, Injector} from "@angular/core";
import {APIService} from "./api.service";
import {RuleCategory, SecRule, Sensor} from "app/models/sensor";
import {Observable, map} from "rxjs";
import {HttpParams} from "@angular/common/http";
import {Page, PageMeta} from "app/models/shared";

export interface SensorFilterParams {
    in_use?: string;
}

@Injectable({
    providedIn: 'root'
})
export class SensorService extends APIService<Sensor, string> {

    constructor(
        protected override injector: Injector
    ) {
        super(injector, 'sensor')
    }

    searchFiltered(pagination?: PageMeta, query?: string, filters?: SensorFilterParams): Observable<Page> {
        let params = new HttpParams();
        if (pagination) {
            params = params.append('page', pagination.page);
            params = params.append('size', pagination.per_page);
        }
        if (query && query.trim().length > 0) {
            params = params.append('query', query.trim());
        }
        if (filters?.in_use) {
            params = params.append('in_use', filters.in_use);
        }
        return this.httpClient.get<Page>(this.END_POINT, { params });
    }
}

@Injectable({
    providedIn: 'root'
})
export class RuleCategoryService extends APIService<RuleCategory, string> {

    constructor(
        protected override injector: Injector
    ) {
        super(injector, 'rulecat')
    }

    getAll(params?: { include_system?: boolean; name?: string; phases?: Array<number> }): Observable<Array<RuleCategory>> {
        let httpParams = new HttpParams();
        if (params?.include_system) {
            httpParams = httpParams.append('include_system', 'true');
        }
        if (params?.name && params.name.trim()) {
            httpParams = httpParams.append('name', params.name.trim());
        }
        if (params?.phases && params.phases.length > 0) {
            httpParams = httpParams.append('phases', params.phases.join(','));
        }
        return this.httpClient.get<any>(this.END_POINT, { params: httpParams }).pipe(
            map(res => Array.isArray(res) ? res : (res?.data || []))
        );
    }

    getByPhases(phases?: Array<number>): Observable<Array<RuleCategory>> {
        let options = {
            params: new HttpParams()
        };
        if (phases && phases.length > 0) {
            options.params = options.params.append("phases", phases.join(','));
        }
        return this.httpClient.get<Array<RuleCategory>>(this.END_POINT, options);
    }

    getBySingleName(name: string): Observable<RuleCategory> {
        return this.httpClient.get<RuleCategory>(this.END_POINT + "/by_name/" + name);
    }

    getByNameAndPhases(name: string, phases: Array<number>): Observable<Array<RuleCategory>> {
        let options = {
            params: new HttpParams()
        }
        options.params = options.params.append("name", name);
        for (let i = 0; i < phases.length; i++) {
            options.params = options.params.append("phases", phases[i]);
        }

        return this.httpClient.get<Array<RuleCategory>>(this.END_POINT, options);
    }

    exportZip(id: string): Observable<Blob> {
        return this.httpClient.get(`${this.END_POINT}/${id}/export`, {
            responseType: 'blob'
        });
    }

    importZip(file: File): Observable<any> {
        const formData = new FormData();
        formData.append('file', file);
        return this.httpClient.post<any>(`${this.END_POINT}/import`, formData);
    }
}

@Injectable({
    providedIn: 'root'
})
export class RuleService extends APIService<SecRule, string> {

    constructor(
        protected override injector: Injector
    ) {
        super(injector, 'rulesec')
    }

    get_by_code(rule_code: number): Observable<Page> {
        return this.httpClient.get<Page>(this.END_POINT + "/by_code/" + rule_code);
    }
}