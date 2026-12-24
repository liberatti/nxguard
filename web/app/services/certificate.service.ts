import {Injectable, Injector} from "@angular/core";
import {APIService} from "./api.service";
import {Certificate} from "app/models/certificate";
import {LocalStorageService} from "app/services/local-storage.service";
import {Page, PageMeta} from "app/models/shared";
import {Observable} from "rxjs";
import {HttpParams} from "@angular/common/http";

export interface CertificateFilterParams {
    status?: string;
    in_use?: string;
}

@Injectable({
    providedIn: 'root'
})
export class CertificateService extends APIService<Certificate, string> {

    constructor(
        protected override injector: Injector,
        private localStorage: LocalStorageService
    ) {
        super(injector, 'certificate')
    }

    searchFiltered(pagination?: PageMeta, query?: string, filters?: CertificateFilterParams): Observable<Page> {
        let params = new HttpParams();
        if (pagination) {
            params = params.append('page', pagination.page);
            params = params.append('size', pagination.per_page);
        }
        if (query && query.trim().length > 0) {
            params = params.append('query', query.trim());
        }
        if (filters?.status) {
            params = params.append('status', filters.status);
        }
        if (filters?.in_use) {
            params = params.append('in_use', filters.in_use);
        }
        return this.httpClient.get<Page>(this.END_POINT, { params });
    }

    get_all_by_provider(provider: string, pagination?: PageMeta): Observable<Page> {
        const options = {
            params: new HttpParams()
        }
        options.params = options.params.append("provider", provider);
        if (pagination) {
            options.params = options.params.append("page", pagination.page);
            options.params = options.params.append("size", pagination.per_page);
        }
        return this.httpClient.get<Page>(this.END_POINT, options);
    }


}