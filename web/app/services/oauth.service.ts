import {Injectable, Injector} from '@angular/core';
import {APIService} from './api.service';
import {catchError, map, Observable, of, tap} from 'rxjs';
import {HttpParams} from '@angular/common/http';
import {Router} from '@angular/router';
import {jwtDecode} from 'jwt-decode';
import {User} from 'app/models/oauth';
import {OIDCToken, Page, PageMeta} from 'app/models/shared';

export interface UserFilterParams {
    role?: string;
}

@Injectable({
    providedIn: 'root'
})
export class UserService extends APIService<User, string> {

    constructor(
        protected override injector: Injector
    ) {
        super(injector, 'user')
    }

    searchFiltered(pagination?: PageMeta, query?: string, filters?: UserFilterParams): Observable<Page> {
        let params = new HttpParams();
        if (pagination) {
            params = params.append('page', pagination.page);
            params = params.append('size', pagination.per_page);
        }
        if (query && query.trim().length > 0) {
            params = params.append('query', query.trim());
        }
        if (filters?.role) {
            params = params.append('role', filters.role);
        }
        return this.httpClient.get<Page>(this.END_POINT, { params });
    }

    updateAccount(_id: string, data: User): Observable<OIDCToken> {
        return this.httpClient.put<OIDCToken>(this.END_POINT + `/${_id}/account`, data);
    }
}


@Injectable({
    providedIn: 'root'
})
export class OAuthService extends APIService<OIDCToken, string> {

    private accessToken: string | null = null;
    private tokenExpiresAt: number = 0;
    userInfoData: User | null = null;

    constructor(
        protected override injector: Injector,
        private router: Router
    ) {
        super(injector, 'oauth')
    }

    initSession(): Observable<void> {
        if (typeof window !== 'undefined') {
            const path = window.location.pathname;
            if (path.endsWith('/signin') || path.endsWith('/login')) {
                return of(undefined);
            }
        }
        return this.refreshToken().pipe(
            tap((tokens: OIDCToken) => {
                if (tokens?.access_token) {
                    this.storeTokens(tokens);
                }
            }),
            map(() => undefined),
            catchError(() => {
                this.resetTokens();
                this.router.navigateByUrl('/signin');
                return of(undefined);
            })
        );
    }

    storeTokens(token: OIDCToken) {
        if (!token?.access_token) {
            this.resetTokens();
            return;
        }
        try {
            const payload = jwtDecode<{ exp?: number; profile?: User }>(token.access_token);
            this.accessToken = token.access_token;
            this.tokenExpiresAt = payload.exp ? payload.exp * 1000 : 0;
            this.userInfoData = payload.profile ?? null;
        } catch {
            this.resetTokens();
        }
    }

    resetTokens() {
        this.accessToken = null;
        this.tokenExpiresAt = 0;
        this.userInfoData = null;
    }

    getAccessToken(): string | null {
        return this.accessToken;
    }

    isTokenExpiringSoon(thresholdMs: number = 60_000): boolean {
        if (!this.accessToken || !this.tokenExpiresAt) {
            return true;
        }
        return Date.now() >= this.tokenExpiresAt - thresholdMs;
    }

    refreshToken(): Observable<OIDCToken> {
        return this.httpClient.get<OIDCToken>(`${this.END_POINT}/token`, {
            withCredentials: true
        });
    }

    authorizeCode(provider: String, code: String): Observable<OIDCToken> {
        let params = new HttpParams();
        params = params.append('code', `${code}`);
        return this.httpClient.get<any>(this.END_POINT + `/${provider}/callback`, {
            params,
            withCredentials: true
        });
    }

    isRole(role: string) {
        const ui = this.userInfo();
        if (ui) {
            return ui.role == role;
        }
        return false;
    }

    userInfo(): User | undefined {
        return this.userInfoData ?? undefined;
    }

    login(data: User): Observable<OIDCToken> {
        return this.httpClient.post<OIDCToken>(this.END_POINT + "/login", data, {
            withCredentials: true
        });
    }

    logout(): Observable<OIDCToken> {
        return this.httpClient.delete<OIDCToken>(this.END_POINT + "/logout", {
            withCredentials: true
        });
    }
}