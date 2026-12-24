import {Injectable, Injector} from "@angular/core";
import {HttpParams} from "@angular/common/http";
import {Observable} from "rxjs";
import {APIService} from "./api.service";
import {Upstream} from "app/models/upstream";
import {Page, PageMeta} from "app/models/shared";

export interface UpstreamFilterParams {
    healthy?: string;
    protocol?: string;
    in_use?: string;
}

@Injectable({
    providedIn: 'root'
})
export class UpstreamService extends APIService<Upstream, string> {

    constructor(
        protected override injector: Injector
    ) {
        super(injector, 'upstream')
    }

    searchFiltered(pagination?: PageMeta, query?: string, filters?: UpstreamFilterParams): Observable<Page> {
        let params = new HttpParams();
        if (pagination) {
            params = params.append('page', pagination.page);
            params = params.append('size', pagination.per_page);
        }
        if (query && query.trim().length > 0) {
            params = params.append('query', query.trim());
        }
        if (filters?.healthy) {
            params = params.append('healthy', filters.healthy);
        }
        if (filters?.protocol) {
            params = params.append('protocol', filters.protocol);
        }
        if (filters?.in_use) {
            params = params.append('in_use', filters.in_use);
        }
        return this.httpClient.get<Page>(this.END_POINT, { params });
    }

    getStates(id: string) {
        return this.httpClient.get<any[]>(`${this.END_POINT}/${id}/states`);
    }
}
