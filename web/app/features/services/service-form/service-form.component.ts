import { Component, OnInit, ChangeDetectorRef } from '@angular/core';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';
import { AbstractControl, FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';
import { MatDialog } from '@angular/material/dialog';
import { CommonModule } from '@angular/common';
import { MatMomentDateModule } from '@angular/material-moment-adapter';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatChipsModule } from '@angular/material/chips';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatGridListModule } from '@angular/material/grid-list';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatListModule } from '@angular/material/list';
import { MatMenuModule } from '@angular/material/menu';
import { MatPaginatorModule } from '@angular/material/paginator';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatSortModule } from '@angular/material/sort';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe } from '@ngx-translate/core';
import { catchError, forkJoin, of } from 'rxjs';
import {
    ServiceBindFormDialogComponent
} from 'app/features/services/dialogs/service-bind-form-dialog/service-bind-form-dialog.component';
import {
    ServiceHeaderFormDialogComponent
} from 'app/features/services/dialogs/service-header-form-dialog/service-header-form-dialog.component';
import {
    ServiceRouteFormDialogComponent
} from 'app/features/services/dialogs/service-route-form-dialog/service-route-form-dialog.component';
import { ErrorDetailsDialogComponent } from 'app/shared/components/error-details-dialog/error-details-dialog.component';
import { Upstream } from 'app/models/upstream';
import { Sensor } from 'app/models/sensor';
import { Bind, Header, HeaderDirection, ProtocolType, Route, RouteType, Service } from 'app/models/service';
import { ServiceService } from 'app/services/service.service';
import { SensorService } from 'app/services/sensor.service';
import { NotificationService } from 'app/services/notification.service';
import { SensorGeoipDialogComponent } from 'app/features/sensors/dialogs/sensor-geoip-dialog/sensor-geoip-dialog.component';
import { DragDropModule } from '@angular/cdk/drag-drop';
import { MatExpansionModule } from '@angular/material/expansion';
import { Certificate } from "app/models/certificate";
import { CertificateService } from "app/services/certificate.service";
import { TlsProfile } from "app/models/tls-profile";
import { TlsProfileService } from "app/services/tls-profile.service";
import { MatStepper, MatStepperModule } from "@angular/material/stepper";
import { OAuthService } from "app/services/oauth.service";
import { minArrayLength } from 'app/shared/validators/min-array-length.validator';

@Component({
    selector: 'app-service-form',
    standalone: true,
    imports: [RouterModule, CommonModule, MatExpansionModule,
        ReactiveFormsModule, TranslatePipe,
        MatMomentDateModule, DragDropModule,
        MatSidenavModule, MatIconModule, MatButtonModule,
        MatListModule, MatCardModule, MatProgressBarModule, MatInputModule,
        MatTableModule, MatMenuModule, MatSortModule, MatTabsModule, MatGridListModule,
        MatTooltipModule, MatSelectModule, MatPaginatorModule, MatSlideToggleModule, MatCheckboxModule,
        MatFormFieldModule, MatChipsModule, MatStepperModule],
    templateUrl: './service-form.component.html',
    styleUrl: './service-form.component.css'
})
export class ServiceFormComponent implements OnInit {

    selectedTabIndex: number = 0;
    _certificates: Certificate[];
    _tlsProfiles: TlsProfile[];
    basicHeaders = [
        <Header>{ name: "X-Powered-By", content: "Hidden", direction: "RESPONSE" },
        <Header>{ name: "X-XSS-Protection", content: "1; mode=block", direction: "RESPONSE" },
        <Header>{ name: "X-Frame-Options", content: "SAMEORIGIN", direction: "RESPONSE" }
    ];
    isAddMode: boolean;
    bindingDS: MatTableDataSource<Bind>;
    bindingDC: string[] = ['port', 'protocol', 'ssl_upgrade', 'action'];

    responseHeaderDS: MatTableDataSource<Header>;
    requestHeaderDS: MatTableDataSource<Header>;
    headerDC: string[] = ['name', 'content', 'action'];

    routeDS: MatTableDataSource<Route>;
    routeDC: string[] = ['Name', 'Upstream Target', 'Location Paths', 'action'];

    sansForm = new FormGroup({
        cn: new FormControl<string>('')
    });

    compressionForm = new FormGroup({
        type: new FormControl<string>('')
    });

    form = new FormGroup({
        _id: new FormControl<string>(""),
        name: new FormControl<string>('', {
            validators: [
                Validators.required,
                Validators.minLength(4),
            ]
        }),
        body_limit: new FormControl<number>(10),
        timeout: new FormControl<number>(120),
        bindings: new FormControl<Array<Bind>>([] as Array<Bind>, {
            validators: [
                Validators.required,
                minArrayLength(1)
            ]
        }),
        headers: new FormControl<Array<Header>>([]),
        routes: new FormControl<Array<Route>>([]),
        inspect_level: new FormControl<number>(3),
        inbound_score: new FormControl<number>(15),
        outbound_score: new FormControl<number>(15),
        buffer: new FormControl<number>(256),
        compression_types: new FormControl<Array<string>>([
            'text/plain',
            'text/css',
            'application/json',
            'application/xml',
            'application/javascript',
            'text/xml',
            'application/xml+rss',
            'text/javascript'
        ]),
        rate_limit_per_sec: new FormControl<number>(256),
        sans: new FormControl<Array<string>>([], [Validators.required, minArrayLength(1)]),
        tls_profile: new FormControl<TlsProfile | null>(null),
        certificate: new FormControl<Certificate>({} as Certificate),

        ssl_client_auth: new FormControl<boolean>(false),
        ssl_client_ca: new FormControl<string>(''),
    });

    constructor(
        private route: ActivatedRoute,
        private router: Router,
        private confirmDialog: MatDialog,
        private notificationService: NotificationService,
        private serviceService: ServiceService,
        private sensorService: SensorService,
        private certificateService: CertificateService,
        private tlsProfileService: TlsProfileService,
        protected oauth: OAuthService,
        private cdr: ChangeDetectorRef,
    ) {
        this.responseHeaderDS = new MatTableDataSource<Header>();
        this.requestHeaderDS = new MatTableDataSource<Header>();
        this.routeDS = new MatTableDataSource<Route>;
        this.bindingDS = new MatTableDataSource<Bind>;
        this.isAddMode = false;
        this._certificates = [];
        this._tlsProfiles = [];
    }

    ngOnInit(): void {
        // Extract id from route params
        const { id } = this.route.snapshot.params;
        this.isAddMode = !id;

        this.form.get('bindings')?.valueChanges.subscribe(() => {
            this.syncCertificateValidator();
        });

        forkJoin({
            certs: this.certificateService.get().pipe(catchError(() => of({ data: [] } as any))),
            profiles: this.tlsProfileService.get().pipe(catchError(() => of({ data: [] } as any))),
        }).subscribe(({ certs, profiles }) => {
            this._certificates = certs?.data || [];
            this._tlsProfiles = profiles?.data || [];

            const defaultProfile =
                this._tlsProfiles.find((p) => p.is_default) ||
                this._tlsProfiles.find((p) => p.name === 'default-recommended-12-13-v1') ||
                this._tlsProfiles[0] ||
                null;

            if (!this.isAddMode) {
                this.serviceService.getById(id).subscribe(data => {
                    const routes = data.routes || [];
                    const selectedProfile = data.tls_profile
                        ? (this._tlsProfiles.find((p) => this.compareFn(p, data.tls_profile)) || data.tls_profile)
                        : defaultProfile;
                    this.form.patchValue({
                        _id: data._id as string,
                        name: data.name,
                        headers: data.headers,
                        bindings: data.bindings,
                        routes: routes,
                        body_limit: data.body_limit,
                        timeout: data.timeout,
                        buffer: data.buffer,
                        sans: data.sans,
                        compression_types: data.compression_types,
                        rate_limit_per_sec: data.rate_limit_per_sec,
                        certificate: data.certificate,
                        tls_profile: selectedProfile,
                        ssl_client_auth: data.ssl_client_auth,
                        ssl_client_ca: data.ssl_client_auth ? data.ssl_client_ca : ''
                    });

                    // Update data sources
                    this._splitHeaders(data.headers || []);
                    this.bindingDS.data = data.bindings || [];
                    this.routeDS.data = routes;
                    this.syncCertificateValidator();
                });
            } else {
                this.form.get('headers')?.setValue(this.basicHeaders);
                this._splitHeaders(this.basicHeaders);
                this.form.get('bindings')?.setValue([{ 'port': 80, 'protocol': ProtocolType.HTTP, 'ssl_upgrade': false }] as Array<Bind>);
                this.bindingDS.data = this.form.get('bindings')?.value as Array<Bind>;
                this.form.get('tls_profile')?.setValue(defaultProfile);
            }
        });
    }

    private syncCertificateValidator(): void {
        const certCtrl = this.form.get('certificate');
        if (!certCtrl) {
            return;
        }
        if (this.hasSslSupport()) {
            certCtrl.setValidators((control) => {
                const val = control.value;
                return val && (val._id || val.name) ? null : { required: true };
            });
        } else {
            certCtrl.clearValidators();
        }
        certCtrl.updateValueAndValidity({ emitEvent: false });
    }

    hasSslSupport() {
        if (this.form.value.bindings)
            for (const binding of this.form.value.bindings) {
                if (binding.protocol == 'HTTPS') {
                    return true;
                }
            }
        return false;
    }

    onAddCN(): void {
        const formData = this.sansForm.value.cn as string;
        const currentSans = this.form.get('sans')?.value || [];
        this.form.get('sans')?.setValue([...currentSans, formData]);
        this.sansForm.reset();
    }

    onRemoveCN(keyword: any): void {
        const currentSans = this.form.get('sans')?.value || [];
        this.form.get('sans')?.setValue(currentSans.filter((item: string) => item !== keyword));
    }

    moveRoute(event: any) {
        const currentRoutes = (this.routeDS.data || []).slice();
        const element = currentRoutes[event.previousIndex];
        currentRoutes.splice(event.previousIndex, 1);
        currentRoutes.splice(event.currentIndex, 0, element);
        this.form.get('routes')?.setValue(currentRoutes);
        this.routeDS.data = currentRoutes;
        this.cdr.detectChanges();
    }

    onNextDetails(stepper: MatStepper) {
        stepper.next();
    }

    onSubmit() {
        this.syncCertificateValidator();
        if (this.form.status === "INVALID") {
            this.form.markAllAsTouched();
            let detailsObj: any = {};
            Object.keys(this.form.controls)
                .forEach(k => {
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
                        url: '/api/v1/service',
                        details: detailsObj
                    },
                    width: '860px',
                    maxWidth: '94vw'
                });
            }
            return;
        }
        let _data: Service = JSON.parse(JSON.stringify(this.form.value));
        _data.routes = JSON.parse(JSON.stringify(this.routeDS.data || []));

        if (_data._id === "") {
            Reflect.deleteProperty(_data, '_id');
        }

        if (!this.hasSslSupport()) {
            (_data as any).certificate = null;
            (_data as any).tls_profile = null;
        } else {
            if (_data.certificate?._id) {
                _data.certificate = { "_id": _data.certificate._id } as Certificate;
            }
            const selectedProfile = this.form.get('tls_profile')?.value;
            if (selectedProfile?._id) {
                _data.tls_profile = { _id: selectedProfile._id } as TlsProfile;
            } else {
                Reflect.deleteProperty(_data, 'tls_profile');
            }
        }

        for (let r of _data.routes) {
            if (r.sensor) {
                r.sensor = {
                    "_id": r.sensor._id
                } as any;
            }
            if (r.type == RouteType.UPSTREAM) {
                Reflect.deleteProperty(r, 'redirect');
                Reflect.deleteProperty(r, 'static');
                if (r.upstream) {
                    r.upstream = { "_id": r.upstream._id } as Upstream;
                }
            } else if (r.type == RouteType.REDIRECT) {
                Reflect.deleteProperty(r, 'static');
                Reflect.deleteProperty(r, 'upstream');
            } else if (r.type == RouteType.STATIC) {
                Reflect.deleteProperty(r, 'redirect');
                Reflect.deleteProperty(r, 'upstream');
            }
        }

        if (this.isAddMode) {
            this.serviceService.save(_data).subscribe((data) => {
                this.router.navigate(['/services']);
                this.notificationService.openSnackBar('Service saved');
            });
        } else {
            this.serviceService.update(_data._id as string, _data).subscribe((data) => {
                this.router.navigate(['/services']);
                this.notificationService.openSnackBar('Service updated');
            });
        }
    }

    onBindRemove(index: number) {
        const data = (this.bindingDS.data || []).slice();
        data.splice(index, 1);
        this.bindingDS.data = data;
        this.form.get('bindings')?.setValue(data);
        this.cdr.detectChanges();
    }

    onAddBind() {
        let excludeList = [] as Array<string>;
        for (const b of this.bindingDS.data) {
            excludeList.push(b.protocol);
        }
        const dialogRef = this.confirmDialog.open(ServiceBindFormDialogComponent, {
            width: '450px',
            data: {
                bind: {} as Bind,
                supportedProtocols: ['HTTP', 'HTTPS'].filter(item => !excludeList.includes(item)) as Array<string>
            }
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result) {
                const data = [...(this.bindingDS.data || []), result];
                this.bindingDS.data = data;
                this.form.get('bindings')?.setValue(data);
                this.cdr.detectChanges();
            }
        });
    }

    onEditBind(index: number) {
        const dialogRef = this.confirmDialog.open(ServiceBindFormDialogComponent,
            {
                width: '450px',
                maxWidth: '95vw',
                data: this.bindingDS.data[index]
            });

        dialogRef.afterClosed().subscribe(result => {
            if (result) {
                this.onBindRemove(index);
                const data = [...(this.bindingDS.data || []), result];
                this.bindingDS.data = data;
                this.form.get('bindings')?.setValue(data);
                this.cdr.detectChanges();
            }
        });
    }

    private _splitHeaders(headers: Header[]) {
        const normalized = (headers || []).map(h => ({
            ...h,
            direction: (h.direction === 'REQUEST' ? 'REQUEST' : 'RESPONSE') as HeaderDirection,
        }));
        this.responseHeaderDS.data = normalized.filter(h => h.direction !== 'REQUEST');
        this.requestHeaderDS.data = normalized.filter(h => h.direction === 'REQUEST');
    }

    private _syncHeadersForm() {
        const merged = [
            ...(this.responseHeaderDS.data || []),
            ...(this.requestHeaderDS.data || []),
        ];
        this.form.get('headers')?.setValue(merged);
        this.cdr.detectChanges();
    }

    onRemoveHeader(direction: HeaderDirection, selectedIndex: number) {
        const targetDS = direction === 'REQUEST' ? this.requestHeaderDS : this.responseHeaderDS;
        const data = (targetDS.data || []).slice();
        data.splice(selectedIndex, 1);
        targetDS.data = data;
        this._syncHeadersForm();
    }

    onAddHeader(direction: HeaderDirection = 'RESPONSE') {
        const dialogRef = this.confirmDialog.open(ServiceHeaderFormDialogComponent, {
            width: '450px',
            maxWidth: '95vw',
            data: { direction },
        });

        dialogRef.afterClosed().subscribe((result: Header | undefined) => {
            if (result) {
                const dir: HeaderDirection = result.direction === 'REQUEST' ? 'REQUEST' : 'RESPONSE';
                const targetDS = dir === 'REQUEST' ? this.requestHeaderDS : this.responseHeaderDS;
                targetDS.data = [...(targetDS.data || []), { ...result, direction: dir }];
                this._syncHeadersForm();
            }
        });
    }

    onEditHeader(direction: HeaderDirection, index: number) {
        const sourceDS = direction === 'REQUEST' ? this.requestHeaderDS : this.responseHeaderDS;
        const currentHeader = sourceDS.data[index];
        const dialogRef = this.confirmDialog.open(ServiceHeaderFormDialogComponent, {
            width: '450px',
            maxWidth: '95vw',
            data: { ...currentHeader, direction },
        });

        dialogRef.afterClosed().subscribe((result: Header | undefined) => {
            if (result) {
                const newDir: HeaderDirection = result.direction === 'REQUEST' ? 'REQUEST' : 'RESPONSE';
                const updated: Header = { ...result, direction: newDir };
                if (newDir === direction) {
                    const data = (sourceDS.data || []).slice();
                    data[index] = updated;
                    sourceDS.data = data;
                } else {
                    const src = (sourceDS.data || []).slice();
                    src.splice(index, 1);
                    sourceDS.data = src;
                    const destDS = newDir === 'REQUEST' ? this.requestHeaderDS : this.responseHeaderDS;
                    destDS.data = [...(destDS.data || []), updated];
                }
                this._syncHeadersForm();
            }
        });
    }

    onRemoveRoute(index: number) {
        const currentRoutes = (this.routeDS.data || []).slice();
        currentRoutes.splice(index, 1);
        this.form.get('routes')?.setValue(currentRoutes);
        this.routeDS.data = currentRoutes;
        this.cdr.detectChanges();
    }

    onAddRoute() {
        const dialogRef = this.confirmDialog.open(ServiceRouteFormDialogComponent, {
            width: '1020px',
            maxWidth: '96vw'
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result) {
                const currentRoutes = (this.routeDS.data || []).slice();
                const newRoutes = [...currentRoutes, result];
                this.form.get('routes')?.setValue(newRoutes);
                this.routeDS.data = newRoutes;
                this.cdr.detectChanges();
            }
        });
    }

    onEditRoute(index: number) {
        const targetRoute = this.routeDS.data[index];
        const dialogRef = this.confirmDialog.open(ServiceRouteFormDialogComponent, {
            width: '1020px',
            maxWidth: '96vw',
            data: targetRoute
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result) {
                if (targetRoute && targetRoute._id) {
                    result._id = targetRoute._id;
                }
                const currentRoutes = (this.routeDS.data || []).slice();
                currentRoutes[index] = result;
                this.form.get('routes')?.setValue(currentRoutes);
                this.routeDS.data = currentRoutes;
                this.cdr.detectChanges();
            }
        });
    }

    get selectedTlsProfile(): TlsProfile | null {
        return this.form.get('tls_profile')?.value || null;
    }

    onAddCompressionType(): void {
        const formData = this.compressionForm.value.type as string;
        const currentTypes = this.form.get('compression_types')?.value || [];
        this.form.get('compression_types')?.setValue([...currentTypes, formData]);
        this.compressionForm.reset();
    }

    onRemoveCompressionType(keyword: any): void {
        if (this.form.value.compression_types != null) {
            let index = this.form.value.compression_types.indexOf(keyword);
            if (index >= 0) {
                this.form.value.compression_types.splice(index, 1);
            }
        }
    }

    compareFn(object1: any, object2: any) {
        if (!object1 || !object2) return false;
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

    getPrimaryPaths(route: Route): string[] {
        if (!route?.paths || route.paths.length === 0) return [];
        return route.paths.slice(0, 2);
    }

    getRemainingPathsCount(route: Route): number {
        if (!route?.paths || route.paths.length <= 2) return 0;
        return route.paths.length - 2;
    }

    getRemainingPathsTooltip(route: Route): string {
        if (!route?.paths || route.paths.length <= 2) return '';
        const remaining = route.paths.slice(2);
        const maxShown = 15;
        if (remaining.length <= maxShown) {
            return remaining.join('\n');
        }
        return `${remaining.slice(0, maxShown).join('\n')}\n+${remaining.length - maxShown}...`;
    }

    getRouteGeoCodesCount(route: Route): number {
        if (!route || !route.sensor) return 0;
        if (route.sensor.security?.geo_codes_count !== undefined) {
            return route.sensor.security.geo_codes_count;
        }
        if (route.sensor.security?.geo_codes) {
            return route.sensor.security.geo_codes.length;
        }
        return 0;
    }

    openSensorGeoipDialog(route: Route, event?: Event): void {
        if (event) {
            event.stopPropagation();
        }
        if (!route || !route.sensor) {
            return;
        }

        const sensorId = route.sensor._id;
        const openDialog = (fullSensor: Sensor) => {
            const dialogRef = this.confirmDialog.open(SensorGeoipDialogComponent, {
                data: {
                    sensor: fullSensor,
                    sensorId: fullSensor._id,
                    sensorName: fullSensor.name || route.sensor.name,
                    geo_codes: fullSensor.security?.geo_codes || [],
                    editable: true
                },
                width: '800px',
                maxWidth: '95vw',
                maxHeight: '90vh'
            });

            dialogRef.afterClosed().subscribe(result => {
                if (result && result.updated) {
                    const updatedCodes = result.geo_codes || [];
                    const updatedSensor: Sensor = result.sensor || {
                        ...fullSensor,
                        security: {
                            ...(fullSensor.security || { reputation: [], trusted: [] }),
                            geo_codes: updatedCodes,
                            geo_codes_count: updatedCodes.length
                        }
                    };
                    route.sensor = updatedSensor;
                    const currentRoutes = (this.routeDS.data || []).slice();
                    this.routeDS.data = currentRoutes;
                    this.cdr.markForCheck();
                }
            });
        };

        if (sensorId) {
            this.sensorService.getById(String(sensorId)).subscribe({
                next: (sensor) => openDialog(sensor),
                error: () => openDialog(route.sensor)
            });
        } else {
            openDialog(route.sensor);
        }
    }
}