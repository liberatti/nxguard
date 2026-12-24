import { CommonModule } from '@angular/common';
import { Component, Inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import {
    MAT_DIALOG_DATA,
    MatDialogActions,
    MatDialogContent,
    MatDialogRef,
} from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe } from '@ngx-translate/core';

@Component({
    selector: 'app-confirm-dialog',
    templateUrl: './confirm-dialog.component.html',
    styleUrl: './confirm-dialog.component.css',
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
})
export class ConfirmDialogComponent {
    title: string;
    message: string;
    icon: string;
    confirmText?: string;
    cancelText?: string;
    color: 'warn' | 'primary';

    constructor(
        public dialogRef: MatDialogRef<ConfirmDialogComponent>,
        @Inject(MAT_DIALOG_DATA) public data: ConfirmDialogModel
    ) {
        this.title = data.title;
        this.message = data.message;
        this.icon = data.icon || 'warning_amber';
        this.confirmText = data.confirmText;
        this.cancelText = data.cancelText;
        this.color = data.color || 'warn';
    }

    onConfirm(): void {
        this.dialogRef.close(true);
    }

    onDismiss(): void {
        this.dialogRef.close(false);
    }
}

export class ConfirmDialogModel {
    constructor(
        public title: string,
        public message: string,
        public icon?: string,
        public confirmText?: string,
        public cancelText?: string,
        public color?: 'warn' | 'primary'
    ) {}
}
