import { Component, OnInit, ChangeDetectorRef } from '@angular/core';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';
import { AbstractControl, FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { MatDialog } from '@angular/material/dialog';
import { ProtocolType, SessionPersistenceEntity, SessionPersistenceType, TargetEntity } from 'app/models/service';
import { Upstream } from 'app/models/upstream';
import { UpstreamService } from 'app/services/upstream.service';
import { NotificationService } from 'app/services/notification.service';
import { CommonModule } from '@angular/common';
import { MatMomentDateModule } from '@angular/material-moment-adapter';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatListModule } from '@angular/material/list';
import { MatMenuModule } from '@angular/material/menu';
import { MatPaginatorModule } from '@angular/material/paginator';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatSortModule } from '@angular/material/sort';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { UpstreamTargetDialogComponent } from 'app/features/upstreams/dialogs/upstream-target-dialog/upstream-target-dialog.component';
import { ErrorDetailsDialogComponent } from 'app/shared/components/error-details-dialog/error-details-dialog.component';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { OAuthService } from "app/services/oauth.service";


@Component({
    selector: 'app-upstream-form',
    standalone: true,
    imports: [RouterModule, CommonModule,
        ReactiveFormsModule, TranslatePipe,
        MatMomentDateModule,
        MatSidenavModule, MatIconModule, MatButtonModule,
        MatListModule, MatCardModule, MatProgressBarModule, MatInputModule,
        MatTableModule, MatMenuModule, MatSortModule,
        MatTooltipModule, MatSelectModule, MatPaginatorModule, MatSlideToggleModule,
        MatFormFieldModule, MatChipsModule],
    templateUrl: './upstream-form.component.html',
    styleUrl: './upstream-form.component.css'
})
export class UpstreamFormComponent implements OnInit {
    isAddMode: boolean;
    submitted = false;
    _supportedProtocols = Object.keys(ProtocolType);
    _types: string[] = ['backend', 'static']
    selectedFile: File | null = null;

    targetDC: string[] = ['host', 'port', 'action'];
    targetDS: MatTableDataSource<TargetEntity>;
    persistEnabledControl = new FormControl(false);
    form = new FormGroup({
        _id: new FormControl<string>(''),
        name: new FormControl<string>('', {
            validators: [
                Validators.required,
                Validators.minLength(4),
            ],
        }),

        script_path: new FormControl<string>('/var/www/html'),
        type: new FormControl<string>('backend'),
        description: new FormControl<string>(''),
        protocol: new FormControl<ProtocolType>(ProtocolType.HTTP),
        retry: new FormControl<number>(3),
        retry_timeout: new FormControl<number>(10),
        conn_timeout: new FormControl<number>(10),
        targets: new FormControl<Array<TargetEntity>>([]),
        persist: new FormGroup({
            type: new FormControl<SessionPersistenceType>(SessionPersistenceType.NONE),
            cookie_name: new FormControl<string>(''),
            cookie_path: new FormControl<string>('')
        }),
        index: new FormControl<string>('index.html'),
    });

    constructor(
        private notificationService: NotificationService,
        private route: ActivatedRoute,
        private router: Router,
        private upstreamService: UpstreamService,
        private confirmDialog: MatDialog,
        private translate: TranslateService,
        protected oauth: OAuthService,
        private cdr: ChangeDetectorRef,
    ) {
        this.targetDS = new MatTableDataSource<TargetEntity>([]);
        this.isAddMode = false;
    }

    ngOnInit(): void {
        // Extract id from route params
        const { id } = this.route.snapshot.params;
        this.isAddMode = !id;

        // Disable form if user is not a superuser
        if (!this.oauth.isRole('superuser')) {
            this.form.disable();
        }

        // Subscribe to persistence switch to immediately hydrate persist state synchronously
        this.persistEnabledControl.valueChanges.subscribe(enabled => {
            const persistGroup = this.form.get('persist') as FormGroup;
            if (enabled) {
                const currentName = persistGroup.get('cookie_name')?.value;
                const currentPath = persistGroup.get('cookie_path')?.value;
                persistGroup.patchValue({
                    type: SessionPersistenceType.COOKIE,
                    cookie_name: currentName && currentName.trim() !== '' ? currentName : 'SRV_ID',
                    cookie_path: currentPath && currentPath.trim() !== '' ? currentPath : '/'
                });
            } else {
                persistGroup.patchValue({
                    type: SessionPersistenceType.NONE,
                    cookie_name: '',
                    cookie_path: ''
                });
            }
            this.cdr.detectChanges();
        });

        // If editing, fetch upstream and patch form values
        if (!this.isAddMode) {
            this.upstreamService.getById(id).subscribe(data => {
                if (!data) return;

                const isBackend = String(data.type || 'backend').toLowerCase() === 'backend';
                const targetsList = data.targets || [];

                // Patch form fields
                this.form.patchValue({
                    _id: data._id,
                    name: data.name,
                    description: data.description,
                    script_path: data.script_path,
                    type: data.type || 'backend',
                    retry: data.retry,
                    retry_timeout: data.retry_timeout,
                    conn_timeout: data.conn_timeout,
                    protocol: data.protocol,
                    persist: data.persist,
                    index: data.index,
                    targets: targetsList
                });

                if (isBackend) {
                    this.targetDS.data = [...targetsList];

                    // Handle persistence
                    if (typeof data.persist !== 'undefined' && data.persist) {
                        const hasCookie = data.persist.type && data.persist.type !== SessionPersistenceType.NONE;
                        this.persistEnabledControl.setValue(hasCookie, { emitEvent: false });
                    }
                }

                this.cdr.detectChanges();
            });
        }
    }

    onFileSelected(event: any): void {
        this.selectedFile = event.target.files[0];
        if (this.selectedFile && this.selectedFile.type !== 'application/zip') {
            this.notificationService.openSnackBar('Only ZIP files are allowed');
            this.selectedFile = null;
        }
    }

    onSubmit() {
        this.submitted = true;

        if (this.form.status === "INVALID") {
            let detailsObj: any = {};
            Object.keys(this.form.controls).forEach(k => {
                let control = this.form.get(k) as FormControl;
                if (control && control.status !== "VALID") {
                    detailsObj[k] = ["Invalid value on " + k];
                }
            });

            if (Object.keys(detailsObj).length > 0) {
                this.confirmDialog.open(ErrorDetailsDialogComponent, {
                    data: {
                        code: 400,
                        message: 'Validation Error',
                        method: this.isAddMode ? 'POST' : 'PUT',
                        url: '/api/v1/upstream',
                        details: detailsObj
                    },
                    width: '860px',
                    maxWidth: '94vw'
                });
            }
            return;
        }

        let formData = {} as any;

        if (this.form.value.type == 'static') {
            formData = new FormData();
            let upstream = this.form.value as Upstream;
            const jsonBlob = new Blob([JSON.stringify(upstream)], { type: 'application/json' });
            formData.append('metadata', jsonBlob, 'metadata.json');
            if (this.selectedFile) {
                formData.append('zipfile', this.selectedFile);
            }
        } else {
            if (!this.targetDS.data || this.targetDS.data.length === 0) {
                const targetErrMsg = this.translate.instant('UPSTREAM.ERR_TARGET_REQUIRED') || 'Backend upstream requires at least one target.';
                this.confirmDialog.open(ErrorDetailsDialogComponent, {
                    data: {
                        code: 400,
                        message: 'Validation Error',
                        method: this.isAddMode ? 'POST' : 'PUT',
                        url: '/api/v1/upstream',
                        details: {
                            targets: [
                                targetErrMsg
                            ]
                        }
                    },
                    width: '860px',
                    maxWidth: '94vw'
                });
                return;
            }
            this.form.get('targets')?.setValue(this.targetDS.data);
            formData = this.form.value as Upstream;
            Reflect.deleteProperty(formData, 'script_path');
        }

        if (this.isAddMode) {
            Reflect.deleteProperty(formData, '_id');
            this.upstreamService.save(formData).subscribe(() => {
                this.notificationService.openSnackBar('Upstream saved');
                this.router.navigate(['/upstreams']);
            });
        } else {
            if (this.form.value._id)
                this.upstreamService.update(this.form.value._id, formData).subscribe(() => {
                    this.notificationService.openSnackBar('Upstream updated');
                    this.router.navigate(['/upstreams']);
                });
        }
    }

    persistChange() {
        const persistGroup = this.form.get('persist') as FormGroup;
        if (this.persistEnabledControl.value) {
            const currentName = persistGroup.get('cookie_name')?.value;
            const currentPath = persistGroup.get('cookie_path')?.value;
            persistGroup.patchValue({
                type: SessionPersistenceType.COOKIE,
                cookie_name: currentName && currentName.trim() !== '' ? currentName : 'SRV_ID',
                cookie_path: currentPath && currentPath.trim() !== '' ? currentPath : '/'
            });
        } else {
            persistGroup.patchValue({
                type: SessionPersistenceType.NONE,
                cookie_name: '',
                cookie_path: ''
            });
        }
        this.cdr.detectChanges();
    }

    isPersistEnabled() {
        return this.form.value.persist?.type != SessionPersistenceType.NONE;
    }

    onAddTarget() {
        const dialogRef = this.confirmDialog.open(UpstreamTargetDialogComponent, {
            data: null,
            width: '450px',
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result) {
                const data = [...this.targetDS.data, result];
                this.targetDS.data = data;
                this.form.get('targets')?.setValue(data);
                this.cdr.detectChanges();
            }
        });
    }

    onEditTarget(element: TargetEntity, index: number) {
        const dialogRef = this.confirmDialog.open(UpstreamTargetDialogComponent, {
            data: { ...element },
            width: '450px',
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result) {
                const data = [...this.targetDS.data];
                data[index] = { ...data[index], ...result };
                this.targetDS.data = data;
                this.form.get('targets')?.setValue(data);
                this.cdr.detectChanges();
            }
        });
    }

    onRemove(elementOrIndex: TargetEntity | number) {
        const data = [...this.targetDS.data];
        const index = typeof elementOrIndex === 'number' ? elementOrIndex : data.indexOf(elementOrIndex);
        if (index > -1) {
            data.splice(index, 1);
            this.targetDS.data = data;
            this.form.get('targets')?.setValue(data);
            this.cdr.detectChanges();
        }
    }

    get f(): { [key: string]: AbstractControl } {
        return this.form.controls;
    }
}