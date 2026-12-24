import { Injectable, Injector } from "@angular/core";
import { APIService } from "./api.service";
import { Config } from "app/models/config";
import { LocalStorageService } from "./local-storage.service";
import { Observable } from "rxjs";
import { Page } from "app/models/shared";

@Injectable({
    providedIn: 'root'
})
export class ConfigService extends APIService<Config, string> {

    constructor(
        protected override injector: Injector,
        private localStorage: LocalStorageService
    ) {
        super(injector, 'config')
    }

    getActive(): Observable<Config> {
        return this.httpClient.get<Config>(this.END_POINT);
    }

    override update(id: string, data: Config): Observable<Config> {
        return this.httpClient.put<Config>(this.END_POINT, data);
    }

    regenerateCa(): Observable<Config> {
        return this.httpClient.post<Config>(`${this.END_POINT}/ca/regenerate`, {});
    }
    healthCheck(): Observable<any> {
        return this.httpClient.get<any>(this.END_POINT + "/health");
    }

    applyConfig(): Observable<any> {
        return this.httpClient.post<any>(this.END_POINT + "/apply", {});
    }

    getChanges(): Observable<any> {
        return this.httpClient.get<any>(this.END_POINT + "/changes");
    }

    uploadConfig(data: FormData): Observable<any> {
        return this.httpClient.post<any>(this.END_POINT + "/backup", data);
    }
    get_geo_countries(): Observable<any[]> {
        return this.httpClient.get<any[]>(this.END_POINT + "/geo");
    }

    getHistory(page: number = 1, perPage: number = 20): Observable<any> {
        return this.httpClient.get<any>(`${this.END_POINT}/history`, {
            params: { page: page.toString(), per_page: perPage.toString() }
        });
    }

    getExportSummary(scn: string): Observable<any> {
        return this.httpClient.get<any>(`${this.END_POINT}/history/${scn}/export-summary`);
    }

    getVersionDiff(scn: string, baseScn?: string, mode?: 'basic' | 'with_data'): Observable<any> {
        const params: any = {};
        if (baseScn) {
            params.base_scn = baseScn;
        }
        if (mode) {
            params.mode = mode;
        }
        return this.httpClient.get<any>(`${this.END_POINT}/history/${scn}/diff`, { params });
    }

    applyHistoryVersion(scn: string): Observable<any> {
        return this.httpClient.post<any>(`${this.END_POINT}/history/${scn}/apply`, {});
    }

    connectElasticsearch(loggingConfig: Record<string, any>): Observable<any> {
        return this.httpClient.post<any>(`${this.END_POINT}/elasticsearch/connect`, loggingConfig);
    }

    importDashboards(loggingConfig: Record<string, any>): Observable<any> {
        return this.httpClient.post<any>(`${this.END_POINT}/dashboards/import`, loggingConfig);
    }

    getOverview(): Observable<any> {
        return this.httpClient.get<any>(`${this.END_POINT}/overview`);
    }
}