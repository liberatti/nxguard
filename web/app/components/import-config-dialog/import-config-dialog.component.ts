import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogActions, MatDialogContent, MatDialogRef } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ConfigService } from '../../services/config.service';
import { NotificationService } from '../../services/notification.service';

@Component({
    selector: 'app-import-config-dialog',
    standalone: true,
    imports: [
        CommonModule,
        MatButtonModule,
        MatDialogContent,
        MatDialogActions,
        MatIconModule,
        MatTooltipModule,
        TranslatePipe,
    ],
    templateUrl: './import-config-dialog.component.html',
    styleUrl: './import-config-dialog.component.css',
})
export class ImportConfigDialogComponent {
    selectedFile: File | null = null;
    restoreReady = true;

    constructor(
        public dialogRef: MatDialogRef<ImportConfigDialogComponent>,
        private configService: ConfigService,
        private notificationService: NotificationService,
        private translate: TranslateService
    ) {}

    onFileSelected(event: Event): void {
        const input = event.target as HTMLInputElement;
        const file = input.files && input.files.length > 0 ? input.files[0] : null;
        this.selectedFile = file;
        if (this.selectedFile) {
            const isJson =
                this.selectedFile.name.toLowerCase().endsWith('.json') ||
                this.selectedFile.type === 'application/json';
            if (!isJson) {
                this.notificationService.openSnackBar(
                    this.translate.instant('CONFIG_AUDIT.IMPORT_ONLY_JSON')
                );
                this.selectedFile = null;
            }
        }
    }

    clearSelectedFile(event?: Event): void {
        if (event) {
            event.stopPropagation();
            event.preventDefault();
        }
        this.selectedFile = null;
    }

    formatFileSize(bytes?: number): string {
        if (!bytes) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    onSubmit(): void {
        if (!this.selectedFile) {
            this.notificationService.openSnackBar(
                this.translate.instant('CONFIG_AUDIT.IMPORT_SELECT_FILE')
            );
            return;
        }
        const formData = new FormData();
        formData.append('file', this.selectedFile, this.selectedFile.name);
        this.restoreReady = false;

        this.configService.uploadConfig(formData).subscribe({
            next: () => {
                this.restoreReady = true;
                this.notificationService.openSnackBar(
                    this.translate.instant('CONFIG_AUDIT.IMPORT_SUCCESS')
                );
                this.dialogRef.close(true);
            },
            error: () => {
                this.restoreReady = true;
                this.notificationService.openSnackBar(
                    this.translate.instant('CONFIG_AUDIT.IMPORT_ERROR')
                );
            },
        });
    }

    onDismiss(): void {
        this.dialogRef.close(false);
    }
}
