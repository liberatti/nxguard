import { CdkDragDrop, DragDropModule, moveItemInArray } from '@angular/cdk/drag-drop';
import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, OnInit } from '@angular/core';
import {
    FormControl,
    FormGroup,
    FormsModule,
    ReactiveFormsModule,
    Validators,
} from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { finalize, forkJoin, of } from 'rxjs';
import {
    TlsCatalog,
    TlsCipherInfo,
    TlsProfile,
    TlsSecurityLevel,
} from 'app/models/tls-profile';
import { NotificationService } from 'app/services/notification.service';
import { OAuthService } from 'app/services/oauth.service';
import { TlsProfileService } from 'app/services/tls-profile.service';

@Component({
    selector: 'app-tls-profile-form',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        ReactiveFormsModule,
        RouterModule,
        DragDropModule,
        TranslatePipe,
        MatButtonModule,
        MatCardModule,
        MatCheckboxModule,
        MatFormFieldModule,
        MatIconModule,
        MatInputModule,
        MatProgressBarModule,
        MatSelectModule,
        MatSlideToggleModule,
        MatTooltipModule,
    ],
    templateUrl: './tls-profile-form.component.html',
    styleUrl: './tls-profile-form.component.css',
})
export class TlsProfileFormComponent implements OnInit {
    isAddMode = true;
    isReadOnly = false;
    isBuiltin = false;
    isLoading = false;
    isSaving = false;
    profileId: string | null = null;
    catalog: TlsCatalog | null = null;

    cipherSearch = '';
    cipherStrengthFilter: 'all' | 'strong' | 'compatible' | 'weak' = 'all';

    form = new FormGroup({
        _id: new FormControl<string | number | null>(null),
        name: new FormControl<string>('', [
            Validators.required,
            Validators.pattern(/^[a-zA-Z0-9._-]{3,64}$/),
        ]),
        description: new FormControl<string>(''),
        protocols: new FormControl<string[]>(['TLSv1.2', 'TLSv1.3']),
        ciphers: new FormControl<string[]>([
            'ECDHE-ECDSA-AES128-GCM-SHA256',
            'ECDHE-RSA-AES128-GCM-SHA256',
            'ECDHE-ECDSA-AES256-GCM-SHA384',
            'ECDHE-RSA-AES256-GCM-SHA384',
            'ECDHE-ECDSA-CHACHA20-POLY1305',
            'ECDHE-RSA-CHACHA20-POLY1305',
        ]),
        tls13_ciphersuites: new FormControl<string[]>([
            'TLS_AES_256_GCM_SHA384',
            'TLS_CHACHA20_POLY1305_SHA256',
            'TLS_AES_128_GCM_SHA256',
        ]),
        ecdh_curves: new FormControl<string[]>([
            'X25519',
            'prime256v1',
            'secp384r1',
        ]),
        prefer_server_ciphers: new FormControl<boolean>(false),
        session_tickets: new FormControl<boolean>(false),
        session_timeout: new FormControl<string>('10m', [
            Validators.required,
            Validators.pattern(/^\d+[smhd]$/),
        ]),
        ocsp_stapling: new FormControl<boolean>(false),
    });

    constructor(
        private route: ActivatedRoute,
        private router: Router,
        private tlsProfileService: TlsProfileService,
        private notificationService: NotificationService,
        private translateService: TranslateService,
        protected oauth: OAuthService,
        private cdr: ChangeDetectorRef,
    ) {}

    ngOnInit(): void {
        const id = this.route.snapshot.params['id'] || null;
        const cloneId = this.route.snapshot.queryParams['clone'] || null;
        this.profileId = id;
        this.isAddMode = !id;

        this.isLoading = true;
        const loadId = id || cloneId;

        forkJoin({
            catalog: this.tlsProfileService.getCatalog(),
            profile: loadId
                ? this.tlsProfileService.getById(String(loadId))
                : of(null),
        })
            .pipe(
                finalize(() => {
                    this.isLoading = false;
                    this.cdr.detectChanges();
                })
            )
            .subscribe({
                next: ({ catalog, profile }) => {
                    this.isLoading = false;
                    this.catalog = catalog;

                if (profile) {
                    const isCloning = !id && !!cloneId;
                    this.isBuiltin = !isCloning && !!profile.builtin;
                    this.isReadOnly =
                        this.isBuiltin || !this.oauth.isRole('superuser');

                    this.form.patchValue({
                        _id: isCloning ? null : (profile._id ?? null),
                        name: isCloning ? `${profile.name}-custom` : profile.name,
                        description: profile.description || '',
                        protocols: [...(profile.protocols || [])],
                        ciphers: [...(profile.ciphers || [])],
                        tls13_ciphersuites: [...(profile.tls13_ciphersuites || [])],
                        ecdh_curves: [...(profile.ecdh_curves || [])],
                        prefer_server_ciphers: !!profile.prefer_server_ciphers,
                        session_tickets: !!profile.session_tickets,
                        session_timeout: profile.session_timeout || '10m',
                        ocsp_stapling: !!profile.ocsp_stapling,
                    });

                    if (this.isReadOnly) {
                        this.form.disable();
                    }
                } else if (!this.oauth.isRole('superuser')) {
                    this.isReadOnly = true;
                    this.form.disable();
                }
            },
            error: () => {
                this.isLoading = false;
                this.notificationService.openSnackBar(
                    this.translateService.instant('TLS_PROFILE.ERROR_LOAD')
                );
            },
        });
    }

    get selectedProtocols(): string[] {
        return this.form.get('protocols')?.value || [];
    }

    get selectedCiphers(): string[] {
        return this.form.get('ciphers')?.value || [];
    }

    get selectedTls13Suites(): string[] {
        return this.form.get('tls13_ciphersuites')?.value || [];
    }

    get selectedCurves(): string[] {
        return this.form.get('ecdh_curves')?.value || [];
    }

    get hasPreTls13(): boolean {
        return this.selectedProtocols.some((p) => p !== 'TLSv1.3');
    }

    get hasTls13(): boolean {
        return this.selectedProtocols.includes('TLSv1.3');
    }

    get filteredCatalogCiphers(): TlsCipherInfo[] {
        const list = this.catalog?.ciphers || [];
        const term = this.cipherSearch.trim().toLowerCase();
        return list.filter((cipher) => {
            if (
                this.cipherStrengthFilter !== 'all' &&
                cipher.strength !== this.cipherStrengthFilter
            ) {
                return false;
            }
            if (!term) {
                return true;
            }
            return (
                cipher.openssl_name.toLowerCase().includes(term) ||
                cipher.iana_name.toLowerCase().includes(term) ||
                cipher.kex.toLowerCase().includes(term) ||
                cipher.encryption.toLowerCase().includes(term)
            );
        });
    }

    getCipherMeta(name: string): TlsCipherInfo | undefined {
        return (this.catalog?.ciphers || []).find((c) => c.openssl_name === name);
    }

    get computedSecurityLevel(): TlsSecurityLevel {
        const protos = this.selectedProtocols;
        if (protos.includes('TLSv1') || protos.includes('TLSv1.1')) {
            return 'legacy';
        }
        if (protos.length === 1 && protos[0] === 'TLSv1.3') {
            return 'modern';
        }
        const ciphers = this.selectedCiphers;
        if (ciphers.some((c) => c.endsWith('-SHA') || c.startsWith('AES'))) {
            return 'legacy';
        }
        const strengths = ciphers.map((c) => this.getCipherMeta(c)?.strength);
        if (strengths.some((s) => s === 'weak')) {
            return 'compatible';
        }
        if (
            ciphers.length > 0 &&
            strengths.every((s) => s === 'strong') &&
            this.form.get('prefer_server_ciphers')?.value
        ) {
            return 'strict';
        }
        return 'recommended';
    }

    get hasWeakSelection(): boolean {
        if (
            this.selectedProtocols.includes('TLSv1') ||
            this.selectedProtocols.includes('TLSv1.1')
        ) {
            return true;
        }
        return this.selectedCiphers.some(
            (c) => this.getCipherMeta(c)?.strength === 'weak'
        );
    }

    getSecurityIcon(level: string): string {
        switch (level) {
            case 'modern':
                return 'verified_user';
            case 'strict':
                return 'shield';
            case 'recommended':
                return 'security';
            case 'compatible':
                return 'tune';
            case 'legacy':
                return 'warning';
            default:
                return 'security';
        }
    }

    isProtocolSelected(name: string): boolean {
        return this.selectedProtocols.includes(name);
    }

    toggleProtocol(name: string, checked: boolean): void {
        if (this.isReadOnly) {
            return;
        }
        const current = [...this.selectedProtocols];
        if (checked && !current.includes(name)) {
            current.push(name);
        } else if (!checked) {
            const idx = current.indexOf(name);
            if (idx >= 0) {
                current.splice(idx, 1);
            }
        }
        this.form.get('protocols')?.setValue(current);
    }

    isCipherSelected(name: string): boolean {
        return this.selectedCiphers.includes(name);
    }

    toggleCipher(name: string, checked: boolean): void {
        if (this.isReadOnly) {
            return;
        }
        const current = [...this.selectedCiphers];
        if (checked && !current.includes(name)) {
            current.push(name);
        } else if (!checked) {
            const idx = current.indexOf(name);
            if (idx >= 0) {
                current.splice(idx, 1);
            }
        }
        this.form.get('ciphers')?.setValue(current);
    }

    applyPreset(preset: 'strong' | 'recommended' | 'clear'): void {
        if (this.isReadOnly) {
            return;
        }
        if (preset === 'clear') {
            this.form.get('ciphers')?.setValue([]);
            return;
        }
        const catalogCiphers = this.catalog?.ciphers || [];
        if (preset === 'strong') {
            this.form
                .get('ciphers')
                ?.setValue(
                    catalogCiphers
                        .filter((c) => c.strength === 'strong')
                        .map((c) => c.openssl_name)
                );
            return;
        }
        this.form
            .get('ciphers')
            ?.setValue([
                'ECDHE-ECDSA-AES128-GCM-SHA256',
                'ECDHE-RSA-AES128-GCM-SHA256',
                'ECDHE-ECDSA-AES256-GCM-SHA384',
                'ECDHE-RSA-AES256-GCM-SHA384',
                'ECDHE-ECDSA-CHACHA20-POLY1305',
                'ECDHE-RSA-CHACHA20-POLY1305',
                'DHE-RSA-AES128-GCM-SHA256',
                'DHE-RSA-AES256-GCM-SHA384',
            ]);
    }

    dropCipher(event: CdkDragDrop<string[]>): void {
        if (this.isReadOnly) {
            return;
        }
        const current = [...this.selectedCiphers];
        moveItemInArray(current, event.previousIndex, event.currentIndex);
        this.form.get('ciphers')?.setValue(current);
    }

    moveCipher(index: number, delta: number): void {
        if (this.isReadOnly) {
            return;
        }
        const target = index + delta;
        const current = [...this.selectedCiphers];
        if (target < 0 || target >= current.length) {
            return;
        }
        moveItemInArray(current, index, target);
        this.form.get('ciphers')?.setValue(current);
    }

    removeCipher(name: string): void {
        if (this.isReadOnly) {
            return;
        }
        this.form
            .get('ciphers')
            ?.setValue(this.selectedCiphers.filter((c) => c !== name));
    }

    isTls13SuiteSelected(name: string): boolean {
        return this.selectedTls13Suites.includes(name);
    }

    toggleTls13Suite(name: string, checked: boolean): void {
        if (this.isReadOnly) {
            return;
        }
        const current = [...this.selectedTls13Suites];
        if (checked && !current.includes(name)) {
            current.push(name);
        } else if (!checked) {
            const idx = current.indexOf(name);
            if (idx >= 0) {
                current.splice(idx, 1);
            }
        }
        this.form.get('tls13_ciphersuites')?.setValue(current);
    }

    isCurveSelected(name: string): boolean {
        return this.selectedCurves.includes(name);
    }

    toggleCurve(name: string, checked: boolean): void {
        if (this.isReadOnly) {
            return;
        }
        const current = [...this.selectedCurves];
        if (checked && !current.includes(name)) {
            current.push(name);
        } else if (!checked) {
            const idx = current.indexOf(name);
            if (idx >= 0) {
                current.splice(idx, 1);
            }
        }
        this.form.get('ecdh_curves')?.setValue(current);
    }

    onCloneCurrent(): void {
        if (!this.profileId) {
            return;
        }
        this.router.navigate(['/tls-profiles/add'], {
            queryParams: { clone: this.profileId },
        });
    }

    onSubmit(): void {
        if (this.isReadOnly || this.isSaving) {
            return;
        }
        if (this.form.invalid) {
            this.form.markAllAsTouched();
            return;
        }
        if (this.selectedProtocols.length === 0) {
            this.notificationService.openSnackBar(
                this.translateService.instant('TLS_PROFILE.ERROR_NO_PROTOCOL')
            );
            return;
        }
        if (this.hasPreTls13 && this.selectedCiphers.length === 0) {
            this.notificationService.openSnackBar(
                this.translateService.instant('TLS_PROFILE.ERROR_NO_CIPHER')
            );
            return;
        }

        const raw = this.form.getRawValue();
        const payload: Partial<TlsProfile> = {
            name: (raw.name || '').trim(),
            description: (raw.description || '').trim(),
            protocols: raw.protocols || [],
            ciphers: this.hasPreTls13 ? (raw.ciphers || []) : [],
            tls13_ciphersuites: this.hasTls13
                ? (raw.tls13_ciphersuites || [])
                : [],
            ecdh_curves: raw.ecdh_curves?.length
                ? raw.ecdh_curves
                : ['X25519', 'prime256v1', 'secp384r1'],
            prefer_server_ciphers: !!raw.prefer_server_ciphers,
            session_tickets: !!raw.session_tickets,
            session_timeout: raw.session_timeout || '10m',
            ocsp_stapling: !!raw.ocsp_stapling,
        };

        this.isSaving = true;
        const request$ = this.isAddMode
            ? this.tlsProfileService.save(payload)
            : this.tlsProfileService.update(String(this.profileId), payload);

        request$
            .pipe(
                finalize(() => {
                    this.isSaving = false;
                    this.cdr.detectChanges();
                })
            )
            .subscribe({
                next: () => {
                    this.isSaving = false;
                    this.notificationService.openSnackBar(
                        this.translateService.instant(
                            this.isAddMode
                                ? 'TLS_PROFILE.CREATED_SUCCESS'
                                : 'TLS_PROFILE.UPDATED_SUCCESS'
                        )
                    );
                    this.router.navigate(['/tls-profiles']);
                },
                error: () => {
                    this.isSaving = false;
                    this.notificationService.openSnackBar(
                        this.translateService.instant('TLS_PROFILE.ERROR_SAVE')
                    );
                },
            });
    }
}
