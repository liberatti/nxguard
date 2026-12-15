import { AfterViewInit, ChangeDetectorRef, Component, OnInit, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule } from '@angular/forms';
import { Router, RouterModule } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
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
    selectedPhase: number | null = null;

    @ViewChild(MatPaginator) paginator!: MatPaginator;
    @ViewChild(MatSort) sort!: MatSort;

    constructor(
        private ruleCatService: RuleCategoryService,
        private notificationService: NotificationService,
        private dialog: MatDialog,
        private router: Router,
        private cdr: ChangeDetectorRef,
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
            const term = filter.trim().toLowerCase();
            const idMatch = (data._id || '').toLowerCase().includes(term);
            const nameMatch = (data.name || '').toLowerCase().includes(term);
            const fileMatch = (data.file || '').toLowerCase().includes(term);
            const scopeMatch = (data.scope || '').toLowerCase().includes(term);
            const phaseMatch = String(data.phase || '').includes(term);
            const seqMatch = data.seq !== undefined && data.seq !== null && String(data.seq).includes(term);
            const providerMatch = (data.provider || '').toLowerCase().includes(term);
            const srctypeMatch = (data.srctype || '').toLowerCase().includes(term);
            return idMatch || nameMatch || fileMatch || scopeMatch || phaseMatch || seqMatch || providerMatch || srctypeMatch;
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

    onImportZipSelected(event: Event): void {
        const input = event.target as HTMLInputElement;
        const file = input.files?.[0];
        input.value = '';
        if (!file) return;

        this.isLoading = true;
        this.ruleCatService.importZip(file).subscribe({
            next: (res: any) => {
                const payload = res?.data || res || {};
                this.isLoading = false;
                this.router.navigate(['/rule-categories/add'], {
                    state: { importedCategory: payload }
                });
            },
            error: () => {
                this.isLoading = false;
                this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.IMPORT_ERROR');
            }
        });
    }

    applyFilter(event?: Event): void {
        if (event) {
            const filterValue = (event.target as HTMLInputElement).value;
            this.searchQuery = filterValue;
        }
        this.dataSource.filter = this.searchQuery.trim().toLowerCase();
        if (this.dataSource.paginator) {
            this.dataSource.paginator.firstPage();
        }
    }

    clearFilter(): void {
        this.searchQuery = '';
        this.dataSource.filter = '';
        if (this.dataSource.paginator) {
            this.dataSource.paginator.firstPage();
        }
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
