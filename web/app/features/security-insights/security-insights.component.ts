import { ChangeDetectorRef, Component, OnDestroy, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatMenuModule } from '@angular/material/menu';
import { MatDividerModule } from '@angular/material/divider';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import Chart from 'chart.js/auto';
import moment from 'moment';

import { TransactionService } from 'app/services/transaction.service';
import { RuleService } from 'app/services/sensor.service';
import {
    DetectionOnlyRouteItem,
    DetectionOnlyServiceGroup,
    InsightBucket,
    InsightCategoryItem,
    InsightRuleItem,
    SecurityInsightsDecision,
    SecurityInsightsFilter,
    SecurityInsightsResponse,
    SilentSignalRouteItem,
} from 'app/models/transaction';
import { DateRangeDialogComponent } from 'app/shared/components/date-range-dialog/date-range-dialog.component';
import { RuleFormDialogComponent } from 'app/shared/components/rule-form-dialog/rule-form-dialog.component';
import { ByteFormatPipe } from 'app/shared/pipes/byte-format.pipe';

@Component({
    selector: 'app-security-insights',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        MatCardModule,
        MatButtonModule,
        MatIconModule,
        MatFormFieldModule,
        MatSelectModule,
        MatProgressBarModule,
        MatChipsModule,
        MatTooltipModule,
        MatDialogModule,
        MatMenuModule,
        MatDividerModule,
        TranslatePipe,
        ByteFormatPipe,
    ],
    templateUrl: './security-insights.component.html',
    styleUrl: './security-insights.component.css',
})
export class SecurityInsightsComponent implements OnInit, OnDestroy {
    isLoading = false;
    isRefreshing = false;
    hasError = false;
    insights: SecurityInsightsResponse | null = null;
    refreshIntervalSeconds = 0;
    private autoRefreshTimer: any = null;

    activeRangeLabelKey: string | null = 'TRANSACTION.DATE_RANGE.PRESET_15M';
    private activeRangeDurationMs: number | null = 15 * 60 * 1000;
    startDate: Date = moment.utc().subtract(15, 'minutes').toDate();
    endDate: Date = moment.utc().toDate();

    selectedService = '';
    selectedRoute = '';
    selectedSensor = '';
    selectedAuditMode = '';
    selectedDecision: SecurityInsightsDecision = 'all';
    expandedCategory: string | null = null;
    expandedSilentService: string | null = null;
    expandedDetectionOnlyService: number | null = null;

    private timelineChart: Chart | null = null;
    private decisionChart: Chart | null = null;
    private bandwidthChart: Chart | null = null;

    constructor(
        private transactionService: TransactionService,
        private ruleService: RuleService,
        private dialog: MatDialog,
        private router: Router,
        private translate: TranslateService,
        private cdr: ChangeDetectorRef
    ) {}

    ngOnInit(): void {
        this.applyDefaultRange();
    }

    ngOnDestroy(): void {
        this.stopAutoRefresh();
        this.destroyCharts();
    }

    get currentRefreshLabel(): string {
        switch (this.refreshIntervalSeconds) {
            case 5:
                return 'SECURITY_INSIGHTS.REFRESH.5S';
            case 10:
                return 'SECURITY_INSIGHTS.REFRESH.10S';
            case 15:
                return 'SECURITY_INSIGHTS.REFRESH.15S';
            case 30:
                return 'SECURITY_INSIGHTS.REFRESH.30S';
            case 60:
                return 'SECURITY_INSIGHTS.REFRESH.60S';
            default:
                return 'SECURITY_INSIGHTS.REFRESH.OFF';
        }
    }

    onRefreshIntervalChange(seconds: number): void {
        this.refreshIntervalSeconds = seconds;
        this.stopAutoRefresh();
        if (this.refreshIntervalSeconds > 0) {
            this.startAutoRefresh();
        }
    }

    private startAutoRefresh(): void {
        this.stopAutoRefresh();
        if (this.refreshIntervalSeconds > 0) {
            this.autoRefreshTimer = setInterval(() => {
                this.refresh();
            }, this.refreshIntervalSeconds * 1000);
        }
    }

    private stopAutoRefresh(): void {
        if (this.autoRefreshTimer) {
            clearInterval(this.autoRefreshTimer);
            this.autoRefreshTimer = null;
        }
    }

    refresh(): void {
        this.isRefreshing = true;
        if (this.activeRangeDurationMs !== null) {
            const now = moment.utc();
            this.endDate = now.toDate();
            this.startDate = now.clone().subtract(this.activeRangeDurationMs, 'milliseconds').toDate();
        }
        this.loadInsights();
        setTimeout(() => {
            this.isRefreshing = false;
            this.cdr.markForCheck();
        }, 600);
    }

    get utcStartLabel(): string {
        return moment.utc(this.startDate).format('YYYY-MM-DD HH:mm');
    }

    get utcEndLabel(): string {
        const startM = moment.utc(this.startDate);
        const endM = moment.utc(this.endDate);
        if (startM.isSame(endM, 'day')) {
            return endM.format('HH:mm');
        }
        return endM.format('YYYY-MM-DD HH:mm');
    }

    get utcRangeLabel(): string {
        const startStr = moment.utc(this.startDate).format('YYYY-MM-DD HH:mm');
        const endStr = moment.utc(this.endDate).format('YYYY-MM-DD HH:mm');
        return `${startStr} – ${endStr} UTC`;
    }

    get blockedCount(): number | null {
        if (!this.insights) return null;
        return this.getDecisionCount('blocked');
    }

    get allowedCount(): number | null {
        if (!this.insights) return null;
        return this.getDecisionCount('allowed');
    }

    get blockedRateLabel(): string {
        if (!this.insights || !this.insights.known_decisions || this.blockedCount === null) {
            return '—';
        }
        return `${((this.blockedCount / this.insights.known_decisions) * 100).toFixed(1)}%`;
    }

    get allowedRateLabel(): string {
        if (!this.insights || !this.insights.total_events || this.allowedCount === null) {
            return '—';
        }
        return `${((this.allowedCount / this.insights.total_events) * 100).toFixed(1)}%`;
    }

    get detectionOnlyGroups(): DetectionOnlyServiceGroup[] {
        return this.insights?.detection_only_routes || [];
    }

    get detectionOnlyTotalRoutes(): number {
        return this.detectionOnlyGroups.reduce((acc, g) => acc + (g.route_count || 0), 0);
    }

    private getDecisionCount(key: string): number {
        const list = this.insights?.decisions || [];
        return list
            .filter((d) => d.key.toLowerCase() === key.toLowerCase())
            .reduce((acc, d) => acc + d.count, 0);
    }

    private applyDefaultRange(): void {
        this.activeRangeLabelKey = 'TRANSACTION.DATE_RANGE.PRESET_15M';
        this.activeRangeDurationMs = 15 * 60 * 1000;
        const now = moment.utc();
        this.endDate = now.toDate();
        this.startDate = now.clone().subtract(15, 'minutes').toDate();
        this.loadInsights();
    }

    openCustomRangeDialog(): void {
        const dialogRef = this.dialog.open(DateRangeDialogComponent, {
            width: '580px',
            maxWidth: '95vw',
            data: {
                start: this.startDate,
                end: this.endDate,
                useUtc: true,
            },
        });

        dialogRef.afterClosed().subscribe((result: { start?: Date; end?: Date; presetLabelKey?: string | null } | undefined) => {
            if (result?.start && result?.end) {
                this.startDate = moment.utc(result.start).toDate();
                this.endDate = moment.utc(result.end).toDate();
                this.activeRangeLabelKey = result.presetLabelKey ?? null;
                if (result.presetLabelKey && result.presetLabelKey !== 'TRANSACTION.DATE_RANGE.PRESET_YESTERDAY') {
                    this.activeRangeDurationMs = Math.max(60_000, moment.utc(this.endDate).diff(moment.utc(this.startDate)));
                } else {
                    this.activeRangeDurationMs = null;
                }
                this.loadInsights();
            }
        });
    }

    onFilterChange(): void {
        this.loadInsights();
    }

    resetFilters(): void {
        this.selectedService = '';
        this.selectedRoute = '';
        this.selectedSensor = '';
        this.selectedAuditMode = '';
        this.selectedDecision = 'all';
        this.applyDefaultRange();
    }

    loadInsights(): void {
        this.isLoading = true;
        this.hasError = false;

        const filter: SecurityInsightsFilter = {
            start: this.startDate,
            end: this.endDate,
            service: this.selectedService || undefined,
            route_name: this.selectedRoute || undefined,
            sensor: this.selectedSensor || undefined,
            audit_mode: this.selectedAuditMode || undefined,
            decision: this.selectedDecision,
        };

        this.transactionService.getSecurityInsights(filter).subscribe({
            next: (res: any) => {
                const payload: SecurityInsightsResponse = res?.data ? res.data : res;
                this.insights = payload;
                this.isLoading = false;
                this.cdr.detectChanges();
                setTimeout(() => this.renderCharts(), 0);
            },
            error: () => {
                this.isLoading = false;
                this.hasError = true;
                this.insights = null;
                this.destroyCharts();
                this.cdr.detectChanges();
            },
        });
    }

    barWidth(item: InsightBucket, list: InsightBucket[]): string {
        const max = list.reduce((m, x) => Math.max(m, x.count), 0);
        if (!max) return '0%';
        return `${Math.max(4, Math.round((item.count / max) * 100))}%`;
    }

    openRuleDetails(item: InsightRuleItem): void {
        const code = Number(item.rule_code);
        if (!isNaN(code) && code > 0) {
            this.ruleService.get_by_code(code).subscribe({
                next: (data: any) => {
                    this.dialog.open(RuleFormDialogComponent, {
                        data: {
                            rule: data?.data ? data.data : data,
                            mode: 'view',
                        },
                        width: '820px',
                        maxWidth: '92vw',
                    });
                },
                error: () => {
                    this.dialog.open(RuleFormDialogComponent, {
                        data: {
                            rule: {
                                code,
                                msg: item.message,
                                severity: item.severity,
                            },
                            mode: 'view',
                            initialTab: 'basic',
                        },
                        width: '820px',
                        maxWidth: '92vw',
                    });
                },
            });
            return;
        }

        this.dialog.open(RuleFormDialogComponent, {
            data: {
                rule: {
                    _id: item.rule_code,
                    msg: item.message,
                    severity: item.severity,
                },
                mode: 'view',
                initialTab: 'basic',
            },
            width: '820px',
            maxWidth: '92vw',
        });
    }

    private buildGlobalFiltersForDrilldown(): Record<string, any>[] {
        const filters: Record<string, any>[] = [];
        if (this.selectedService) filters.push({ 'service.name': this.selectedService });
        if (this.selectedRoute) filters.push({ route_name: this.selectedRoute });
        if (this.selectedSensor) filters.push({ 'sensor.name': this.selectedSensor });
        if (this.selectedAuditMode) filters.push({ 'audit.mode': this.selectedAuditMode });
        if (this.selectedDecision && this.selectedDecision !== 'all') {
            filters.push({ action: this.selectedDecision });
        }
        return filters;
    }

    toggleCategoryExpand(categoryId: string): void {
        this.expandedCategory = this.expandedCategory === categoryId ? null : categoryId;
    }

    toggleSilentServiceExpand(service: string): void {
        this.expandedSilentService = this.expandedSilentService === service ? null : service;
    }

    toggleDetectionOnlyServiceExpand(serviceId: number): void {
        this.expandedDetectionOnlyService = this.expandedDetectionOnlyService === serviceId ? null : serviceId;
    }

    openServiceEdit(serviceId: number): void {
        this.router.navigate(['/services/edit', serviceId]);
    }

    openDetectionOnlyRouteInLogs(service: string, item: DetectionOnlyRouteItem): void {
        const filters: Record<string, any>[] = [];
        if (service && service !== 'unknown') {
            filters.push({ 'service.name': service });
        }
        if (item.route && item.route !== 'unknown') {
            filters.push({ route_name: item.route });
        }
        if (item.sensor && item.sensor !== 'unknown') {
            filters.push({ 'sensor.name': item.sensor });
        }
        filters.push({ 'audit.mode': 'DetectionOnly' });
        this.router.navigate(['/threat-detection'], {
            state: {
                prefillInsights: {
                    start: this.startDate,
                    end: this.endDate,
                    filters,
                },
            },
        });
    }

    openCategoryInLogs(cat: InsightCategoryItem): void {
        const filters = this.buildGlobalFiltersForDrilldown();
        const ruleCodes = (cat.top_rules || []).map((r) => r.rule_code).filter((c) => c && c !== 'unknown');
        if (ruleCodes.length === 1) {
            filters.push({ 'audit.messages.rule_code': ruleCodes[0] });
        } else if (ruleCodes.length > 1) {
            filters.push({ 'audit.messages.rule_code': ruleCodes });
        }
        this.router.navigate(['/threat-detection'], {
            state: {
                prefillInsights: {
                    start: this.startDate,
                    end: this.endDate,
                    filters,
                },
            },
        });
    }

    openSourceInLogs(sourceIp: string): void {
        const filters = this.buildGlobalFiltersForDrilldown();
        if (sourceIp && sourceIp !== 'unknown') {
            filters.push({ 'source.ip': sourceIp });
        }
        this.router.navigate(['/threat-detection'], {
            state: {
                prefillInsights: {
                    start: this.startDate,
                    end: this.endDate,
                    filters,
                },
            },
        });
    }

    openLatencyGroupInLogs(service: string, route: string): void {
        const filters = this.buildGlobalFiltersForDrilldown();
        if (service && service !== 'unknown' && !this.selectedService) {
            filters.push({ 'service.name': service });
        }
        if (route && route !== 'unknown' && !this.selectedRoute) {
            filters.push({ route_name: route });
        }
        this.router.navigate(['/threat-detection'], {
            state: {
                prefillInsights: {
                    start: this.startDate,
                    end: this.endDate,
                    filters,
                },
            },
        });
    }

    openSilentServiceInLogs(service: string): void {
        const filters: Record<string, any>[] = [];
        if (this.selectedSensor) filters.push({ 'sensor.name': this.selectedSensor });
        filters.push({ action: 'allowed' });
        filters.push({ score: { $gt: 0 } });
        if (service && service !== 'unknown') {
            filters.push({ 'service.name': service });
        }
        this.router.navigate(['/threat-detection'], {
            state: {
                prefillInsights: {
                    start: this.startDate,
                    end: this.endDate,
                    filters,
                },
            },
        });
    }

    openSilentSignalInLogs(item: SilentSignalRouteItem): void {
        const filters: Record<string, any>[] = [];
        if (this.selectedSensor) filters.push({ 'sensor.name': this.selectedSensor });
        filters.push({ action: 'allowed' });
        filters.push({ score: { $gt: 0 } });
        if (item.service && item.service !== 'unknown') {
            filters.push({ 'service.name': item.service });
        }
        if (item.route && item.route !== 'unknown') {
            filters.push({ route_name: item.route });
        }
        if (item.uri && item.uri !== 'unknown') {
            filters.push({ 'http.request.uri': item.uri });
        }
        this.router.navigate(['/threat-detection'], {
            state: {
                prefillInsights: {
                    start: this.startDate,
                    end: this.endDate,
                    filters,
                },
            },
        });
    }

    severityClass(severity: string): string {
        switch ((severity || '').toLowerCase()) {
            case '2':
            case 'critical':
            case 'emergency':
            case 'alert':
                return 'sev-critical';
            case '3':
            case 'error':
            case '4':
            case 'warning':
                return 'sev-warn';
            default:
                return 'sev-info';
        }
    }

    private destroyCharts(): void {
        if (this.timelineChart) {
            this.timelineChart.destroy();
            this.timelineChart = null;
        }
        if (this.decisionChart) {
            this.decisionChart.destroy();
            this.decisionChart = null;
        }
        if (this.bandwidthChart) {
            this.bandwidthChart.destroy();
            this.bandwidthChart = null;
        }
    }

    toggleBandwidthDataset(datasetIndex: number): void {
        if (!this.bandwidthChart) return;
        const isVisible = this.bandwidthChart.isDatasetVisible(datasetIndex);
        this.bandwidthChart.setDatasetVisibility(datasetIndex, !isVisible);
        this.bandwidthChart.update();
        this.cdr.markForCheck();
    }

    isBandwidthDatasetVisible(datasetIndex: number): boolean {
        if (!this.bandwidthChart) return true;
        return this.bandwidthChart.isDatasetVisible(datasetIndex);
    }

    private formatBytesValue(bytes: number): string {
        if (!bytes) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
    }

    private renderCharts(): void {
        this.destroyCharts();
        if (!this.insights || this.insights.total_events === 0) {
            return;
        }

        const timelineCanvas = document.getElementById('insights-timeline-chart') as HTMLCanvasElement | null;
        if (timelineCanvas) {
            const points = this.insights.timeline || [];
            const labels = points.map((p) => {
                if (this.insights?.granularity === 'day') {
                    return p.bucket.slice(0, 10);
                }
                return p.bucket.slice(11, 16) || p.bucket;
            });

            this.timelineChart = new Chart(timelineCanvas, {
                type: 'bar',
                data: {
                    labels,
                    datasets: [
                        {
                            label: this.translate.instant('SECURITY_INSIGHTS.PANELS.TOTAL_REQUESTS'),
                            data: points.map((p) => p.total),
                            backgroundColor: '#3b82f6',
                            borderRadius: 3,
                        },
                        {
                            label: this.translate.instant('SECURITY_INSIGHTS.DECISIONS.BLOCKED'),
                            data: points.map((p) => p.blocked),
                            backgroundColor: '#ef4444',
                            borderRadius: 3,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: { grid: { display: false } },
                        y: { beginAtZero: true },
                    },
                    plugins: {
                        legend: { position: 'bottom' },
                    },
                },
            });
        }

        const decisionCanvas = document.getElementById('insights-decision-chart') as HTMLCanvasElement | null;
        if (decisionCanvas) {
            const decisions = this.insights.decisions || [];
            const colorMap: Record<string, string> = {
                allowed: '#10b981',
                blocked: '#ef4444',
                warn: '#f59e0b',
                unknown: '#94a3b8',
            };

            this.decisionChart = new Chart(decisionCanvas, {
                type: 'doughnut',
                data: {
                    labels: decisions.map((d) => d.key.toUpperCase()),
                    datasets: [
                        {
                            data: decisions.map((d) => d.count),
                            backgroundColor: decisions.map((d) => colorMap[d.key.toLowerCase()] || '#64748b'),
                            borderWidth: 2,
                            borderColor: '#ffffff',
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '62%',
                    plugins: {
                        legend: { position: 'bottom' },
                    },
                },
            });
        }

        const bandwidthCanvas = document.getElementById('insights-bandwidth-chart') as HTMLCanvasElement | null;
        if (bandwidthCanvas) {
            const ctxB = bandwidthCanvas.getContext('2d');
            const points = this.insights.timeline || [];
            const labels = points.map((p) =>
                this.insights?.granularity === 'day' ? p.bucket.slice(0, 10) : (p.bucket.slice(11, 16) || p.bucket)
            );
            const bytesIn = points.map((p) => Number(p.bytes_in || 0));
            const bytesOut = points.map((p) => Number(p.bytes_out || 0));

            let bgIn: string | CanvasGradient = 'rgba(2, 132, 199, 0.15)';
            let bgOut: string | CanvasGradient = 'rgba(16, 185, 129, 0.15)';
            if (ctxB) {
                const gradientIn = ctxB.createLinearGradient(0, 0, 0, 220);
                gradientIn.addColorStop(0, 'rgba(2, 132, 199, 0.28)');
                gradientIn.addColorStop(0.7, 'rgba(2, 132, 199, 0.05)');
                gradientIn.addColorStop(1, 'rgba(2, 132, 199, 0.0)');
                bgIn = gradientIn;

                const gradientOut = ctxB.createLinearGradient(0, 0, 0, 220);
                gradientOut.addColorStop(0, 'rgba(16, 185, 129, 0.28)');
                gradientOut.addColorStop(0.7, 'rgba(16, 185, 129, 0.05)');
                gradientOut.addColorStop(1, 'rgba(16, 185, 129, 0.0)');
                bgOut = gradientOut;
            }

            this.bandwidthChart = new Chart(bandwidthCanvas, {
                type: 'line',
                data: {
                    labels,
                    datasets: [
                        {
                            label: this.translate.instant('SECURITY_INSIGHTS.PANELS.BYTES_IN'),
                            data: bytesIn,
                            borderColor: '#0284c7',
                            backgroundColor: bgIn,
                            fill: true,
                            tension: 0.35,
                            borderWidth: 2,
                            pointRadius: 0,
                            pointHoverRadius: 5,
                            pointHoverBackgroundColor: '#0284c7',
                            pointHoverBorderColor: '#ffffff',
                            pointHoverBorderWidth: 2,
                        },
                        {
                            label: this.translate.instant('SECURITY_INSIGHTS.PANELS.BYTES_OUT'),
                            data: bytesOut,
                            borderColor: '#10b981',
                            backgroundColor: bgOut,
                            fill: true,
                            tension: 0.35,
                            borderWidth: 2,
                            pointRadius: 0,
                            pointHoverRadius: 5,
                            pointHoverBackgroundColor: '#10b981',
                            pointHoverBorderColor: '#ffffff',
                            pointHoverBorderWidth: 2,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: { intersect: false, mode: 'index' },
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            callbacks: {
                                label: (context) => ` ${context.dataset.label}: ${this.formatBytesValue(context.parsed.y ?? 0)}`,
                            },
                        },
                    },
                    scales: {
                        x: { grid: { color: 'rgba(0, 0, 0, 0.04)' }, ticks: { maxTicksLimit: 8 } },
                        y: {
                            beginAtZero: true,
                            ticks: {
                                callback: (value) => this.formatBytesValue(Number(value)),
                            },
                        },
                    },
                },
            });
        }
    }
}
