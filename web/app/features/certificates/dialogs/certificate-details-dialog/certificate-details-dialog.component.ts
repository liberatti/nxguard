import { Component, Inject, OnInit } from '@angular/core';
import { DatePipe } from '@angular/common';
import { Clipboard, ClipboardModule } from '@angular/cdk/clipboard';
import { MatButtonModule } from '@angular/material/button';
import {
    MAT_DIALOG_DATA,
    MatDialogActions,
    MatDialogContent,
    MatDialogRef,
    MatDialogTitle,
} from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Certificate } from 'app/models/certificate';
import { CertificateService } from 'app/services/certificate.service';
import { NotificationService } from 'app/services/notification.service';

export interface CertificateDetailsDialogData {
    certificate: Certificate;
}

@Component({
    selector: 'app-certificate-details-dialog',
    standalone: true,
    imports: [
        DatePipe,
        ClipboardModule,
        MatButtonModule,
        MatDialogTitle,
        MatDialogContent,
        MatDialogActions,
        MatIconModule,
        MatProgressSpinnerModule,
        MatTooltipModule,
        TranslatePipe,
    ],
    templateUrl: './certificate-details-dialog.component.html',
    styleUrl: './certificate-details-dialog.component.css',
})
export class CertificateDetailsDialogComponent implements OnInit {
    certificate: Certificate;
    loading = false;

    constructor(
        @Inject(MAT_DIALOG_DATA) public data: CertificateDetailsDialogData,
        private dialogRef: MatDialogRef<CertificateDetailsDialogComponent>,
        private certificateService: CertificateService,
        private clipboard: Clipboard,
        private notificationService: NotificationService,
        private translateService: TranslateService,
    ) {
        this.certificate = data.certificate;
    }

    ngOnInit(): void {
        if (!this.certificate?._id) {
            return;
        }
        if (!this.certificate.metadata) {
            this.loading = true;
        }
        this.certificateService.getById(this.certificate._id).subscribe({
            next: (fresh) => {
                this.loading = false;
                if (fresh) {
                    this.certificate = fresh;
                }
            },
            error: () => {
                this.loading = false;
            },
        });
    }

    get isValid(): boolean {
        return this.certificate?.status === 'VALID';
    }

    get subjects(): string[] {
        const raw: any = this.certificate?.subjects;
        if (Array.isArray(raw)) {
            return raw.filter(Boolean);
        }
        if (typeof raw === 'string') {
            try {
                let parsed = JSON.parse(raw);
                if (typeof parsed === 'string') {
                    parsed = JSON.parse(parsed);
                }
                return Array.isArray(parsed) ? parsed.filter(Boolean) : [];
            } catch {
                return raw
                    .replace(/^\[|\]$/g, '')
                    .split(',')
                    .map((s) => s.trim().replace(/^"|"$/g, ''))
                    .filter(Boolean);
            }
        }
        return [];
    }

    get remainingDays(): number | null {
        const raw = this.certificate?.not_after;
        if (!raw) {
            return null;
        }
        const target = new Date(raw).getTime();
        if (Number.isNaN(target)) {
            return null;
        }
        const diffMs = target - Date.now();
        return Math.ceil(diffMs / (1000 * 60 * 60 * 24));
    }

    get absoluteRemainingDays(): number {
        const days = this.remainingDays;
        return days === null ? 0 : Math.abs(days);
    }

    get publicKeyLabel(): string {
        const meta = this.certificate?.metadata;
        if (!meta?.key_type) {
            return '-';
        }
        return meta.key_size ? `${meta.key_type} · ${meta.key_size} bits` : meta.key_type;
    }

    get hasMetadata(): boolean {
        const meta = this.certificate?.metadata;
        return !!meta && Object.keys(meta).length > 0;
    }

    copyFingerprint(): void {
        const fp = this.certificate?.metadata?.fingerprint_sha256;
        if (!fp) {
            return;
        }
        this.clipboard.copy(fp);
        this.notificationService.openSnackBar(
            this.translateService.instant('CERTIFICATE.DETAILS.FINGERPRINT_COPIED')
        );
    }

    onClose(): void {
        this.dialogRef.close();
    }
}
