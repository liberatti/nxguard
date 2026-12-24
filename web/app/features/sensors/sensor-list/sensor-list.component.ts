import {ChangeDetectorRef, Component, OnInit} from '@angular/core';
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
import {Router, RouterModule} from '@angular/router';
import {TranslatePipe} from '@ngx-translate/core';
import {ConfirmDialogComponent} from 'app/shared/components/confirm-dialog/confirm-dialog.component';
import {SensorGeoipDialogComponent} from 'app/features/sensors/dialogs/sensor-geoip-dialog/sensor-geoip-dialog.component';
import {SensorRblDialogComponent} from 'app/features/sensors/dialogs/sensor-rbl-dialog/sensor-rbl-dialog.component';
import {Sensor} from 'app/models/sensor';
import {SensorService} from 'app/services/sensor.service';
import {ConfigService} from 'app/services/config.service';
import {NotificationService} from 'app/services/notification.service';
import {DefaultPageMeta} from 'app/models/shared';
import {OAuthService} from "app/services/oauth.service";

@Component({
    selector: 'app-sensor-list',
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
    templateUrl: './sensor-list.component.html',
    styleUrl: './sensor-list.component.css'
})

export class SensorListComponent implements OnInit {
    sensorDC: string[] = ['name', 'description', 'geoip', 'reputation', 'action'];
    sensorDS: MatTableDataSource<Sensor>;
    sensorPA = new DefaultPageMeta();
    searchQuery: string = '';
    inUseFilter: string = '';
    isLoading: boolean = false;
    ipxaEnabled: boolean = false;

    constructor(
        private notificationService: NotificationService,
        private sensorService: SensorService,
        private configService: ConfigService,
        private confirmDialog: MatDialog,
        private router: Router,
        private cdr: ChangeDetectorRef,
        protected oauth: OAuthService,
    ) {
        this.sensorDS = new MatTableDataSource<Sensor>;
    }

    getGeoCodes(element: Sensor): string[] {
        return element?.security?.geo_codes || [];
    }

    getGeoCodesCount(element: Sensor): number {
        return this.getGeoCodes(element).length;
    }

    openGeoipDialog(element: Sensor, event?: MouseEvent): void {
        if (event) {
            event.stopPropagation();
        }
        if (!this.ipxaEnabled) {
            return;
        }
        const dialogRef = this.confirmDialog.open(SensorGeoipDialogComponent, {
            data: {
                sensor: element,
                sensorId: element._id,
                sensorName: element.name,
                geo_codes: this.getGeoCodes(element),
                editable: true
            },
            width: '800px',
            maxWidth: '95vw'
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result && result.updated) {
                const newCodes = result.geo_codes || [];
                if (!element.security) {
                    element.security = { reputation: [], trusted: [], geo_codes: newCodes, geo_codes_count: newCodes.length };
                } else {
                    element.security.geo_codes = newCodes;
                    element.security.geo_codes_count = newCodes.length;
                }
            }
        });
    }

    getReputation(element: Sensor): string[] {
        return element?.security?.reputation || [];
    }

    getReputationCount(element: Sensor): number {
        return this.getReputation(element).length;
    }

    openRblDialog(element: Sensor, event?: MouseEvent): void {
        if (event) {
            event.stopPropagation();
        }
        if (!this.ipxaEnabled) {
            return;
        }
        const dialogRef = this.confirmDialog.open(SensorRblDialogComponent, {
            data: {
                sensor: element,
                sensorId: element._id,
                sensorName: element.name,
                reputation: this.getReputation(element),
                editable: true
            },
            width: '800px',
            maxWidth: '95vw',
            maxHeight: '90vh'
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result && result.updated) {
                const newFeeds = result.reputation || [];
                if (!element.security) {
                    element.security = { reputation: newFeeds, trusted: [], geo_codes: [], reputation_count: newFeeds.length };
                } else {
                    element.security.reputation = newFeeds;
                    element.security.reputation_count = newFeeds.length;
                }
            }
        });
    }

    ngOnInit(): void {
        this.configService.isIpxaEnabled(this.oauth.isRole('superuser')).subscribe(enabled => {
            this.ipxaEnabled = enabled;
            this.cdr.markForCheck();
        });
        this.updateGridTable();
    }

    applyFilter(): void {
        this.sensorPA.page = 1;
        this.updateGridTable();
    }

    clearFilter(): void {
        this.searchQuery = '';
        this.applyFilter();
    }

    clearAllFilters(): void {
        this.searchQuery = '';
        this.inUseFilter = '';
        this.applyFilter();
    }

    get hasActiveFilters(): boolean {
        return !!(this.searchQuery.trim() || this.inUseFilter);
    }

    updateGridTable() {
        this.isLoading = true;
        this.sensorService.searchFiltered(this.sensorPA, this.searchQuery, {
            in_use: this.inUseFilter || undefined,
        }).subscribe({
            next: (data) => {
                this.isLoading = false;
                if (data && data.metadata) {
                    this.sensorDS.data = data.data || [];
                    this.sensorPA.total_elements = data.metadata.total_elements;
                } else {
                    this.sensorDS.data = [];
                    this.sensorPA.total_elements = 0;
                }
            },
            error: () => {
                this.isLoading = false;
                this.sensorDS.data = [];
                this.sensorPA.total_elements = 0;
            }
        });
    }

    nextPage(event: PageEvent) {
        this.sensorPA.page = event.pageIndex + 1;
        this.sensorPA.per_page = event.pageSize;
        this.updateGridTable();
    }

    onSave() {
        this.sensorService.get(this.sensorPA).subscribe(data => {
            this.updateGridTable();
        });
    }

    onClone(dto: Sensor): void {
        if (!dto._id) {
            return;
        }
        this.router.navigate(['/sensors/add'], {
            queryParams: { clone: dto._id },
        });
    }

    onRemove(dto: Sensor) {
        const dialogRef = this.confirmDialog.open(ConfirmDialogComponent, {
            data: {title: "Confirm sensor removal ", message: "Remove " + dto.name},
        });

        dialogRef.afterClosed().subscribe(result => {
            if (result && dto._id) {
                this.sensorService.removeById(dto._id).subscribe(() => {
                    this.updateGridTable();
                    this.notificationService.openSnackBar('Sensor removed');
                });
            }
        });
    }
}