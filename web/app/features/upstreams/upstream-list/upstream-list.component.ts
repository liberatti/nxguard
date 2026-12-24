import {Component, OnInit} from '@angular/core';
import {MatTableDataSource, MatTableModule} from '@angular/material/table';
import {MatPaginatorModule, PageEvent} from '@angular/material/paginator';
import {MatDialog} from '@angular/material/dialog';
import {CommonModule} from '@angular/common';
import {FormsModule, ReactiveFormsModule} from '@angular/forms';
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
import {TranslatePipe, TranslateService} from '@ngx-translate/core';
import {ConfirmDialogComponent} from 'app/shared/components/confirm-dialog/confirm-dialog.component';
import {UpstreamStatesDialogComponent} from 'app/features/upstreams/dialogs/upstream-states-dialog/upstream-states-dialog.component';
import {Upstream} from 'app/models/upstream';
import {UpstreamService} from 'app/services/upstream.service';
import {NotificationService} from 'app/services/notification.service';
import {DefaultPageMeta} from 'app/models/shared';
import {OAuthService} from "app/services/oauth.service";

@Component({
    selector: 'app-upstream-list',
    standalone: true,
    imports: [RouterModule, CommonModule,
        FormsModule,
        ReactiveFormsModule, TranslatePipe,
        MatMomentDateModule,
        MatSidenavModule, MatIconModule, MatButtonModule,
        MatListModule, MatCardModule, MatProgressBarModule, MatInputModule,
        MatTableModule, MatMenuModule, MatSortModule,
        MatTooltipModule, MatSelectModule, MatPaginatorModule,
        MatFormFieldModule, MatChipsModule],
    templateUrl: './upstream-list.component.html',
    styleUrl: './upstream-list.component.css'
})
export class UpstreamListComponent implements OnInit {
    upstreamDC: string[] = ['name', 'protocol', 'description', 'targetCount', 'in_use', 'action'];
    upstreamDS: MatTableDataSource<Upstream>;
    upstreamPA = new DefaultPageMeta();
    searchQuery: string = '';
    healthyFilter: string = '';
    protocolFilter: string = '';
    inUseFilter: string = '';
    isLoading: boolean = false;

    constructor(
        private notificationService: NotificationService,
        private upstreamService: UpstreamService,
        private confirmDialog: MatDialog,
        private translateService: TranslateService,
        protected oauth: OAuthService,
    ) {
        this.upstreamDS = new MatTableDataSource<Upstream>;
    }

    hasPersistence(element: Upstream): boolean {
        return !!element.persist &&
               !!element.persist.type &&
               String(element.persist.type).toUpperCase() !== 'NONE';
    }

    getPersistenceTooltip(element: Upstream): string {
        if (!this.hasPersistence(element)) return '';
        const p = element.persist;
        const type = p.type || 'COOKIE';
        const name = p.cookie_name || '-';
        const path = p.cookie_path || '/';
        return `Type: ${type}\nCookie Name: ${name}\nPath: ${path}`;
    }

    getPrimaryTarget(element: Upstream): string {
        if (!element.targets || element.targets.length === 0) {
            return '-';
        }
        const first = element.targets[0] as any;
        return `${first.host}:${first.port}`;
    }



    ngOnInit(): void {
        this.updateGridTable();
    }

    applyFilter(): void {
        this.upstreamPA.page = 1;
        this.updateGridTable();
    }

    clearFilter(): void {
        this.searchQuery = '';
        this.applyFilter();
    }

    clearAllFilters(): void {
        this.searchQuery = '';
        this.healthyFilter = '';
        this.protocolFilter = '';
        this.inUseFilter = '';
        this.applyFilter();
    }

    get hasActiveFilters(): boolean {
        return !!(this.searchQuery.trim() || this.healthyFilter || this.protocolFilter || this.inUseFilter);
    }

    updateGridTable() {
        this.isLoading = true;
        this.upstreamService.searchFiltered(this.upstreamPA, this.searchQuery, {
            healthy: this.healthyFilter || undefined,
            protocol: this.protocolFilter || undefined,
            in_use: this.inUseFilter || undefined,
        }).subscribe({
            next: (data) => {
                this.isLoading = false;
                if (data && data.metadata) {
                    this.upstreamDS.data = data.data || [];
                    this.upstreamPA.total_elements = data.metadata.total_elements;
                } else {
                    this.upstreamDS.data = [];
                    this.upstreamPA.total_elements = 0;
                }
            },
            error: () => {
                this.isLoading = false;
                this.upstreamDS.data = [];
                this.upstreamPA.total_elements = 0;
            }
        });
    }

    nextPage(event: PageEvent) {
        this.upstreamPA.page = event.pageIndex + 1;
        this.upstreamPA.per_page = event.pageSize;
        this.updateGridTable();
    }

    openStatesDialog(element: Upstream): void {
        this.confirmDialog.open(UpstreamStatesDialogComponent, {
            data: { upstream: element },
            width: '600px'
        });
    }

    onRemove(dto: Upstream) {
        if ((dto.in_use ?? 0) > 0) {
            this.notificationService.openSnackBar(
                this.translateService.instant('UPSTREAM.ERR_IN_USE')
            );
            return;
        }

        const dialogRef = this.confirmDialog.open(ConfirmDialogComponent, {
            data: {title: "Confirm upstream removal ", message: "Remove " + dto.name},
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result && dto._id) {
                this.upstreamService.removeById(dto._id).subscribe({
                    next: () => {
                        this.updateGridTable();
                        this.notificationService.openSnackBar(
                            this.translateService.instant('UPSTREAM.REMOVED_SUCCESS')
                        );
                    },
                    error: (err) => {
                        if (err?.status === 406) {
                            this.updateGridTable();
                        }
                    }
                });
            }
        });
    }
}
