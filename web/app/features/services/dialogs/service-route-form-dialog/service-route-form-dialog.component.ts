import { ChangeDetectorRef, Component, Inject, OnInit, ViewChild } from '@angular/core';
import {
    MAT_DIALOG_DATA,
    MatDialog,
    MatDialogActions,
    MatDialogContent,
    MatDialogRef,
    MatDialogTitle
} from '@angular/material/dialog';
import { AbstractControl, FormControl, FormGroup, FormsModule, ReactiveFormsModule, ValidationErrors, ValidatorFn } from '@angular/forms';
import { COMMA, ENTER } from '@angular/cdk/keycodes';
import { Sensor } from 'app/models/sensor';
import { Route, RouteType } from 'app/models/service';
import { Upstream } from 'app/models/upstream';
import { UpstreamService } from 'app/services/upstream.service';
import { SensorService } from 'app/services/sensor.service';
import { SensorGeoipDialogComponent } from 'app/features/sensors/dialogs/sensor-geoip-dialog/sensor-geoip-dialog.component';
import { CommonModule } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatAutocompleteModule } from '@angular/material/autocomplete';
import { MatChipsModule } from '@angular/material/chips';
import { MatSlideToggle } from '@angular/material/slide-toggle';
import { MatTabGroup, MatTabsModule } from '@angular/material/tabs';
import { TranslatePipe } from '@ngx-translate/core';
import { StaticServer } from "app/models/static";
import { StaticService } from "app/services/static.service";

export function nginxRegexValidator(): ValidatorFn {
    return (control: AbstractControl): ValidationErrors | null => {
        const value = control.value;
        if (!value || typeof value !== 'string') {
            return null;
        }

        const trimmed = value.trim();
        if (!trimmed) {
            return null;
        }

        if (/[\r\n]/.test(trimmed)) {
            return { invalidRegex: true };
        }

        if (/\s/.test(trimmed) && !/\\s/.test(trimmed)) {
            return { invalidRegex: true };
        }

        if (trimmed.length > 512) {
            return { invalidRegex: true };
        }

        try {
            // Safe: Instantiated only to validate regex syntax compilation in form validation; never executed for matching.
            // nosemgrep: javascript.lang.security.audit.detect-non-literal-regexp.detect-non-literal-regexp
            new RegExp(trimmed);
        } catch {
            return { invalidRegex: true };
        }

        return null;
    };
}


import { MatTooltipModule } from '@angular/material/tooltip';

@Component({
    selector: 'app-service-route-form-dialog',
    templateUrl: './service-route-form-dialog.component.html',
    styleUrl: './service-route-form-dialog.component.css',
    standalone: true,
    imports: [ReactiveFormsModule, CommonModule, TranslatePipe,
        MatFormFieldModule, MatChipsModule,
        MatInputModule,
        FormsModule, MatCardModule,
        MatButtonModule,
        MatDialogTitle,
        MatDialogContent,
        MatDialogActions, MatSlideToggle,
        MatIconModule, MatSelectModule, MatAutocompleteModule, MatTabsModule,
        MatTooltipModule
    ],
})

export class ServiceRouteFormDialogComponent implements OnInit {
    @ViewChild('tabGroup') tabGroup!: MatTabGroup;
    _supportedTypes: RouteType[] = [RouteType.UPSTREAM, RouteType.REDIRECT];
    _allowed_methods: string[] = [
        'GET', 'HEAD', 'POST', 'OPTIONS', 'PUT', 'PATCH', 'DELETE'
    ];
    _allowed_content_type: string[] = [
        'application/x-www-form-urlencoded',
        'multipart/form-data',
        'text/xml',
        'application/xml',
        'application/soap+xml',
        'application/json',
        'text/html',
        'text/plain'
    ];
    separatorKeysCodes = [COMMA, ENTER];
    _upstreams: Upstream[] = [];
    _sensors: Sensor[] = [];
    isAddMode: boolean;
    submitted = false;

    pathForm = new FormGroup({
        path: new FormControl<string>('', [nginxRegexValidator()])
    });

    methodForm = new FormGroup({
        method: new FormControl<string>('')
    });
    allowedMethodForm = new FormGroup({
        allowedMethod: new FormControl<string>('')
    });
    allowedContentTypeForm = new FormGroup({
        allowedContentType: new FormControl<string>('')
    });
    cacheMethodForm = new FormGroup({
        cacheMethod: new FormControl<string>('')
    });

    form = new FormGroup({
        name: new FormControl<string>(""),
        upstream: new FormControl<Upstream>(<Upstream>{}),
        static: new FormControl<StaticServer>(<StaticServer>{}),
        redirect: new FormGroup({
            code: new FormControl<number>(500),
            url: new FormControl<string>('')
        }),
        paths: new FormControl<Array<string>>([]),
        methods: new FormControl<Array<string>>(['GET', 'POST', 'PUT', 'PATCH', 'DELETE']),
        allowed_methods: new FormControl<Array<string> | string>(['GET', 'HEAD', 'POST', 'OPTIONS', 'PUT', 'PATCH', 'DELETE']),
        allowed_content_type: new FormControl<Array<string> | string>([
            'application/x-www-form-urlencoded',
            'multipart/form-data',
            'text/xml',
            'application/xml',
            'application/soap+xml',
            'application/json'
        ]),
        monitor_only: new FormControl<boolean>(false),
        preserve_host: new FormControl<boolean>(true),
        upstream_host: new FormControl<string>(''),
        sensor: new FormControl<Sensor | null>(null, [
            (control) => {
                const val = control.value;
                return val && (val._id || val.name) ? null : { required: true };
            }
        ]),
        cache_methods: new FormControl<Array<string>>([]),
        type: new FormControl<RouteType>(RouteType.UPSTREAM),
    });

    constructor(
        private dialogRef: MatDialogRef<any>,
        private dialog: MatDialog,
        private upstreamService: UpstreamService,
        private staticService: StaticService,
        private sensorService: SensorService,
        private cdr: ChangeDetectorRef,
        @Inject(MAT_DIALOG_DATA) public routeData: Route
    ) {
        this.isAddMode = false;
    }

    openSensorGeoipDialog(): void {
        const selectedSensor = this.form.get('sensor')?.value;
        if (!selectedSensor || !selectedSensor._id) {
            return;
        }

        const openWithSensor = (sensor: Sensor) => {
            const dialogRef = this.dialog.open(SensorGeoipDialogComponent, {
                width: '800px',
                maxWidth: '95vw',
                maxHeight: '90vh',
                data: {
                    sensorId: sensor._id,
                    sensor: sensor,
                    sensorName: sensor.name,
                    geo_codes: sensor.security?.geo_codes || [],
                    editable: true
                }
            });

            dialogRef.afterClosed().subscribe((result) => {
                if (result && result.updated && result.sensor) {
                    this.form.patchValue({ sensor: result.sensor });
                    const idx = this._sensors.findIndex(s => s._id === result.sensor._id);
                    if (idx !== -1) {
                        this._sensors[idx] = result.sensor;
                    }
                    this.cdr.markForCheck();
                }
            });
        };

        if (!selectedSensor.security || !Array.isArray(selectedSensor.security.geo_codes)) {
            this.sensorService.getById(selectedSensor._id).subscribe((fullSensor) => {
                openWithSensor(fullSensor);
            });
        } else {
            openWithSensor(selectedSensor);
        }
    }

    ngOnInit(): void {
        this.upstreamService.get().subscribe(data => {
            this._upstreams = data.data || [];
            if (this.routeData && this.routeData.upstream) {
                const found = this._upstreams.find(u => this.compareFn(u, this.routeData.upstream));
                if (found) {
                    this.form.get('upstream')?.setValue(found);
                }
            }
            this.cdr.detectChanges();
        });

        this.sensorService.get().subscribe(data => {
            this._sensors = data.data || [];
            if (this.isAddMode) {
                this.form.get('sensor')?.setValue(this._sensors[0]);
            } else if (this.routeData && this.routeData.sensor) {
                const found = this._sensors.find(s => this.compareFn(s, this.routeData.sensor));
                if (found) {
                    this.form.get('sensor')?.setValue(found);
                }
            }
            this.cdr.detectChanges();
        });
        this.isAddMode = !this.routeData;
        if (!this.isAddMode) {
            this.form.patchValue({
                name: this.routeData.name,
                upstream: this.routeData.upstream,
                static: this.routeData.static,
                redirect: this.routeData.redirect,
                paths: this.routeData.paths,
                methods: this.routeData.methods,
                allowed_methods: this.routeData.allowed_methods || ['GET', 'HEAD', 'POST', 'OPTIONS', 'PUT', 'PATCH', 'DELETE'],
                allowed_content_type: this.routeData.allowed_content_type || [
                    'application/x-www-form-urlencoded',
                    'multipart/form-data',
                    'text/xml',
                    'application/xml',
                    'application/soap+xml',
                    'application/json'
                ],
                monitor_only: this.routeData.monitor_only,
                preserve_host: this.routeData.preserve_host !== false,
                upstream_host: this.routeData.upstream_host || '',
                sensor: this.routeData.sensor,
                type: this.routeData.type,
                cache_methods: this.routeData.cache_methods || []
            });
            this.cdr.detectChanges();
        }
    }

    get isStaticUpstream(): boolean {
        return String(this.form.value.upstream?.type || '').toLowerCase() === 'static';
    }

    onCancel() {
        this.dialogRef.close();
    }

    onSubmit() {
        if (this.form.status === "INVALID") {
            this.form.markAllAsTouched();
            return;
        }
        let data = this.form.value as Route;
        this.dialogRef.close(data);
    }

    onAddPath(): void {
        const pathControl = this.pathForm.get('path');
        if (!pathControl || pathControl.invalid || !pathControl.value) {
            return;
        }
        const data = pathControl.value.trim();
        if (!data) return;

        const currentPaths = (this.form.get('paths')?.value || []).slice();
        if (!currentPaths.includes(data)) {
            currentPaths.push(data);
            this.form.get('paths')?.setValue(currentPaths);
        }
        this.pathForm.reset({ path: '' });
        pathControl.setErrors(null);
    }

    onRemovePath(keyword: any): void {
        const currentPaths = (this.form.get('paths')?.value || []).filter((p: string) => p !== keyword);
        this.form.get('paths')?.setValue(currentPaths);
    }

    onAddMethod(): void {
        let data = this.methodForm.value.method as string;
        this.form.value.methods?.push(data);
        this.methodForm.reset();
    }

    onRemoveMethod(keyword: any): void {
        if (this.form.value.methods != null) {
            let index = this.form.value.methods.indexOf(keyword);
            if (index >= 0) {
                this.form.value.methods.splice(index, 1);
            }
        }
    }

    onAddCacheMethod(): void {
        let data = this.cacheMethodForm.value.cacheMethod as string;
        this.form.value.cache_methods?.push(data);
        this.cacheMethodForm.reset();
    }

    onRemoveCacheMethod(keyword: any): void {
        if (this.form.value.cache_methods != null) {
            let index = this.form.value.cache_methods.indexOf(keyword);
            if (index >= 0) {
                this.form.value.cache_methods.splice(index, 1);
            }
        }
    }

    onAddAllowedMethod(): void {
        let data = this.allowedMethodForm.value.allowedMethod as string;
        if (!data) return;
        let current = this.getArrayVal(this.form.value.allowed_methods);
        if (!current.includes(data)) {
            current.push(data);
            this.form.get('allowed_methods')?.setValue(current);
        }
        this.allowedMethodForm.reset();
    }

    onRemoveAllowedMethod(keyword: any): void {
        let current = this.getArrayVal(this.form.value.allowed_methods);
        let index = current.indexOf(keyword);
        if (index >= 0) {
            current.splice(index, 1);
            this.form.get('allowed_methods')?.setValue(current);
        }
    }

    filterActiveAllowedMethod(list: string[]): string[] {
        const selected = this.getArrayVal(this.form.value.allowed_methods);
        return list.filter(item => !selected.includes(item));
    }

    onAddAllowedContentType(selectedValue?: string): void {
        const raw = (selectedValue ?? this.allowedContentTypeForm.value.allowedContentType ?? '').trim();
        if (!raw) return;
        const tokens = raw.split(/[\s,]+/).map(t => t.trim()).filter(Boolean);
        const current = this.getArrayVal(this.form.value.allowed_content_type);
        let changed = false;
        for (const token of tokens) {
            if (!current.includes(token)) {
                current.push(token);
                changed = true;
            }
        }
        if (changed) {
            this.form.get('allowed_content_type')?.setValue(current);
            this.form.markAsTouched();
        }
        this.allowedContentTypeForm.reset();
    }

    onRemoveAllowedContentType(keyword: any): void {
        let current = this.getArrayVal(this.form.value.allowed_content_type);
        let index = current.indexOf(keyword);
        if (index >= 0) {
            current.splice(index, 1);
            this.form.get('allowed_content_type')?.setValue(current);
        }
    }

    filterActiveAllowedContentType(list: string[]): string[] {
        const selected = this.getArrayVal(this.form.value.allowed_content_type);
        const query = (this.allowedContentTypeForm.value.allowedContentType || '').trim().toLowerCase();
        return list.filter(item => !selected.includes(item) && (!query || item.toLowerCase().includes(query)));
    }

    getArrayVal(val: any): string[] {
        if (!val) return [];
        if (typeof val === 'string') return val.split(' ').filter(x => x);
        return [...val];
    }

    compareFn(object1: any, object2: any) {
        if (!object1 || !object2) return false;
        if (typeof object1 === 'string' && typeof object2 === 'object') {
            return object1 === object2.name || object1 === String(object2._id);
        }
        if (typeof object2 === 'string' && typeof object1 === 'object') {
            return object2 === object1.name || object2 === String(object1._id);
        }
        if (object1._id != null && object2._id != null) {
            return String(object1._id) === String(object2._id);
        }
        if (object1.name && object2.name) {
            return object1.name === object2.name;
        }
        return object1 === object2;
    }

    get f(): { [key: string]: AbstractControl } {
        return this.form.controls;
    }
}