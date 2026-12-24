import { CommonModule } from '@angular/common';
import { Component, Inject, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogActions, MatDialogContent, MatDialogRef } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatRadioModule } from '@angular/material/radio';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe } from '@ngx-translate/core';

import { ConfigService } from 'app/services/config.service';
import { NotificationService } from 'app/services/notification.service';

export type ConfigExportMode = 'basic' | 'with_data';

export interface ExportConfigDialogData {
    scn: string;
}

export interface ExportSummary {
    scn: string;
    has_config: boolean;
    services: number;
    routes: number;
    upstreams: number;
    sensors: number;
    certificates: number;
    categories: number;
    rules: number;
    user_categories: number;
    user_rules: number;
}

export interface ExportEntityStat {
    key: string;
    icon: string;
    labelKey: string;
    count: number;
    subCount?: number;
    subLabelKey?: string;
}

@Component({
    selector: 'app-export-config-dialog',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        MatButtonModule,
        MatDialogContent,
        MatDialogActions,
        MatIconModule,
        MatProgressBarModule,
        MatRadioModule,
        MatTooltipModule,
        TranslatePipe,
    ],
    templateUrl: './export-config-dialog.component.html',
    styleUrl: './export-config-dialog.component.css',
})
export class ExportConfigDialogComponent implements OnInit {
    private readonly configService = inject(ConfigService);
    private readonly notificationService = inject(NotificationService);

    readonly scn: string;
    readonly mode = signal<ConfigExportMode>('basic');
    readonly summary = signal<ExportSummary | null>(null);
    readonly isLoadingSummary = signal<boolean>(true);
    readonly isDownloading = signal<boolean>(false);

    readonly stats = computed<ExportEntityStat[]>(() => {
        const s = this.summary();
        const isWithData = this.mode() === 'with_data';
        return [
            {
                key: 'config',
                icon: 'tune',
                labelKey: 'CONFIG_AUDIT.EXPORT_ENTITY_CONFIG',
                count: s?.has_config ? 1 : 0,
            },
            {
                key: 'services',
                icon: 'dns',
                labelKey: 'CONFIG_AUDIT.EXPORT_ENTITY_SERVICES',
                count: s?.services ?? 0,
                subCount: s?.routes ?? 0,
                subLabelKey: 'CONFIG_AUDIT.EXPORT_ENTITY_ROUTES',
            },
            {
                key: 'upstreams',
                icon: 'hub',
                labelKey: 'CONFIG_AUDIT.EXPORT_ENTITY_UPSTREAMS',
                count: s?.upstreams ?? 0,
            },
            {
                key: 'sensors',
                icon: 'security',
                labelKey: 'CONFIG_AUDIT.EXPORT_ENTITY_SENSORS',
                count: s?.sensors ?? 0,
            },
            {
                key: 'certificates',
                icon: 'verified_user',
                labelKey: 'CONFIG_AUDIT.EXPORT_ENTITY_CERTIFICATES',
                count: s?.certificates ?? 0,
            },
            {
                key: 'categories',
                icon: 'rule',
                labelKey: 'CONFIG_AUDIT.EXPORT_ENTITY_CATEGORIES',
                count: isWithData ? (s?.categories ?? 0) : (s?.user_categories ?? 0),
                subCount: isWithData ? (s?.rules ?? 0) : (s?.user_rules ?? 0),
                subLabelKey: 'CONFIG_AUDIT.EXPORT_ENTITY_RULES',
            },
        ];
    });

    constructor(
        @Inject(MAT_DIALOG_DATA) public data: ExportConfigDialogData,
        public dialogRef: MatDialogRef<ExportConfigDialogComponent>
    ) {
        this.scn = data.scn;
    }

    ngOnInit(): void {
        this.isLoadingSummary.set(true);
        this.configService.getExportSummary(this.scn).subscribe({
            next: (res: ExportSummary) => {
                this.summary.set(res);
                this.isLoadingSummary.set(false);
            },
            error: (err: any) => {
                this.isLoadingSummary.set(false);
                this.notificationService.openErrorSnackBar(err?.error || err);
            },
        });
    }

    onDownload(): void {
        const selectedMode = this.mode();
        this.isDownloading.set(true);
        this.configService.getVersionDiff(this.scn, undefined, selectedMode).subscribe({
            next: (diff: any) => {
                this.isDownloading.set(false);
                const payload = diff?.target?.raw_data || {};
                const suffix = selectedMode === 'with_data' ? 'with-data' : 'basic';
                const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `nxguard-config-${this.scn}-${suffix}.json`;
                a.click();
                window.URL.revokeObjectURL(url);
                this.dialogRef.close(true);
            },
            error: (err: any) => {
                this.isDownloading.set(false);
                this.notificationService.openErrorSnackBar(err?.error || err);
            },
        });
    }

    onDismiss(): void {
        this.dialogRef.close(false);
    }
}
