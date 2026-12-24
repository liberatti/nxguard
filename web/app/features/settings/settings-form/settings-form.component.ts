import { Component, OnDestroy, OnInit } from '@angular/core';
import { RouterModule } from '@angular/router';
import { AbstractControl, FormControl, FormGroup, ReactiveFormsModule, ValidationErrors, ValidatorFn, Validators } from '@angular/forms';
import { CommonModule } from '@angular/common';
import { TextFieldModule } from '@angular/cdk/text-field';
import { Subscription } from 'rxjs';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ConfigService } from 'app/services/config.service';
import { NotificationService } from 'app/services/notification.service';
import { AiService } from 'app/services/ai.service';
import { IpxaService } from 'app/services/ipxa.service';
import { AiProvider, Config } from 'app/models/config';
import { OAuthService } from 'app/services/oauth.service';
import { ConfirmDialogComponent } from 'app/shared/components/confirm-dialog/confirm-dialog.component';

export interface AuditLogPartOption {
    code: string;
    nameKey: string;
    descKey: string;
}

const HTTP_URL_REGEX = /^https?:\/\/[^\s/$.?#].[^\s]*$/i;
const DNS_HOST_REGEX = /^[a-zA-Z0-9.:_-]+(\s+[a-zA-Z0-9.:_-]+)*$/;
const MAX_PEM_FILE_BYTES = 256 * 1024;

function optionalHttpUrlValidator(): ValidatorFn {
    return (control: AbstractControl): ValidationErrors | null => {
        const raw = (control.value ?? '').toString().trim();
        if (!raw) {
            return null;
        }
        return HTTP_URL_REGEX.test(raw) ? null : { invalidUrl: true };
    };
}

function optionalDnsValidator(): ValidatorFn {
    return (control: AbstractControl): ValidationErrors | null => {
        const raw = (control.value ?? '').toString().trim();
        if (!raw) {
            return null;
        }
        return DNS_HOST_REGEX.test(raw) ? null : { invalidDns: true };
    };
}

function optionalPemValidator(expectedMarker: 'CERTIFICATE' | 'KEY'): ValidatorFn {
    return (control: AbstractControl): ValidationErrors | null => {
        const raw = (control.value ?? '').toString().trim();
        if (!raw) {
            return null;
        }
        const hasBegin = raw.includes('-----BEGIN ');
        const hasEnd = raw.includes('-----END ');
        const matchesType = expectedMarker === 'CERTIFICATE'
            ? raw.includes('CERTIFICATE-----')
            : raw.includes('KEY-----');
        return hasBegin && hasEnd && matchesType ? null : { invalidPem: true };
    };
}

@Component({
    selector: 'app-settings-form',
    standalone: true,
    imports: [
        RouterModule,
        CommonModule,
        ReactiveFormsModule,
        TranslatePipe,
        MatIconModule,
        MatButtonModule,
        MatCardModule,
        MatDialogModule,
        MatProgressBarModule,
        MatInputModule,
        MatTooltipModule,
        MatSelectModule,
        MatSlideToggleModule,
        MatFormFieldModule,
        MatTabsModule,
        TextFieldModule
    ],
    templateUrl: './settings-form.component.html',
    styleUrl: './settings-form.component.css'
})
export class SettingsFormComponent implements OnInit, OnDestroy {
    isLoading = false;
    submitted = false;
    isSubmitting = false;
    isRegeneratingCa = false;
    selectedTabIndex = 0;

    hideCaKey = true;
    hideIndexPassword = true;
    hideDashboardPassword = true;
    hideIpxaKey = true;
    hideAiKey = true;

    aiConnecting = false;
    aiConnected = false;
    aiModels: string[] = ['gemini-2.5-flash'];
    ipxaTesting = false;
    ipxaConnected = false;
    esConnecting = false;
    esConnected = false;
    dashImporting = false;
    dashImported = false;

    private initialSnapshot = '';
    private savedFormValue: any = null;
    private savedAiModels: string[] = ['gemini-2.5-flash'];
    private subscriptions = new Subscription();

    readonly aiProviders: { value: AiProvider; label: string; defaultModel: string }[] = [
        { value: 'gemini', label: 'Google Gemini', defaultModel: 'gemini-2.5-flash' },
        { value: 'groq', label: 'Groq Cloud', defaultModel: 'llama-3.3-70b-versatile' },
        { value: 'openai', label: 'OpenAI', defaultModel: 'gpt-4o-mini' },
    ];

    readonly auditLogPartOptions: AuditLogPartOption[] = [
        { code: 'A', nameKey: 'CONFIG_PAGE.AUDIT_PART_A_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_A_DESC' },
        { code: 'B', nameKey: 'CONFIG_PAGE.AUDIT_PART_B_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_B_DESC' },
        { code: 'C', nameKey: 'CONFIG_PAGE.AUDIT_PART_C_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_C_DESC' },
        { code: 'E', nameKey: 'CONFIG_PAGE.AUDIT_PART_E_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_E_DESC' },
        { code: 'F', nameKey: 'CONFIG_PAGE.AUDIT_PART_F_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_F_DESC' },
        { code: 'H', nameKey: 'CONFIG_PAGE.AUDIT_PART_H_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_H_DESC' },
        { code: 'I', nameKey: 'CONFIG_PAGE.AUDIT_PART_I_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_I_DESC' },
        { code: 'J', nameKey: 'CONFIG_PAGE.AUDIT_PART_J_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_J_DESC' },
        { code: 'K', nameKey: 'CONFIG_PAGE.AUDIT_PART_K_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_K_DESC' },
        { code: 'Z', nameKey: 'CONFIG_PAGE.AUDIT_PART_Z_NAME', descKey: 'CONFIG_PAGE.AUDIT_PART_Z_DESC' },
    ];
    readonly canonicalOrder = ['A', 'B', 'C', 'E', 'F', 'H', 'I', 'J', 'K', 'Z'];

    auditLogPartsControl = new FormControl<string[]>(['A', 'B', 'H', 'F']);

    form = new FormGroup({
        _id: new FormControl<string>(''),
        ca_certificate: new FormControl<string>('', [optionalPemValidator('CERTIFICATE')]),
        ca_private: new FormControl<string>('', [optionalPemValidator('KEY')]),
        acme_directory_url: new FormControl<string>('', [optionalHttpUrlValidator()]),
        dns_resolver: new FormControl<string>('', [optionalDnsValidator()]),
        logging: new FormGroup({
            mode: new FormControl<string>('local'),
            audit_log_parts: new FormControl<string>('ABHF'),
            type: new FormControl<string>('elasticsearch'),
            index_url: new FormControl<string>('', [optionalHttpUrlValidator()]),
            index_username: new FormControl<string>(''),
            index_password: new FormControl<string>(''),
            dashboard_url: new FormControl<string>('', [optionalHttpUrlValidator()]),
            dashboard_username: new FormControl<string>(''),
            dashboard_password: new FormControl<string>(''),
        }),
        purge: new FormGroup({
            enabled: new FormControl<boolean>(false),
            purge_after: new FormControl<number>(1800, {
                validators: [Validators.required, Validators.min(1), Validators.max(3650)]
            })
        }),
        audit: new FormGroup({
            retain_versions: new FormControl<number>(50, {
                validators: [Validators.required, Validators.min(1), Validators.max(1000)]
            })
        }),
        ipxa: new FormGroup({
            enabled: new FormControl<boolean>(false),
            url: new FormControl<string>('', [optionalHttpUrlValidator()]),
            key: new FormControl<string>('')
        }),
        ai: new FormGroup({
            provider: new FormControl<AiProvider>('gemini'),
            api_key: new FormControl<string>(''),
            model: new FormControl<string>('gemini-2.5-flash')
        })
    });

    constructor(
        private notificationService: NotificationService,
        private configService: ConfigService,
        private aiService: AiService,
        private ipxaService: IpxaService,
        private translate: TranslateService,
        private dialog: MatDialog,
        protected oauth: OAuthService,
    ) {}

    get isSuperuser(): boolean {
        return this.oauth.isRole('superuser');
    }

    get hasUnsavedChanges(): boolean {
        if (!this.initialSnapshot || !this.isSuperuser) {
            return false;
        }
        return this.serializeSnapshot(this.form.getRawValue()) !== this.initialSnapshot;
    }

    get hasCaCert(): boolean {
        const ctrl = this.form.get('ca_certificate');
        return Boolean(ctrl?.value?.trim()) && ctrl?.valid === true;
    }

    get hasCaKey(): boolean {
        const ctrl = this.form.get('ca_private');
        return Boolean(ctrl?.value?.trim()) && ctrl?.valid === true;
    }

    get isCaConfigured(): boolean {
        return this.hasCaCert && this.hasCaKey;
    }

    get isCaPartiallyConfigured(): boolean {
        const certFilled = Boolean(this.form.get('ca_certificate')?.value?.trim());
        const keyFilled = Boolean(this.form.get('ca_private')?.value?.trim());
        return (certFilled || keyFilled) && !this.isCaConfigured;
    }

    get isIpxaEnabled(): boolean {
        return Boolean(this.form.get('ipxa.enabled')?.value);
    }

    get isIpxaConfigured(): boolean {
        const urlCtrl = this.form.get('ipxa.url');
        const keyCtrl = this.form.get('ipxa.key');
        return Boolean(urlCtrl?.value?.trim()) && urlCtrl?.valid === true && Boolean(keyCtrl?.value?.trim());
    }

    get isAiConfigured(): boolean {
        return Boolean(this.form.get('ai.api_key')?.value?.trim());
    }

    get selectedAiProviderLabel(): string {
        const provider = this.form.get('ai.provider')?.value;
        return this.aiProviders.find(p => p.value === provider)?.label || 'Google Gemini';
    }

    get hasTab0Errors(): boolean {
        return this.hasControlError('dns_resolver')
            || this.hasControlError('acme_directory_url')
            || this.hasControlError('ca_certificate')
            || this.hasControlError('ca_private');
    }

    get hasTab1Errors(): boolean {
        return this.hasControlError('logging.index_url')
            || this.hasControlError('logging.dashboard_url')
            || (Boolean(this.form.get('purge.enabled')?.value) && this.hasControlError('purge.purge_after'))
            || this.hasControlError('audit.retain_versions');
    }

    get hasTab2Errors(): boolean {
        return this.hasControlError('ipxa.url');
    }

    ngOnInit(): void {
        this.subscriptions.add(
            this.auditLogPartsControl.valueChanges.subscribe(parts => {
                if (parts) {
                    const sorted = [...parts].sort((a, b) => {
                        const idxA = this.canonicalOrder.indexOf(a);
                        const idxB = this.canonicalOrder.indexOf(b);
                        return (idxA === -1 ? 99 : idxA) - (idxB === -1 ? 99 : idxB);
                    }).join('');
                    if (this.form.get('logging.audit_log_parts')?.value !== sorted) {
                        this.form.get('logging.audit_log_parts')?.setValue(sorted);
                        this.form.markAsDirty();
                    }
                }
            })
        );

        this.subscriptions.add(
            this.form.get('ai.provider')!.valueChanges.subscribe(provider => {
                const match = this.aiProviders.find(p => p.value === provider);
                this.aiConnected = false;
                if (match) {
                    this.aiModels = [match.defaultModel];
                    this.form.get('ai.model')?.setValue(match.defaultModel, { emitEvent: false });
                }
            })
        );

        this.subscriptions.add(
            this.form.get('ai.api_key')!.valueChanges.subscribe(() => {
                this.aiConnected = false;
            })
        );

        this.subscriptions.add(
            this.form.get('ipxa.url')!.valueChanges.subscribe(() => {
                this.ipxaConnected = false;
            })
        );

        this.subscriptions.add(
            this.form.get('ipxa.key')!.valueChanges.subscribe(() => {
                this.ipxaConnected = false;
            })
        );

        this.subscriptions.add(
            this.form.get('purge.enabled')!.valueChanges.subscribe(enabled => {
                const purgeAfterCtrl = this.form.get('purge.purge_after');
                if (!enabled && purgeAfterCtrl && (!purgeAfterCtrl.value || purgeAfterCtrl.value < 1)) {
                    purgeAfterCtrl.setValue(30, { emitEvent: false });
                }
            })
        );

        this.loadActiveConfig();
    }

    ngOnDestroy(): void {
        this.subscriptions.unsubscribe();
    }

    loadActiveConfig(): void {
        this.isLoading = true;
        this.configService.getActive().subscribe({
            next: data => {
                this.isLoading = false;
                const c = (data as any)?.config || data || {};
                const rawParts = c.logging?.audit_log_parts || 'ABHF';
                const partsArray = this.parseAuditParts(rawParts);
                const sortedParts = partsArray.join('');

                this.auditLogPartsControl.setValue(partsArray, { emitEvent: false });

                const normalizedValue = {
                    _id: c._id ?? '',
                    ca_certificate: c.ca_certificate ?? '',
                    ca_private: c.ca_private ?? '',
                    acme_directory_url: c.acme_directory_url ?? '',
                    dns_resolver: c.dns_resolver ?? '',
                    logging: c.logging ? {
                        mode: c.logging.mode || 'local',
                        audit_log_parts: sortedParts || 'ABHF',
                        type: c.logging.type || 'elasticsearch',
                        index_url: c.logging.index_url ?? c.logging.url ?? '',
                        index_username: c.logging.index_username ?? c.logging.username ?? '',
                        index_password: c.logging.index_password ?? c.logging.password ?? '',
                        dashboard_url: c.logging.dashboard_url ?? '',
                        dashboard_username: c.logging.dashboard_username ?? '',
                        dashboard_password: c.logging.dashboard_password ?? ''
                    } : {
                        mode: 'local',
                        audit_log_parts: 'ABHF',
                        type: 'elasticsearch',
                        index_url: '',
                        index_username: '',
                        index_password: '',
                        dashboard_url: '',
                        dashboard_username: '',
                        dashboard_password: ''
                    },
                    purge: {
                        enabled: Boolean(c.purge?.enabled),
                        purge_after: c.purge?.purge_after ?? 1800
                    },
                    audit: {
                        retain_versions: c.audit?.retain_versions ?? 50
                    },
                    ipxa: {
                        enabled: (Boolean((c.ipxa?.url || '').trim()) && Boolean((c.ipxa?.key || '').trim()))
                            ? (c.ipxa?.enabled !== undefined && c.ipxa?.enabled !== null
                                ? Boolean(c.ipxa.enabled)
                                : true)
                            : false,
                        url: c.ipxa?.url ?? '',
                        key: c.ipxa?.key ?? ''
                    },
                    ai: c.ai ? {
                        provider: (c.ai.provider as AiProvider) || 'gemini',
                        api_key: c.ai.api_key ?? '',
                        model: c.ai.model || 'gemini-2.5-flash'
                    } : {
                        provider: 'gemini' as AiProvider,
                        api_key: '',
                        model: 'gemini-2.5-flash'
                    }
                };

                this.form.patchValue(normalizedValue, { emitEvent: false });
                const savedModel = normalizedValue.ai.model || 'gemini-2.5-flash';
                this.aiModels = [savedModel];
                this.ipxaConnected = false;
                this.hideCaKey = Boolean(normalizedValue.ca_private.trim());

                this.captureBaseline();

                if (!this.isSuperuser) {
                    this.form.disable({ emitEvent: false });
                    this.auditLogPartsControl.disable({ emitEvent: false });
                } else {
                    this.form.enable({ emitEvent: false });
                    this.auditLogPartsControl.enable({ emitEvent: false });
                }
            },
            error: () => {
                this.isLoading = false;
                this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.ERROR_LOAD'));
            }
        });
    }

    discardChanges(): void {
        if (!this.savedFormValue || !this.isSuperuser) {
            return;
        }
        this.aiModels = [...this.savedAiModels];
        this.form.patchValue(this.savedFormValue, { emitEvent: false });
        const partsArray = this.parseAuditParts(this.savedFormValue.logging?.audit_log_parts || 'ABHF');
        this.auditLogPartsControl.setValue(partsArray, { emitEvent: false });
        this.hideCaKey = Boolean(this.savedFormValue.ca_private?.trim());
        this.aiConnected = false;
        this.ipxaConnected = false;
        this.esConnected = false;
        this.dashImported = false;
        this.submitted = false;
        this.form.markAsPristine();
        this.form.markAsUntouched();
        this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.CHANGES_DISCARDED'));
    }

    connectAiProvider(): void {
        if (this.aiConnecting || !this.isSuperuser) {
            return;
        }
        const provider = (this.form.get('ai.provider')?.value || 'gemini') as AiProvider;
        const apiKey = (this.form.get('ai.api_key')?.value || '').trim();
        if (!apiKey) {
            this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.AI_API_KEY_REQUIRED'));
            return;
        }

        const currentModel = this.form.get('ai.model')?.value || '';
        const defaultModel = this.aiProviders.find(p => p.value === provider)?.defaultModel || 'gemini-2.5-flash';

        this.aiConnecting = true;
        this.aiConnected = false;
        this.aiService.listModels(provider, apiKey).subscribe({
            next: (models: string[]) => {
                this.aiConnecting = false;
                this.aiModels = models && models.length > 0 ? models : [defaultModel];
                if (currentModel && this.aiModels.includes(currentModel)) {
                    this.form.get('ai.model')?.setValue(currentModel);
                } else if (this.aiModels.includes(defaultModel)) {
                    this.form.get('ai.model')?.setValue(defaultModel);
                } else {
                    this.form.get('ai.model')?.setValue(this.aiModels[0]);
                }
                this.aiConnected = true;
                this.form.markAsDirty();
                this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.AI_CONNECT_SUCCESS'));
            },
            error: () => {
                this.aiConnecting = false;
                this.aiConnected = false;
                this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.AI_CONNECT_ERROR'));
            }
        });
    }

    testIpxaConnection(): void {
        if (this.ipxaTesting || !this.isSuperuser) {
            return;
        }
        const urlCtrl = this.form.get('ipxa.url');
        const url = (urlCtrl?.value || '').trim();
        const key = (this.form.get('ipxa.key')?.value || '').trim();
        if (!url || urlCtrl?.invalid) {
            urlCtrl?.markAsTouched();
            this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.ERR_INVALID_URL'));
            return;
        }

        this.ipxaTesting = true;
        this.ipxaConnected = false;
        this.ipxaService.testConnection(url, key).subscribe({
            next: () => {
                this.ipxaTesting = false;
                this.ipxaConnected = true;
                this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.IPXA_TEST_SUCCESS'));
            },
            error: (err) => {
                this.ipxaTesting = false;
                this.ipxaConnected = false;
                const msgKey = err?.error?.message === 'IPXA_AUTH_ERROR'
                    ? 'CONFIG_PAGE.IPXA_TEST_AUTH_ERROR'
                    : 'CONFIG_PAGE.IPXA_TEST_ERROR';
                this.notificationService.openSnackBar(this.translate.instant(msgKey));
            }
        });
    }

    connectElasticsearch(): void {
        if (this.esConnecting || !this.isSuperuser) {
            return;
        }
        const urlCtrl = this.form.get('logging.index_url');
        const url = (urlCtrl?.value || '').trim();
        if (!url || urlCtrl?.invalid) {
            urlCtrl?.markAsTouched();
            this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.ERR_INVALID_URL'));
            return;
        }

        this.esConnecting = true;
        this.esConnected = false;
        const loggingPayload = this.form.get('logging')?.getRawValue() || {};
        this.configService.connectElasticsearch(loggingPayload).subscribe({
            next: () => {
                this.esConnecting = false;
                this.esConnected = true;
                this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.ES_CONNECT_SUCCESS'));
            },
            error: (err) => {
                this.esConnecting = false;
                this.esConnected = false;
                const msgKey = err?.error?.message === 'ELASTICSEARCH_AUTH_ERROR'
                    ? 'CONFIG_PAGE.ES_CONNECT_AUTH_ERROR'
                    : 'CONFIG_PAGE.ES_CONNECT_ERROR';
                this.notificationService.openSnackBar(this.translate.instant(msgKey));
            }
        });
    }

    importDashboards(): void {
        if (this.dashImporting || !this.isSuperuser) {
            return;
        }
        const urlCtrl = this.form.get('logging.dashboard_url');
        const url = (urlCtrl?.value || '').trim();
        if (!url || urlCtrl?.invalid) {
            urlCtrl?.markAsTouched();
            this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.ERR_INVALID_URL'));
            return;
        }

        this.dashImporting = true;
        this.dashImported = false;
        const loggingPayload = this.form.get('logging')?.getRawValue() || {};
        this.configService.importDashboards(loggingPayload).subscribe({
            next: () => {
                this.dashImporting = false;
                this.dashImported = true;
                this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.DASHBOARD_IMPORT_SUCCESS'));
            },
            error: (err) => {
                this.dashImporting = false;
                this.dashImported = false;
                const msgKey = err?.error?.message === 'DASHBOARD_AUTH_ERROR'
                    ? 'CONFIG_PAGE.DASHBOARD_IMPORT_AUTH_ERROR'
                    : 'CONFIG_PAGE.DASHBOARD_IMPORT_ERROR';
                this.notificationService.openSnackBar(this.translate.instant(msgKey));
            }
        });
    }

    onPemFileSelected(event: Event, controlName: 'ca_certificate' | 'ca_private'): void {
        const input = event.target as HTMLInputElement;
        const file = input?.files?.[0];
        if (!file || !this.isSuperuser) {
            return;
        }

        if (file.size > MAX_PEM_FILE_BYTES) {
            this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.PEM_FILE_TOO_LARGE'));
            input.value = '';
            return;
        }

        const reader = new FileReader();
        reader.onload = () => {
            const content = typeof reader.result === 'string' ? reader.result.trim() : '';
            const control = this.form.get(controlName);
            if (control) {
                control.setValue(content);
                control.markAsTouched();
                control.markAsDirty();
                this.form.markAsDirty();
                if (controlName === 'ca_private') {
                    this.hideCaKey = false;
                }
                if (control.valid) {
                    this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.PEM_IMPORT_SUCCESS'));
                } else {
                    this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.PEM_IMPORT_INVALID'));
                }
            }
            input.value = '';
        };
        reader.onerror = () => {
            this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.PEM_IMPORT_INVALID'));
            input.value = '';
        };
        reader.readAsText(file);
    }

    copyCaCertificate(): void {
        const cert = (this.form.get('ca_certificate')?.value || '').trim();
        if (!cert || !navigator?.clipboard) {
            return;
        }
        navigator.clipboard.writeText(cert).then(() => {
            this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.COPIED_TO_CLIPBOARD'));
        });
    }

    clearPemField(controlName: 'ca_certificate' | 'ca_private'): void {
        if (!this.isSuperuser) {
            return;
        }
        const control = this.form.get(controlName);
        if (control) {
            control.setValue('');
            control.markAsDirty();
            control.markAsTouched();
            if (controlName === 'ca_private') {
                this.hideCaKey = false;
            }
        }
    }

    toggleCaKeyVisibility(): void {
        this.hideCaKey = !this.hideCaKey;
    }

    regenerateCa(): void {
        if (!this.isSuperuser || this.isRegeneratingCa || this.isSubmitting) {
            return;
        }

        const dialogRef = this.dialog.open(ConfirmDialogComponent, {
            data: {
                title: this.translate.instant('CONFIG_PAGE.REGENERATE_CA_CONFIRM_TITLE'),
                message: this.translate.instant('CONFIG_PAGE.REGENERATE_CA_CONFIRM_MSG'),
                icon: 'autorenew',
                color: 'warn',
            },
        });

        dialogRef.afterClosed().subscribe((confirmed: boolean) => {
            if (!confirmed) {
                return;
            }
            this.isRegeneratingCa = true;
            this.configService.regenerateCa().subscribe({
                next: (updated: Config) => {
                    this.isRegeneratingCa = false;
                    const caCert = updated?.ca_certificate ?? '';
                    const caKey = updated?.ca_private ?? '';
                    this.form.patchValue(
                        { ca_certificate: caCert, ca_private: caKey },
                        { emitEvent: false }
                    );
                    if (this.savedFormValue) {
                        this.savedFormValue = {
                            ...this.savedFormValue,
                            ca_certificate: caCert,
                            ca_private: caKey,
                        };
                        this.initialSnapshot = this.serializeSnapshot(this.savedFormValue);
                    }
                    this.hideCaKey = Boolean(caKey.trim());
                    this.notificationService.openSnackBar(
                        this.translate.instant('CONFIG_PAGE.REGENERATE_CA_SUCCESS')
                    );
                },
                error: (err: any) => {
                    this.isRegeneratingCa = false;
                    this.notificationService.openErrorSnackBar(err?.error || err);
                },
            });
        });
    }

    onSubmit(): void {
        if (!this.isSuperuser || this.isSubmitting) {
            return;
        }

        this.submitted = true;
        this.form.markAllAsTouched();

        if (!this.form.get('purge.enabled')?.value) {
            const purgeAfter = this.form.get('purge.purge_after');
            if (purgeAfter && purgeAfter.invalid) {
                purgeAfter.setValue(30, { emitEvent: false });
            }
        }

        const ipxaUrl = (this.form.get('ipxa.url')?.value || '').trim();
        const ipxaKey = (this.form.get('ipxa.key')?.value || '').trim();
        if (this.form.get('ipxa.enabled')?.value && (!ipxaUrl || !ipxaKey)) {
            this.form.get('ipxa.enabled')?.setValue(false, { emitEvent: false });
        }

        if (this.form.invalid) {
            if (this.hasTab0Errors) {
                this.selectedTabIndex = 0;
            } else if (this.hasTab1Errors) {
                this.selectedTabIndex = 1;
            } else if (this.hasTab2Errors) {
                this.selectedTabIndex = 2;
            }
            this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.VALIDATION_ERROR'));
            return;
        }

        this.isSubmitting = true;
        const formData = this.form.getRawValue() as unknown as Config;
        this.configService.update(formData._id, formData).subscribe({
            next: () => {
                this.isSubmitting = false;
                this.submitted = false;
                this.hideCaKey = Boolean(this.form.get('ca_private')?.value?.trim());
                this.captureBaseline();
                this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.SUCCESS_SAVE'));
            },
            error: () => {
                this.isSubmitting = false;
                this.notificationService.openSnackBar(this.translate.instant('CONFIG_PAGE.ERROR_SAVE'));
            }
        });
    }

    setAuditLogPreset(preset: string): void {
        if (!this.isSuperuser) {
            return;
        }
        const parts = this.parseAuditParts(preset);
        this.auditLogPartsControl.setValue(parts);
        this.form.get('logging.audit_log_parts')?.setValue(parts.join(''));
        this.form.markAsDirty();
    }

    isAuditPresetActive(preset: string): boolean {
        return this.form.get('logging.audit_log_parts')?.value === preset;
    }

    selectTab(index: number): void {
        this.selectedTabIndex = index;
    }

    private hasControlError(path: string): boolean {
        const ctrl = this.form.get(path);
        return Boolean(ctrl && ctrl.invalid && (ctrl.touched || ctrl.dirty || this.submitted));
    }

    private parseAuditParts(rawParts: string): string[] {
        const parts = (rawParts || 'ABHF')
            .toUpperCase()
            .split('')
            .filter((ch: string) => this.canonicalOrder.includes(ch));
        const unique = Array.from(new Set(parts));
        return unique.sort((a, b) => this.canonicalOrder.indexOf(a) - this.canonicalOrder.indexOf(b));
    }

    private captureBaseline(): void {
        const raw = this.form.getRawValue();
        this.savedFormValue = JSON.parse(JSON.stringify(raw));
        this.savedAiModels = [...this.aiModels];
        this.initialSnapshot = this.serializeSnapshot(raw);
        this.form.markAsPristine();
        this.form.markAsUntouched();
    }

    private serializeSnapshot(val: any): string {
        return JSON.stringify(val);
    }
}
