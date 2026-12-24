import { ChangeDetectorRef, Component, OnInit, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormControl, FormGroup, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatChipsModule } from '@angular/material/chips';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { MatPaginator, MatPaginatorModule } from '@angular/material/paginator';
import { MatSort, MatSortModule } from '@angular/material/sort';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { CdkDragDrop, DragDropModule, moveItemInArray } from '@angular/cdk/drag-drop';

import { RuleCategory } from 'app/models/sensor';
import { RuleCategoryService } from 'app/services/sensor.service';
import { NotificationService } from 'app/services/notification.service';
import { OAuthService } from 'app/services/oauth.service';
import { RuleFormDialogComponent } from 'app/shared/components/rule-form-dialog/rule-form-dialog.component';
import {
    AppliedRulesetSuggestion,
    RulesetAiReviewDialogComponent,
} from 'app/features/rule-categories/dialogs/ruleset-ai-review-dialog/ruleset-ai-review-dialog.component';

export interface PhaseOption {
    value: number;
    labelKey: string;
    scope: string;
}

@Component({
    selector: 'app-rule-category-form',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        ReactiveFormsModule,
        RouterModule,
        TranslatePipe,
        MatCardModule,
        MatButtonModule,
        MatIconModule,
        MatFormFieldModule,
        MatInputModule,
        MatSelectModule,
        MatSlideToggleModule,
        MatTooltipModule,
        MatChipsModule,
        MatProgressBarModule,
        MatTabsModule,
        MatTableModule,
        MatPaginatorModule,
        MatSortModule,
        MatDialogModule,
        DragDropModule
    ],
    templateUrl: './rule-category-form.component.html',
    styleUrl: './rule-category-form.component.css'
})
export class RuleCategoryFormComponent implements OnInit {
    isAddMode = true;
    isLoading = false;
    submitted = false;

    rules: any[] = [];
    ruleDS: MatTableDataSource<any> = new MatTableDataSource<any>([]);
    ruleDC: string[] = ['seq', 'code', 'schema_type', 'action', 'phase', 'severity', 'description', 'actions'];
    ruleSearchQuery: string = '';
    pageSizeOptions: number[] = [10, 25, 50, 100];

    @ViewChild(MatPaginator) set matPaginator(paginator: MatPaginator) {
        if (paginator) {
            this.paginator = paginator;
            this.ruleDS.paginator = paginator;
        }
    }
    @ViewChild(MatSort) set matSort(sort: MatSort) {
        if (sort) {
            this.sort = sort;
            this.ruleDS.sort = sort;
        }
    }
    paginator!: MatPaginator;
    sort!: MatSort;

    phases: PhaseOption[] = [
        { value: 1, labelKey: 'RULECAT.PHASES.1', scope: 'request' },
        { value: 2, labelKey: 'RULECAT.PHASES.2', scope: 'request' },
        { value: 3, labelKey: 'RULECAT.PHASES.3', scope: 'request' },
        { value: 4, labelKey: 'RULECAT.PHASES.4', scope: 'response' },
        { value: 5, labelKey: 'RULECAT.PHASES.5', scope: 'response' },
        { value: 6, labelKey: 'RULECAT.PHASES.6', scope: 'response' }
    ];

    scopes: string[] = ['request', 'response'];

    get selectedPhase(): PhaseOption | undefined {
        const val = this.form.get('phase')?.value;
        return this.phases.find(p => p.value === Number(val));
    }

    get isUserCategory(): boolean {
        return this.isAddMode || this.form.get('srctype')?.value === 'user';
    }

    get isFeedCategory(): boolean {
        return !this.isAddMode && this.form.get('srctype')?.value === 'feed';
    }

    get canReorderRules(): boolean {
        const hasSearch = !!(this.ruleSearchQuery && this.ruleSearchQuery.trim());
        const hasSort = !!(this.sort && this.sort.active && this.sort.direction);
        return this.isUserCategory && this.form.enabled && !hasSearch && !hasSort;
    }

    form = new FormGroup({
        _id: new FormControl<string>('', [
            Validators.pattern(/^\d+$/),
            Validators.min(1),
            Validators.max(899)
        ]),
        name: new FormControl<string>('', {
            nonNullable: true,
            validators: [Validators.required, Validators.minLength(3)]
        }),
        phase: new FormControl<number>(2, {
            nonNullable: true,
            validators: [Validators.required]
        }),
        scope: new FormControl<string>('request', { nonNullable: true }),
        seq: new FormControl<number | null>(null),
        file: new FormControl<string>(''),
        provider: new FormControl<string>(''),
        srctype: new FormControl<string>('user'),
        system: new FormControl<boolean>(false)
    });

    constructor(
        private route: ActivatedRoute,
        private router: Router,
        private ruleCatService: RuleCategoryService,
        private notificationService: NotificationService,
        private dialog: MatDialog,
        private cdr: ChangeDetectorRef,
        protected oauth: OAuthService
    ) {}

    ngOnInit(): void {
        const id = this.route.snapshot.params['id'];
        this.isAddMode = !id;

        if (!this.oauth.isRole('superuser')) {
            this.form.disable();
        }

        if (!this.isAddMode && id) {
            this.isLoading = true;
            this.ruleCatService.getById(id).subscribe({
                next: (res: any) => {
                    const data: RuleCategory = (res && res.data) ? res.data : res;
                    if (data) {
                        const srctype = data.srctype || 'feed';
                        this.form.patchValue({
                            _id: data._id || '',
                            name: data.name || '',
                            phase: data.phase !== undefined ? data.phase : 2,
                            scope: data.scope || (data.phase && data.phase >= 4 ? 'response' : 'request'),
                            seq: data.seq !== undefined ? data.seq : null,
                            file: data.file || '',
                            system: !!data.system,
                            provider: data.provider || '',
                            srctype: srctype
                        });

                        // Permitir editar apenas categoria user; categoria feed deve ser apenas visualização
                        if (srctype === 'feed') {
                            this.form.disable();
                        }

                        if (data.rules && Array.isArray(data.rules)) {
                            const normalized = data.rules
                                .map(r => this.normalizeRule(r))
                                .sort((a, b) => (a.seq ?? Number.MAX_SAFE_INTEGER) - (b.seq ?? Number.MAX_SAFE_INTEGER));
                            this.rules = this.syncRuleSequences(normalized);
                            this.ruleDS.data = this.rules;
                            this.setupRuleFilterPredicate();
                        }
                        setTimeout(() => {
                            if (this.paginator) {
                                this.ruleDS.paginator = this.paginator;
                            }
                            if (this.sort) {
                                this.ruleDS.sort = this.sort;
                            }
                        });
                    }
                    this.isLoading = false;
                },
                error: () => {
                    this.isLoading = false;
                    this.router.navigate(['/rule-categories']);
                }
            });
        }

        // Auto-synchronize default scope and file when phase changes
        this.form.get('phase')?.valueChanges.subscribe((p: number) => {
            if (this.isAddMode) {
                const targetScope = p >= 4 ? 'response' : 'request';
                this.form.get('scope')?.setValue(targetScope);
                this.suggestFilename();
            }
        });

        // Auto-suggest file name when name or id changes if in add mode
        this.form.get('name')?.valueChanges.subscribe(() => {
            if (this.isAddMode) {
                this.suggestFilename();
            }
        });
    }

    private normalizeFilenamePart(value: string): string {
        return value
            .trim()
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '')
            .replace(/\s+/g, '-')
            .replace(/[^A-Za-z0-9._-]/g, '-')
            .replace(/-+/g, '-')
            .replace(/^-|-$/g, '');
    }

    suggestFilename(): void {
        const nameVal = this.form.get('name')?.value || '';
        const scopeVal = (this.form.get('scope')?.value || 'request').toUpperCase();
        if (!this.form.get('file')?.dirty) {
            const normalizedName = this.normalizeFilenamePart(nameVal);
            this.form.get('file')?.setValue(normalizedName ? `${scopeVal}-${normalizedName}.conf` : '');
        }
    }

    onSubmit(): void {
        this.submitted = true;
        if (this.form.invalid || !this.isUserCategory) {
            return;
        }

        const raw = this.form.getRawValue();
        const payload: Partial<RuleCategory> = {
            name: raw.name.trim(),
            phase: Number(raw.phase),
            scope: raw.scope,
            system: !!raw.system,
            srctype: 'user',
            provider: raw.provider?.trim() || 'user',
            rules: this.rules
        };

        if (raw._id && raw._id.trim()) {
            payload._id = raw._id.trim();
        }
        if (raw.seq !== null && raw.seq !== undefined && String(raw.seq).trim() !== '') {
            payload.seq = Number(raw.seq);
        }
        if (raw.file && raw.file.trim()) {
            payload.file = raw.file.trim().replace(/\s+/g, '-');
        }

        this.isLoading = true;
        if (this.isAddMode) {
            this.ruleCatService.save(payload).subscribe({
                next: () => {
                    this.isLoading = false;
                    this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.SAVED');
                    this.router.navigate(['/rule-categories']);
                },
                error: () => {
                    this.isLoading = false;
                }
            });
        } else {
            const catId = raw._id || this.route.snapshot.params['id'];
            this.ruleCatService.update(catId, payload).subscribe({
                next: () => {
                    this.isLoading = false;
                    this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.UPDATED');
                    this.router.navigate(['/rule-categories']);
                },
                error: () => {
                    this.isLoading = false;
                }
            });
        }
    }

    onImportZipSelected(event: Event): void {
        if (this.isFeedCategory || !this.oauth.isRole('superuser')) {
            return;
        }
        const input = event.target as HTMLInputElement;
        const file = input.files?.[0];
        input.value = '';
        if (!file) {
            return;
        }

        this.isLoading = true;
        this.ruleCatService.importZip(file).subscribe({
            next: (res: any) => {
                const imported = res?.data || res || {};
                const importedRules: any[] = Array.isArray(imported.rules) ? imported.rules : [];
                this.form.patchValue({
                    name: imported.name || this.form.get('name')?.value || '',
                    file: imported.file || this.form.get('file')?.value || '',
                    phase: imported.phase ?? this.form.get('phase')?.value ?? 2,
                    scope: imported.scope || this.form.get('scope')?.value || 'request',
                    ...(imported.seq !== undefined && imported.seq !== null ? { seq: imported.seq } : {})
                });

                this.rules = this.syncRuleSequences(importedRules.map(r => this.normalizeRule(r)));
                this.ruleDS.data = this.rules;
                this.setupRuleFilterPredicate();
                if (this.paginator) {
                    this.ruleDS.paginator = this.paginator;
                }
                if (this.sort) {
                    this.ruleDS.sort = this.sort;
                }
                this.form.markAsDirty();
                this.isLoading = false;
                this.cdr.detectChanges();
                this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.IMPORTED');
            },
            error: (err) => {
                this.isLoading = false;
                if (err?.status === 403) {
                    this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.IMPORT_READONLY');
                    return;
                }
                this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.IMPORT_ERROR');
            }
        });
    }

    normalizeRule(rule: any): any {
        const cleanStr = (s?: string | null) => {
            if (!s) return '';
            return String(s).trim().replace(/^['"]|['"]$/g, '');
        };
        const hasValidCode = rule.code !== undefined && rule.code !== null && rule.code !== '' && rule.code !== 0 && !isNaN(Number(rule.code));
        const codeNum = hasValidCode ? Number(rule.code) : null;
        return {
            ...rule,
            code: codeNum,
            seq: rule.seq !== undefined && rule.seq !== null && rule.seq !== '' ? Number(rule.seq) : null,
            schema_type: rule.schema_type || 'SecRule',
            msg: cleanStr(rule.msg),
            severity: cleanStr(rule.severity).toUpperCase(),
            action: rule.action ? cleanStr(rule.action).toLowerCase() : '',
            phase: rule.phase !== undefined && rule.phase !== null && rule.phase !== '' ? Number(rule.phase) : null,
            comment: (rule.comment || '').trim(),
            raw: rule.raw || '',
            tags: Array.isArray(rule.tags) ? rule.tags : []
        };
    }

    setupRuleFilterPredicate(): void {
        this.ruleDS.filterPredicate = (data: any, filter: string) => {
            const term = (filter || '').trim().toLowerCase();
            if (!term) return true;
            const codeStr = String(data.code || (data._id && data._id !== 'None' ? data._id : '') || '');
            const schemaTypeStr = String(data.schema_type || '').toLowerCase();
            const msgStr = (data.msg || '').toLowerCase();
            const commentStr = (data.comment || '').toLowerCase();
            const sevStr = (data.severity || '').toLowerCase();
            const actionStr = (data.action || '').toLowerCase();
            const tagsStr = (data.tags || []).join(' ').toLowerCase();
            const rawStr = (data.raw || '').toLowerCase();
            return (
                codeStr.includes(term) ||
                schemaTypeStr.includes(term) ||
                msgStr.includes(term) ||
                commentStr.includes(term) ||
                sevStr.includes(term) ||
                actionStr.includes(term) ||
                tagsStr.includes(term) ||
                rawStr.includes(term)
            );
        };
    }

    applyRuleFilter(): void {
        this.setupRuleFilterPredicate();
        this.ruleDS.filter = (this.ruleSearchQuery || '').trim().toLowerCase();
        if (this.ruleDS.paginator) {
            this.ruleDS.paginator.firstPage();
        }
    }

    clearRuleFilter(): void {
        this.ruleSearchQuery = '';
        this.applyRuleFilter();
    }

    openRawRule(rule: any): void {
        this.dialog.open(RuleFormDialogComponent, {
            data: {
                rule: { ...rule },
                mode: 'view',
                initialTab: rule?.raw ? 'advanced' : 'json'
            },
            width: '820px',
            maxWidth: '94vw'
        });
    }

    openAiRulesetReview(): void {
        const raw = this.form.getRawValue();
        const categoryPayload = {
            name: raw.name,
            phase: Number(raw.phase),
            scope: raw.scope,
            srctype: raw.srctype,
            rules: this.rules,
        };
        const dialogRef = this.dialog.open(RulesetAiReviewDialogComponent, {
            data: {
                category: categoryPayload,
                isEditable: this.isUserCategory,
            },
            width: '860px',
            maxWidth: '95vw',
        });

        dialogRef.afterClosed().subscribe((applied?: AppliedRulesetSuggestion[]) => {
            if (!Array.isArray(applied) || applied.length === 0 || !this.isUserCategory) {
                return;
            }
            let updatedAny = false;
            const idsToRemove = new Set<string>();
            for (const item of applied) {
                if (item.ruleId !== null && item.ruleId !== undefined && item.suggestedRaw) {
                    const targetId = String(item.ruleId).trim();
                    const idx = this.rules.findIndex(
                        r => String(r.code ?? '') === targetId || String(r._id ?? '') === targetId
                    );
                    if (idx >= 0) {
                        this.rules[idx] = this.normalizeRule({
                            ...this.rules[idx],
                            raw: item.suggestedRaw,
                        });
                        updatedAny = true;
                    }
                }
                if (Array.isArray(item.removeRuleIds)) {
                    for (const rid of item.removeRuleIds) {
                        if (rid !== null && rid !== undefined && rid !== '') {
                            idsToRemove.add(String(rid).trim());
                        }
                    }
                }
            }
            if (idsToRemove.size > 0) {
                const beforeLen = this.rules.length;
                this.rules = this.rules.filter(
                    r => !idsToRemove.has(String(r.code ?? '').trim()) && !idsToRemove.has(String(r._id ?? '').trim())
                );
                if (this.rules.length !== beforeLen) {
                    updatedAny = true;
                }
            }
            if (updatedAny) {
                this.rules = this.syncRuleSequences(this.rules);
                this.ruleDS.data = this.rules;
                this.form.markAsDirty();
                this.cdr.detectChanges();
            }
        });
    }

    openCreateRule(): void {
        const dialogRef = this.dialog.open(RuleFormDialogComponent, {
            data: {
                categoryPhase: Number(this.form.get('phase')?.value) || 2,
                categoryScope: this.form.get('scope')?.value || 'request',
                existingCodes: this.rules.map(r => r.code)
            },
            width: '820px',
            maxWidth: '94vw'
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result) {
                this.rules = this.syncRuleSequences([...this.rules, this.normalizeRule(result)]);
                this.ruleDS.data = this.rules;
                this.setupRuleFilterPredicate();
                this.form.markAsDirty();
                this.cdr.detectChanges();
            }
        });
    }

    openEditRule(rule: any): void {
        const dialogRef = this.dialog.open(RuleFormDialogComponent, {
            data: {
                rule: { ...rule },
                categoryPhase: Number(this.form.get('phase')?.value) || 2,
                categoryScope: this.form.get('scope')?.value || 'request',
                existingCodes: this.rules.map(r => r.code)
            },
            width: '820px',
            maxWidth: '94vw'
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result) {
                const idx = this.rules.indexOf(rule);
                if (idx >= 0) {
                    this.rules[idx] = this.normalizeRule(result);
                } else {
                    this.rules.push(this.normalizeRule(result));
                }
                this.rules = this.syncRuleSequences(this.rules);
                this.ruleDS.data = this.rules;
                this.form.markAsDirty();
                this.cdr.detectChanges();
            }
        });
    }

    removeRule(rule: any): void {
        const idx = this.rules.indexOf(rule);
        if (idx >= 0) {
            this.rules = this.syncRuleSequences([
                ...this.rules.slice(0, idx),
                ...this.rules.slice(idx + 1)
            ]);
            this.ruleDS.data = this.rules;
            this.form.markAsDirty();
            this.cdr.detectChanges();
        }
    }

    moveRule(event: CdkDragDrop<any[]>): void {
        if (!this.canReorderRules) {
            return;
        }
        const pageOffset = this.paginator ? this.paginator.pageIndex * this.paginator.pageSize : 0;
        const prevIndex = pageOffset + event.previousIndex;
        const currIndex = pageOffset + event.currentIndex;
        if (
            prevIndex === currIndex ||
            prevIndex < 0 ||
            currIndex < 0 ||
            prevIndex >= this.rules.length ||
            currIndex >= this.rules.length
        ) {
            return;
        }
        const updated = this.rules.slice();
        moveItemInArray(updated, prevIndex, currIndex);
        this.rules = this.syncRuleSequences(updated);
        this.ruleDS.data = this.rules;
        this.form.markAsDirty();
        this.cdr.detectChanges();
    }

    private syncRuleSequences(rules: any[]): any[] {
        return rules.map((r, index) => ({
            ...r,
            seq: index + 1
        }));
    }

    onExportZip(): void {
        const catId = this.form.get('_id')?.value;
        if (!catId || this.isAddMode) return;

        this.isLoading = true;
        this.ruleCatService.exportZip(String(catId)).subscribe({
            next: (blob: Blob) => {
                const rawName = (this.form.get('file')?.value || this.form.get('name')?.value || catId)
                    .toString()
                    .replace(/\.conf$/i, '')
                    .replace(/[^A-Za-z0-9._-]+/g, '-');
                const url = window.URL.createObjectURL(blob);
                const anchor = document.createElement('a');
                anchor.href = url;
                anchor.download = `${rawName || 'category'}.zip`;
                document.body.appendChild(anchor);
                anchor.click();
                document.body.removeChild(anchor);
                setTimeout(() => window.URL.revokeObjectURL(url), 1000);
                this.isLoading = false;
                this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.EXPORTED');
                this.cdr.detectChanges();
            },
            error: () => {
                this.isLoading = false;
                this.notificationService.openSnackBar('RULECAT.NOTIFICATIONS.EXPORT_ERROR');
                this.cdr.detectChanges();
            }
        });
    }

    getSeverityClass(severity?: string): string {
        switch ((severity || '').toUpperCase()) {
            case 'CRITICAL':
            case 'EMERGENCY':
                return 'sev-critical';
            case 'ERROR':
            case 'ALERT':
                return 'sev-error';
            case 'WARNING':
                return 'sev-warning';
            case 'NOTICE':
                return 'sev-notice';
            case 'INFO':
            case 'DEBUG':
            default:
                return 'sev-info';
        }
    }

    getActionClass(action?: string): string {
        switch ((action || '').toLowerCase()) {
            case 'block':
            case 'deny':
            case 'drop':
                return 'action-block';
            case 'allow':
            case 'pass':
                return 'action-pass';
            default:
                return 'action-other';
        }
    }
}
