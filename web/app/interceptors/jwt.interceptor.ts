import {HttpErrorResponse, HttpInterceptorFn, HttpRequest} from '@angular/common/http';
import {inject, NgZone} from '@angular/core';
import {Router} from '@angular/router';
import {BehaviorSubject, catchError, filter, Observable, of, switchMap, take, throwError} from 'rxjs';
import {OAuthService} from 'app/services/oauth.service';
import {OIDCToken} from 'app/models/shared';
import {NotificationService} from 'app/services/notification.service';

let isRefreshing = false;
const refreshTokenSubject = new BehaviorSubject<string | null>(null);

const isIgnoredUrl = (url: string): boolean => {
    const cleanUrl = url.split('?')[0];
    return (
        cleanUrl.includes('/oauth/') ||
        cleanUrl.includes('/assets/') ||
        cleanUrl.startsWith('assets/')
    );
};

const isAPIErrorResponse = (error: any): boolean => {
    return (
        error && error.error &&
        typeof error.error.code === 'number' &&
        typeof error.error.message === 'string'
    );
};

const buildAuthorizedRequest = (req: HttpRequest<unknown>, accessToken: string | null): HttpRequest<unknown> => {
    let authReq = req.clone({
        headers: req.headers
            .set('Authorization', accessToken ? `Bearer ${accessToken}` : '')
    });
    if (!req.headers.has('Content-Type')) {
        if (req.body instanceof FormData) {
            authReq = authReq.clone({
                headers: authReq.headers
                    .set('Pragma', 'no-cache')
            });
        } else {
            authReq = authReq.clone({
                headers: authReq.headers
                    .set('Content-Type', 'application/json')
                    .set('Pragma', 'no-cache')
            });
        }
    }
    return authReq;
};

const handleRefresh = (
    authService: OAuthService,
    router: Router,
    ngZone: NgZone
): Observable<string> => {
    if (!isRefreshing) {
        isRefreshing = true;
        refreshTokenSubject.next(null);

        return authService.refreshToken().pipe(
            switchMap((newTokens: OIDCToken) => {
                isRefreshing = false;
                authService.storeTokens(newTokens);
                refreshTokenSubject.next(newTokens.access_token);
                return of(newTokens.access_token);
            }),
            catchError((refreshError) => {
                isRefreshing = false;
                refreshTokenSubject.next('');
                authService.resetTokens();
                ngZone.run(() => {
                    router.navigateByUrl('/signin');
                });
                return throwError(() => refreshError);
            })
        );
    }

    return refreshTokenSubject.pipe(
        filter((token): token is string => token !== null),
        take(1),
        switchMap((token) => {
            if (!token) {
                return throwError(() => new Error('Token refresh failed'));
            }
            return of(token);
        })
    );
};

export const JwtInterceptor: HttpInterceptorFn = (req, next) => {
    if (isIgnoredUrl(req.url)) {
        return next(req);
    }

    const ngZone = inject(NgZone);
    const router = inject(Router);
    const authService = inject(OAuthService);
    const notificationService = inject(NotificationService);

    const sendWithToken = (accessToken: string | null, allowRetry: boolean): Observable<any> => {
        const authReq = buildAuthorizedRequest(req, accessToken);
        return next(authReq).pipe(
            catchError((err: any) => {
                if (err instanceof HttpErrorResponse) {
                    if (err.status === 401 && allowRetry) {
                        return handleRefresh(authService, router, ngZone).pipe(
                            switchMap((newToken: string) => sendWithToken(newToken, false))
                        );
                    }
                    const suppressSnackBar = req.url.includes('/config/apply');
                    if (!suppressSnackBar) {
                        if (isAPIErrorResponse(err)) {
                            notificationService.openErrorSnackBar(err.error);
                        } else {
                            notificationService.openErrorSnackBar({
                                code: err.status || 500,
                                message: err.statusText || 'Error',
                                method: req.method,
                                url: req.url,
                                details: err.error || err.message
                            });
                        }
                    }
                } else {
                    console.error('An error occurred:', err);
                }
                return throwError(() => err);
            })
        );
    };

    const currentToken = authService.getAccessToken();
    if (!currentToken || authService.isTokenExpiringSoon()) {
        return handleRefresh(authService, router, ngZone).pipe(
            switchMap((newToken: string) => sendWithToken(newToken, false))
        );
    }

    return sendWithToken(currentToken, true);
};
