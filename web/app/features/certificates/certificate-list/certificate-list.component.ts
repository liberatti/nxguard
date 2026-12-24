import {Component, OnInit} from '@angular/core';
import {MatTableDataSource, MatTableModule} from '@angular/material/table';
import {MatPaginatorModule, PageEvent} from '@angular/material/paginator';
import {MatDialog} from '@angular/material/dialog';
import {TranslatePipe, TranslateService} from '@ngx-translate/core';
import {DefaultPageMeta, PageMeta} from 'app/models/shared';
import {ConfirmDialogComponent} from 'app/shared/components/confirm-dialog/confirm-dialog.component';
import {CertificateDetailsDialogComponent} from 'app/features/certificates/dialogs/certificate-details-dialog/certificate-details-dialog.component';
import {Certificate} from 'app/models/certificate';
import {CertificateService} from 'app/services/certificate.service';
import {NotificationService} from 'app/services/notification.service';
import {CommonModule} from '@angular/common';
import {ReactiveFormsModule, FormsModule} from '@angular/forms';
import {MatMomentDateModule} from '@angular/material-moment-adapter';
import {MatButtonModule} from '@angular/material/button';
import {MatCardModule} from '@angular/material/card';
import {MatChipsModule} from '@angular/material/chips';
import {MatFormFieldModule} from '@angular/material/form-field';
import {MatIconModule} from '@angular/material/icon';
import {MatInputModule} from '@angular/material/input';
import {MatListModule} from '@angular/material/list';
import {MatMenuModule} from '@angular/material/menu';
import {MatProgressBarModule} from '@angular/material/progress-bar';
import {MatSelectModule} from '@angular/material/select';
import {MatSidenavModule} from '@angular/material/sidenav';
import {MatSortModule} from '@angular/material/sort';
import {MatTooltipModule} from '@angular/material/tooltip';
import {RouterModule} from '@angular/router';
import {OAuthService} from "app/services/oauth.service";

@Component({
    selector: 'app-certificate-list',
    standalone: true,
    imports: [RouterModule, CommonModule,
        FormsModule, ReactiveFormsModule, TranslatePipe,
        MatMomentDateModule,
        MatSidenavModule, MatIconModule, MatButtonModule,
        MatListModule, MatCardModule, MatProgressBarModule, MatInputModule,
        MatTableModule, MatMenuModule, MatSortModule,
        MatTooltipModule, MatSelectModule, MatPaginatorModule,
        MatFormFieldModule, MatChipsModule],
    templateUrl: './certificate-list.component.html',
    styleUrl: './certificate-list.component.css'
})

export class CertificateListComponent implements OnInit {

    certificateDC: string[] = ['status', 'name', 'provider', 'subjects', 'in_use', 'force_renew', 'action'];
    certificateDS: MatTableDataSource<Certificate>;
    certificatePA: PageMeta;
    searchQuery: string = '';
    statusFilter: string = '';
    inUseFilter: string = '';
    isLoading: boolean = false;

    constructor(
        private notificationService: NotificationService,
        private certificateService: CertificateService,
        private confirmDialog: MatDialog,
        private translateService: TranslateService,
        protected oauth: OAuthService,
    ) {
        this.certificateDS = new MatTableDataSource<Certificate>;
        this.certificatePA = new DefaultPageMeta()
    }

    ngOnInit(): void {
        this.updateGridTable();
    }

    applyFilter(): void {
        this.certificatePA.page = 1;
        this.updateGridTable();
    }

    clearFilter(): void {
        this.searchQuery = '';
        this.applyFilter();
    }

    clearAllFilters(): void {
        this.searchQuery = '';
        this.statusFilter = '';
        this.inUseFilter = '';
        this.applyFilter();
    }

    get hasActiveFilters(): boolean {
        return !!(this.searchQuery.trim() || this.statusFilter || this.inUseFilter);
    }

    updateGridTable() {
        this.isLoading = true;
        this.certificateService.searchFiltered(this.certificatePA, this.searchQuery, {
            status: this.statusFilter || undefined,
            in_use: this.inUseFilter || undefined,
        }).subscribe({
            next: (data) => {
                this.isLoading = false;
                if (data.metadata) {
                    this.certificateDS.data = data.data;
                    this.certificatePA.total_elements = data.metadata.total_elements;
                } else {
                    this.certificateDS.data = [];
                    this.certificatePA.total_elements = 0;
                }
            },
            error: () => {
                this.isLoading = false;
                this.certificateDS.data = [];
                this.certificatePA.total_elements = 0;
            }
        });
    }

    nextPage(event: PageEvent) {
        this.certificatePA.page = event.pageIndex + 1;
        this.certificatePA.per_page = event.pageSize;
        this.updateGridTable();
    }

    onSave() {
        this.certificateService.get(this.certificatePA).subscribe(data => {
            this.certificateDS.data = data.data;
            this.certificatePA.total_elements = data.metadata.total_elements;
        });
    }

    onRemove(dto: Certificate) {
        const dialogRef = this.confirmDialog.open(ConfirmDialogComponent, {
            data: {title: "Confirm Certificate removal ", message: "Remove " + dto.name},
        });

        dialogRef.afterClosed().subscribe(result => {
            // accepted
            if (result && dto._id) {
                this.certificateService.removeById(dto._id).subscribe(data => {
                    this.updateGridTable();
                    this.notificationService.openSnackBar('Certificate removed');
                });
            }
        });
    }

    openDetailsDialog(element: Certificate): void {
        this.confirmDialog.open(CertificateDetailsDialogComponent, {
            data: { certificate: element },
            width: '640px',
            maxWidth: '95vw',
        });
    }

    onCertificateRenew(hostname_id: string) {
        this.certificateService.getById(hostname_id).subscribe(data => {
            let h = data as Certificate;
            let ph = {
                _id: h._id,
                force_renew: true
            } as Certificate;
            this.certificateService.patch(hostname_id, ph).subscribe(data => {
                this.updateGridTable();
                this.notificationService.openSnackBar(this.translateService.instant('CERTIFICATE.RENEW_SCHEDULED'));
            });
        });
    }

    getSubjects(subjects: any): string[] {
        if (Array.isArray(subjects)) return subjects;
        if (typeof subjects === 'string') {
            try {
                let parsed = JSON.parse(subjects);
                if (typeof parsed === 'string') {
                    parsed = JSON.parse(parsed);
                }
                return Array.isArray(parsed) ? parsed : [parsed];
            } catch {
                return subjects.replace(/^\[|\]$/g, '').split(',').map(s => s.trim().replace(/^"|"$/g, '')).filter(Boolean);
            }
        }
        return [];
    }
}
