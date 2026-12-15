import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogActions, MatDialogContent, MatDialogRef } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe } from '@ngx-translate/core';
import { environment } from 'environments/environment';

@Component({
    selector: 'app-about-dialog',
    templateUrl: './about-dialog.component.html',
    styleUrl: './about-dialog.component.css',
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
export class AboutDialogComponent {
    version: string = environment.version;

    constructor(public dialogRef: MatDialogRef<AboutDialogComponent>) {}

    onDismiss(): void {
        this.dialogRef.close(false);
    }
}