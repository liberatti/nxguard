import { Component, OnDestroy, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslatePipe } from '@ngx-translate/core';
import { finalize } from 'rxjs';

import { ConfigService } from 'app/services/config.service';
import { DateFormatPipe } from 'app/shared/pipes/date-format.pipe';

export interface OverviewNode {
    node_id: string;
    role: string;
    status: string;
    scn: string | null;
    scn_in_sync: boolean;
    version: string;
    last_check: string | null;
}

export interface SystemOverviewData {
    active_scn: string | null;
    pending_changes: {
        count: number;
        items: string[];
    };
    nodes: OverviewNode[];
    integrations: {
        logging_mode: string;
        elasticsearch: { status: string; url?: string; cluster_name?: string; number_of_nodes?: number };
        dashboards: { status: string; url?: string };
        ipxa: { status: string; url?: string };
        ai: { status: string; provider?: string; model?: string };
    };
    summary: {
        services: { total: number; active: number };
        upstreams: { total: number; healthy: number; unhealthy: number };
        sensors: number;
        certificates: { total: number; valid: number; expired: number };
        rule_categories: number;
    };
}

@Component({
    selector: 'app-system-overview',
    standalone: true,
    imports: [
        CommonModule,
        RouterModule,
        MatCardModule,
        MatButtonModule,
        MatIconModule,
        MatProgressBarModule,
        MatTableModule,
        MatTooltipModule,
        TranslatePipe,
        DateFormatPipe,
    ],
    templateUrl: './system-overview.component.html',
    styleUrl: './system-overview.component.css',
})
export class SystemOverviewComponent implements OnInit, OnDestroy {
    readonly isLoading = signal<boolean>(false);
    readonly hasError = signal<boolean>(false);
    readonly overview = signal<SystemOverviewData | null>(null);
    readonly nodeColumns: string[] = ['node_id', 'role', 'status', 'scn', 'version', 'last_check'];

    private refreshTimer: any = null;

    constructor(private configService: ConfigService) {}

    ngOnInit(): void {
        this.loadOverview();
        this.refreshTimer = setInterval(() => this.loadOverview(true), 30000);
    }

    ngOnDestroy(): void {
        if (this.refreshTimer) {
            clearInterval(this.refreshTimer);
            this.refreshTimer = null;
        }
    }

    loadOverview(silent = false): void {
        if (!silent) {
            this.isLoading.set(true);
        }
        this.hasError.set(false);
        this.configService.getOverview().pipe(
            finalize(() => {
                this.isLoading.set(false);
            })
        ).subscribe({
            next: (res: SystemOverviewData) => {
                this.overview.set(res);
            },
            error: () => {
                this.hasError.set(true);
            },
        });
    }

    getStatusBadgeClass(status?: string): string {
        switch ((status || '').toLowerCase()) {
            case 'active':
            case 'green':
            case 'online':
            case 'configured':
                return 'badge-ok';
            case 'yellow':
                return 'badge-warn';
            case 'stopped':
            case 'red':
            case 'offline':
            case 'auth_error':
                return 'badge-err';
            default:
                return 'badge-muted';
        }
    }

    getIntegrationStatusKey(status?: string): string {
        switch ((status || '').toLowerCase()) {
            case 'green':
                return 'SYSTEM_OVERVIEW.STATUS.GREEN';
            case 'yellow':
                return 'SYSTEM_OVERVIEW.STATUS.YELLOW';
            case 'red':
                return 'SYSTEM_OVERVIEW.STATUS.RED';
            case 'online':
                return 'SYSTEM_OVERVIEW.STATUS.ONLINE';
            case 'configured':
                return 'SYSTEM_OVERVIEW.STATUS.CONFIGURED';
            case 'auth_error':
                return 'SYSTEM_OVERVIEW.STATUS.AUTH_ERROR';
            case 'offline':
                return 'SYSTEM_OVERVIEW.STATUS.OFFLINE';
            case 'disabled':
                return 'SYSTEM_OVERVIEW.STATUS.DISABLED';
            default:
                return 'SYSTEM_OVERVIEW.STATUS.NOT_CONFIGURED';
        }
    }
}
