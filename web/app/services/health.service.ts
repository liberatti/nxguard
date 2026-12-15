import { Injectable, Injector } from "@angular/core";
import { Observable } from "rxjs";
import { APIService } from "./api.service";
import { Health } from "app/models/config";

@Injectable({
    providedIn: 'root'
})
export class HealthService extends APIService<Health, string> {

    constructor(
        protected override injector: Injector
    ) {
        super(injector, 'config');
    }

    check(): Observable<any> {
        return this.httpClient.get<any>(this.END_POINT + "/health");
    }
}
