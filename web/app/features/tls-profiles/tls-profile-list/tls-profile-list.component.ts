import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatMenuModule } from '@angular/material/menu';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Router, RouterModule } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { DefaultPageMeta, PageMeta } from 'app/models/shared';
import { TlsProfile, TlsSecurityLevel } from 'app/models/tls-profile';
import { NotificationService } from 'app/services/notification.service';
import { OAuthService } from 'app/services/oauth.service';
import { TlsProfileService } from 'app/services/tls-profile.service';
import { ConfirmDialogComponent } from 'app/shared/components/confirm-dialog/confirm-dialog.component';

@Component({
    selector: 'app-tls-profile-list',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        RouterModule,
        TranslatePipe,
        MatButtonModule,
        MatCardModule,
        MatChipsModule,
        MatFormFieldModule,
        MatIconModule,
        MatInputModule,
        MatMenuModule,
        MatPaginatorModule,
        MatProgressBarModule,
        MatSelectModule,
        MatTableModule,
        MatTooltipModule,
    ],
    templateUrl: './tls-profile-list.component.html',
    styleUrl: './tls-profile-list.component.css',
})
export class TlsProfileListComponent implements OnInit {
    displayedColumns: string[] = [
        'security_level',
        'name',
        'protocols',
        'ciphers',
        'in_use',
        'action',
    ];
    dataSource: MatTableDataSource<TlsProfile>;
    pagination: PageMeta;
    searchQuery = '';
    securityLevelFilter = '';
    typeFilter = '';
    inUseFilter = '';
    isLoading = false;

    securityLevels: TlsSecurityLevel[] = [
        'modern',
        'strict',
        'recommended',
        'compatible',
        'legacy',
    ];

    constructor(
        private tlsProfileService: TlsProfileService,
        private notificationService: NotificationService,
        private confirmDialog: MatDialog,
        private translateService: TranslateService,
        private router: Router,
        protected oauth: OAuthService,
    ) {
        this.dataSource = new MatTableDataSource<TlsProfile>();
        this.pagination = new DefaultPageMeta();
    }

    ngOnInit(): void {
        this.updateGridTable();
    }

    applyFilter(): void {
        this.pagination.page = 1;
        this.updateGridTable();
    }

    clearFilter(): void {
        this.searchQuery = '';
        this.applyFilter();
    }

    clearAllFilters(): void {
        this.searchQuery = '';
        this.securityLevelFilter = '';
        this.typeFilter = '';
        this.inUseFilter = '';
        this.applyFilter();
    }

    get hasActiveFilters(): boolean {
        return !!(
            this.searchQuery.trim() ||
            this.securityLevelFilter ||
            this.typeFilter ||
            this.inUseFilter
        );
    }

    updateGridTable(): void {
        this.isLoading = true;
        this.tlsProfileService
            .searchFiltered(this.pagination, this.searchQuery, {
                security_level: this.securityLevelFilter || undefined,
                builtin: this.typeFilter || undefined,
                in_use: this.inUseFilter || undefined,
            })
            .subscribe({
                next: (res) => {
                    this.isLoading = false;
                    if (res?.metadata) {
                        this.dataSource.data = res.data || [];
                        this.pagination.total_elements = res.metadata.total_elements;
                    } else {
                        this.dataSource.data = [];
                        this.pagination.total_elements = 0;
                    }
                },
                error: () => {
                    this.isLoading = false;
                    this.dataSource.data = [];
                    this.pagination.total_elements = 0;
                },
            });
    }

    nextPage(event: PageEvent): void {
        this.pagination.page = event.pageIndex + 1;
        this.pagination.per_page = event.pageSize;
        this.updateGridTable();
    }

    getSecurityIcon(level?: string): string {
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

    onClone(profile: TlsProfile): void {
        if (!profile._id) {
            return;
        }
        this.router.navigate(['/tls-profiles/add'], {
            queryParams: { clone: profile._id },
        });
    }

    onRemove(profile: TlsProfile): void {
        if (profile.builtin || !profile._id) {
            return;
        }
        const title = this.translateService.instant('TLS_PROFILE.DELETE_CONFIRM_TITLE');
        const message = this.translateService.instant('TLS_PROFILE.DELETE_CONFIRM_MSG', {
            name: profile.name,
        });
        const dialogRef = this.confirmDialog.open(ConfirmDialogComponent, {
            data: { title, message },
        });

        dialogRef.afterClosed().subscribe((result) => {
            if (result && profile._id) {
                this.tlsProfileService.removeById(String(profile._id)).subscribe({
                    next: () => {
                        this.updateGridTable();
                        this.notificationService.openSnackBar(
                            this.translateService.instant('TLS_PROFILE.DELETED_SUCCESS')
                        );
                    },
                    error: (err) => {
                        const code = err?.status;
                        const msgKey =
                            code === 406
                                ? 'TLS_PROFILE.ERROR_IN_USE'
                                : 'TLS_PROFILE.ERROR_DELETE';
                        this.notificationService.openSnackBar(
                            this.translateService.instant(msgKey)
                        );
                    },
                });
            }
        });
    }
}
