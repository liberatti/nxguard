import { AfterViewInit, ChangeDetectorRef, Component, OnInit, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { MatPaginator, MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatSort, MatSortModule } from '@angular/material/sort';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatChipsModule } from '@angular/material/chips';
import { MatMenuModule } from '@angular/material/menu';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatSelectModule } from '@angular/material/select';
import { MatProgressBarModule } from '@angular/material/progress-bar';

import { RuleCategory } from 'app/models/sensor';
import { RuleCategoryService } from 'app/services/sensor.service';
import { NotificationService } from 'app/services/notification.service';
import { OAuthService } from 'app/services/oauth.service';
import { ConfirmDialogComponent } from 'app/shared/components/confirm-dialog/confirm-dialog.component';

@Component({
    selector: 'app-rule-category-list',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        ReactiveFormsModule,
        RouterModule,
        TranslatePipe,
        MatCardModule,
        MatTableModule,
        MatPaginatorModule,
        MatSortModule,
        MatButtonModule,
        MatIconModule,
        MatFormFieldModule,
        MatInputModule,
        MatChipsModule,
        MatMenuModule,
        MatTooltipModule,
        MatDialogModule,
        MatSelectModule,
        MatProgressBarModule
    ],
    templateUrl: './rule-category-list.component.html',
    styleUrl: './rule-category-list.component.css'
})
export class RuleCategoryListComponent implements OnInit, AfterViewInit {
    displayedColumns: string[] = ['_id', 'name', 'phase', 'scope', 'seq', 'provider', 'action'];
    dataSource = new MatTableDataSource<RuleCategory>([]);
    readonly pageSizeOptions: number[] = [10, 25, 50, 100];
    pageSize = 50;
    isLoading = false;
    searchQuery = '';
    selectedPhase: string = '';
    selectedScope: string = '';
    selectedProvider: string = '';

    @ViewChild(MatPaginator) paginator!: MatPaginator;
    @ViewChild(MatSort) sort!: MatSort;

    constructor(
        private ruleCatService: RuleCategoryService,
        private notificationService: NotificationService,
        private dialog: MatDialog,
        private cdr: ChangeDetectorRef,
        private translateService: TranslateService,
        protected oauth: OAuthService
    ) {}

    ngOnInit(): void {
        this.loadCategories();
    }

    ngAfterViewInit(): void {
        this.dataSource.sortData = (data: RuleCategory[], sort: MatSort): RuleCategory[] => {
            const active = sort?.active;
            const direction = sort?.direction;
            if (!active || !direction) {
                return [...data].sort((a, b) => this.compareBySeqAsc(a, b));
            }
            return [...data].sort((a, b) => {
                const valA = this.dataSource.sortingDataAccessor(a, active);
                const valB = this.dataSource.sortingDataAccessor(b, active);
                let cmp = 0;
                if (valA < valB) cmp = -1;
                else if (valA > valB) cmp = 1;
                if (cmp !== 0) {
                    return direction === 'asc' ? cmp : -cmp;
                }
                return this.compareBySeqAsc(a, b);
            });
        };
        this.dataSource.filterPredicate = (data: RuleCategory, filter: string) => {
            let parsed: { q?: string; phase?: string; scope?: string; provider?: string } = {};
            try {
                parsed = JSON.parse(filter || '{}');
            } catch {
                parsed = { q: filter };
            }
            const term = (parsed.q || '').trim().toLowerCase();
            if (term) {
                const idMatch = (data._id || '').toLowerCase().includes(term);
                const nameMatch = (data.name || '').toLowerCase().includes(term);
                const fileMatch = (data.file || '').toLowerCase().includes(term);
                const scopeMatch = (data.scope || '').toLowerCase().includes(term);
                const phaseMatch = String(data.phase || '').includes(term);
                const seqMatch = data.seq !== undefined && data.seq !== null && String(data.seq).includes(term);
                const providerMatch = (data.provider || '').toLowerCase().includes(term);
                const srctypeMatch = (data.srctype || '').toLowerCase().includes(term);
                if (!(idMatch || nameMatch || fileMatch || scopeMatch || phaseMatch || seqMatch || providerMatch || srctypeMatch)) {
                    return false;
                }
            }
            if (parsed.phase && String(data.phase ?? '') !== parsed.phase) {
                return false;
            }
            if (parsed.scope && (data.scope || '').toLowerCase() !== parsed.scope.toLowerCase()) {
                return false;
            }
            if (parsed.provider) {
                const prov = (data.provider || data.srctype || '').toLowerCase();
                if (parsed.provider === 'user' && prov !== 'user') return false;
                if (parsed.provider === 'owasp' && prov === 'user') return false;
            }
            return true;
        };
        if (this.paginator) {
            this.paginator.pageSize = this.pageSize;
            this.dataSource.paginator = this.paginator;
        }
        this.dataSource.sort = this.sort;
    }

    loadCategories(): void {
        this.isLoading = true;
        this.ruleCatService.getAll({ include_system: true }).subscribe({
            next: (data: RuleCategory[]) => {
                this.dataSource.data = (data || []).slice().sort((a, b) => this.compareBySeqAsc(a, b));
                if (this.paginator) {
                    this.paginator.pageSize = this.pageSize;
                    if (this.dataSource.paginator !== this.paginator) {
                        this.dataSource.paginator = this.paginator;
                    }
                }
                this.isLoading = false;
                this.cdr.detectChanges();
            },
            error: () => {
                this.isLoading = false;
                this.cdr.detectChanges();
            }
        });
    }

    onPageChange(event: PageEvent): void {
        this.pageSize = event.pageSize;
    }

    applyFilter(event?: Event): void {
        if (event) {
            const filterValue = (event.target as HTMLInputElement).value;
            this.searchQuery = filterValue;
        }
        this.dataSource.filter = JSON.stringify({
            q: this.searchQuery,
            phase: this.selectedPhase,
            scope: this.selectedScope,
            provider: this.selectedProvider,
        });
        if (this.dataSource.paginator) {
            this.dataSource.paginator.firstPage();
        }
    }

    clearFilter(): void {
        this.searchQuery = '';
        this.applyFilter();
    }

    clearAllFilters(): void {
        this.searchQuery = '';
        this.selectedPhase = '';
        this.selectedScope = '';
        this.selectedProvider = '';
        this.applyFilter();
    }

    get hasActiveFilters(): boolean {
        return !!(this.searchQuery.trim() || this.selectedPhase || this.selectedScope || this.selectedProvider);
    }

    onRemove(item: RuleCategory): void {
        const dialogRef = this.dialog.open(ConfirmDialogComponent, {
            data: {
                title: 'RULECAT.CONFIRM_DELETE_TITLE',
                message: `${item.name} (${item._id || ''})`
            }
        });

        dialogRef.afterClosed().subscribe((result: boolean) => {
            if (result && item._id) {
                this.ruleCatService.removeById(item._id).subscribe({
                    next: () => {
                        this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.REMOVED');
                        this.loadCategories();
                    },
                    error: (err) => {
                        if (err?.status === 406) {
                            const sensors: Array<{ _id?: number | string; name?: string }> = err?.error?.details?.sensors || [];
                            const sensorList = sensors
                                .map(s => (s._id !== undefined && s._id !== null ? `${s.name || 'Unknown'} (ID: ${s._id})` : (s.name || 'Unknown')))
                                .join(', ');
                            if (sensorList) {
                                this.notificationService.openSnackBar(
                                    this.translateService.instant('RULECAT.NOTIFICATIONS.ERR_IN_USE', { sensors: sensorList })
                                );
                            }
                        }
                    }
                });
            }
        });
    }

    getPhaseLabel(phase?: number): string {
        switch (phase) {
            case 1: return 'P1';
            case 2: return 'P2';
            case 3: return 'P3';
            case 4: return 'P4';
            case 5: return 'P5';
            case 6: return 'P6';
            default: return phase !== undefined ? `P${phase}` : '-';
        }
    }

    private compareBySeqAsc(a: RuleCategory, b: RuleCategory): number {
        const seqA = a.seq !== undefined && a.seq !== null ? Number(a.seq) : Number.MAX_SAFE_INTEGER;
        const seqB = b.seq !== undefined && b.seq !== null ? Number(b.seq) : Number.MAX_SAFE_INTEGER;
        return seqA - seqB;
    }

    getPhaseTooltip(phase?: number): string {
        return phase ? `RULECAT.PHASES.${phase}` : '';
    }
}
