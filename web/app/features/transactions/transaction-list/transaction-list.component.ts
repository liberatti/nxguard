import {Component, OnDestroy, OnInit, signal, ViewChild} from '@angular/core';
import {MatTableDataSource, MatTableModule} from '@angular/material/table';
import {MatPaginatorModule, PageEvent} from '@angular/material/paginator';
import {MatDialog} from '@angular/material/dialog';
import {BreakpointObserver, Breakpoints} from '@angular/cdk/layout';
import {CommonModule} from '@angular/common';
import {FormControl, FormGroup, FormsModule, ReactiveFormsModule} from '@angular/forms';
import {MatMomentDateModule} from '@angular/material-moment-adapter';
import {MatButtonModule} from '@angular/material/button';
import {MatCardModule} from '@angular/material/card';
import {MatChipsModule} from '@angular/material/chips';
import {MatFormFieldModule} from '@angular/material/form-field';
import {MatIconModule} from '@angular/material/icon';
import {MatInputModule} from '@angular/material/input';
import {MatListModule} from '@angular/material/list';
import {MatMenuModule} from '@angular/material/menu';
import {MatDividerModule} from '@angular/material/divider';
import {MatProgressBarModule} from '@angular/material/progress-bar';
import {MatSelectModule} from '@angular/material/select';
import {MatSidenavModule} from '@angular/material/sidenav';
import {MatSlideToggleModule} from '@angular/material/slide-toggle';
import {MatSortModule} from '@angular/material/sort';
import {MatTooltipModule} from '@angular/material/tooltip';
import {RouterModule} from '@angular/router';
import {TranslatePipe} from '@ngx-translate/core';
import {DefaultPageMeta} from 'app/models/shared';
import {TransactionFilter, TransactionLog} from 'app/models/transaction';
import {TransactionService} from 'app/services/transaction.service';
import {DateFormatPipe} from 'app/shared/pipes/date-format.pipe';
import {ByteFormatPipe} from 'app/shared/pipes/byte-format.pipe';
import Chart from 'chart.js/auto';
import ChartDataLabels from 'chartjs-plugin-datalabels';
import 'chartjs-adapter-moment';
import moment from 'moment';
import Zoom from 'chartjs-plugin-zoom';
import {FormatterService} from 'app/services/formatter.service';
import {MatTabsModule} from '@angular/material/tabs';
import {MatDatepickerModule} from '@angular/material/datepicker';
import {MatButtonToggleModule} from '@angular/material/button-toggle';
import {MatGridListModule} from '@angular/material/grid-list';
import {MatExpansionModule} from '@angular/material/expansion';
import {animate, state, style, transition, trigger} from '@angular/animations';
import {TimeFormatPipe} from 'app/shared/pipes/time-format.pipe';
import {ThreatDetectionDetailsDialogComponent} from 'app/features/transactions/dialogs/threat-detection-details-dialog/threat-detection-details-dialog.component';
import {TransactionFilterDialogComponent} from 'app/features/transactions/dialogs/transaction-filter-dialog/transaction-filter-dialog.component';
import {MatRipple} from "@angular/material/core";
import {RuleFormDialogComponent} from "app/shared/components/rule-form-dialog/rule-form-dialog.component";
import {RuleService} from "app/services/sensor.service";
import {MatSnackBar} from '@angular/material/snack-bar';
import {MatSnackBarModule} from '@angular/material/snack-bar';
import {HighlightModule} from 'ngx-highlightjs';
import {HighlightLineNumbers} from 'ngx-highlightjs/line-numbers';
import {DateRangeDialogComponent} from 'app/shared/components/date-range-dialog/date-range-dialog.component';
import {GeoipDetailsDialogComponent} from 'app/features/transactions/dialogs/geoip-details-dialog/geoip-details-dialog.component';
import {RblDetailsDialogComponent} from 'app/features/transactions/dialogs/rbl-details-dialog/rbl-details-dialog.component';
import {NotificationService} from 'app/services/notification.service';

export interface ActionStat {
    action: string;
    count: number;
    percentage: number;
    color: { border: string; bg: string; point: string };
}

@Component({
    selector: 'app-transaction-list',
    standalone: true,
    animations: [
        trigger('detailExpand', [
            state('collapsed, void', style({ height: '0px', minHeight: '0', display: 'none' })),
            state('expanded', style({ height: '*' })),
            transition(
                'expanded <=> collapsed',
                animate('225ms cubic-bezier(0.4, 0.0, 0.2, 1)')
            ),
        ]),
    ],
    imports: [RouterModule, CommonModule, MatButtonToggleModule,
        ReactiveFormsModule, TranslatePipe, MatTabsModule, MatDatepickerModule,
        MatMomentDateModule, ByteFormatPipe, DateFormatPipe, TimeFormatPipe,
        MatSidenavModule, MatIconModule, MatButtonModule, MatGridListModule,
        MatListModule, MatCardModule, MatProgressBarModule, MatInputModule,
        MatTableModule, MatMenuModule, MatDividerModule, MatSortModule, MatExpansionModule,
        MatTooltipModule, MatSelectModule, MatPaginatorModule, MatSlideToggleModule,
        MatFormFieldModule, MatChipsModule, MatRipple, FormsModule, MatSnackBarModule],
    templateUrl: './transaction-list.component.html',
    styleUrl: './transaction-list.component.css',
})
export class TransactionListComponent implements OnInit, OnDestroy {
    readonly panelOpenState = signal(false);
    input_regex: string = "";
    logtime_start: Date = moment().subtract(1, 'day').toDate();
    logtime_end: Date = moment().toDate();
    form = new FormGroup({
        start: new FormControl<Date>(moment().subtract(1, 'day').toDate()),
        end: new FormControl<Date>(moment().toDate()),
        filters: new FormControl<Array<string>>([]),
    });

    totalTransactions: number = 0;
    actionStats: ActionStat[] = [];
    isChartZoomed: boolean = false;
    hasChartData: boolean = false;
    isLoading: boolean = false;
    isLoadingChart: boolean = false;
    isExporting: boolean = false;
    refreshIntervalSeconds: number = 0;
    isRefreshing: boolean = false;
    private autoRefreshTimer: ReturnType<typeof setInterval> | null = null;
    activeRangeLabelKey: string | null = null;
    savedDateRange: { start: Date; end: Date } = {
        start: moment().subtract(1, 'day').toDate(),
        end: moment().toDate(),
    };

    get formattedStartDate(): string {
        const start = this.form.get('start')?.value;
        if (!start) return '—';
        return moment(start).format('DD/MM/YY HH:mm');
    }

    get formattedEndDate(): string {
        const end = this.form.get('end')?.value;
        if (!end) return '—';
        const start = this.form.get('start')?.value;
        const startM = start ? moment(start) : null;
        const endM = moment(end);
        if (startM && startM.isSame(endM, 'day')) {
            return endM.format('HH:mm');
        }
        return endM.format('DD/MM/YY HH:mm');
    }

    get formattedDateRange(): string {
        const start = this.form.get('start')?.value;
        const end = this.form.get('end')?.value;
        if (!start || !end) return 'Select Date Range';
        const startM = moment(start);
        const endM = moment(end);
        
        if (startM.isSame(endM, 'day')) {
            return `${startM.format('DD/MM/YYYY HH:mm')} - ${endM.format('HH:mm')}`;
        }
        return `${startM.format('DD/MM/YY HH:mm')} - ${endM.format('DD/MM/YY HH:mm')}`;
    }

    transactionDC: string[] = ['expand', 'logtime', 'status', 'score', 'source', 'service', 'request_line', 'duration'];
    transactionDS: MatTableDataSource<TransactionLog>;
    transactionPA = new DefaultPageMeta();
    transactions: Array<TransactionLog> = [];
    currentRowSelected: TransactionLog = {} as TransactionLog;
    expandedElement: TransactionLog | null = null;

    actionColors: Record<string, { border: string; bg: string; point: string }> = {
        ALLOWED: { border: '#10b981', bg: 'rgba(16, 185, 129, 0.12)', point: '#10b981' },
        allowed: { border: '#10b981', bg: 'rgba(16, 185, 129, 0.12)', point: '#10b981' },
        BLOCKED: { border: '#ef4444', bg: 'rgba(239, 68, 68, 0.12)', point: '#ef4444' },
        blocked: { border: '#ef4444', bg: 'rgba(239, 68, 68, 0.12)', point: '#ef4444' },
        WARN: { border: '#f59e0b', bg: 'rgba(245, 158, 11, 0.12)', point: '#f59e0b' },
        warn: { border: '#f59e0b', bg: 'rgba(245, 158, 11, 0.12)', point: '#f59e0b' },
        PASSED: { border: '#10b981', bg: 'rgba(16, 185, 129, 0.12)', point: '#10b981' },
        ALLOW: { border: '#06b6d4', bg: 'rgba(6, 182, 212, 0.12)', point: '#06b6d4' },
        PASS: { border: '#10b981', bg: 'rgba(16, 185, 129, 0.12)', point: '#10b981' },
        DENY: { border: '#ef4444', bg: 'rgba(239, 68, 68, 0.12)', point: '#ef4444' },
        BLOCK: { border: '#dc2626', bg: 'rgba(220, 38, 38, 0.12)', point: '#dc2626' },
        REJECTED: { border: '#f97316', bg: 'rgba(249, 115, 22, 0.12)', point: '#f97316' },
    };

    fallbackPalette = [
        { border: '#8b5cf6', bg: 'rgba(139, 92, 246, 0.12)', point: '#8b5cf6' },
        { border: '#ec4899', bg: 'rgba(236, 72, 153, 0.12)', point: '#ec4899' },
        { border: '#3b82f6', bg: 'rgba(59, 130, 246, 0.12)', point: '#3b82f6' },
        { border: '#14b8a6', bg: 'rgba(20, 184, 166, 0.12)', point: '#14b8a6' },
        { border: '#64748b', bg: 'rgba(100, 116, 139, 0.12)', point: '#64748b' },
    ];

    private hexToRgba(hex: string, alpha: number): string {
        if (!hex) return `rgba(100, 116, 139, ${alpha})`;
        const cleanHex = hex.replace('#', '');
        if (cleanHex.length === 6) {
            const r = parseInt(cleanHex.substring(0, 2), 16);
            const g = parseInt(cleanHex.substring(2, 4), 16);
            const b = parseInt(cleanHex.substring(4, 6), 16);
            return `rgba(${r}, ${g}, ${b}, ${alpha})`;
        }
        return hex;
    }

    chart: any;
    chartConfig = {
        type: 'line',
        plugins: [ChartDataLabels],
        data: {
            labels: [],
            datasets: []
        },
        options: {
            layout: {
                padding: { top: 6, bottom: 2, left: 2, right: 6 }
            },
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                intersect: false,
                mode: 'index',
            },
            plugins: {
                legend: {
                    display: true,
                    position: 'top',
                    align: 'end',
                    labels: {
                        boxWidth: 8,
                        boxHeight: 8,
                        usePointStyle: true,
                        pointStyle: 'circle',
                        color: '#64748b',
                        font: { size: 11, weight: '600' },
                        padding: 12,
                    }
                },
                datalabels: {
                    display: false
                },
                tooltip: {
                    enabled: true,
                    backgroundColor: '#0f172a',
                    titleColor: '#f8fafc',
                    bodyColor: '#e2e8f0',
                    borderColor: 'rgba(255, 255, 255, 0.1)',
                    borderWidth: 1,
                    padding: 10,
                    cornerRadius: 8,
                    displayColors: true,
                    boxWidth: 8,
                    boxHeight: 8,
                    usePointStyle: true,
                    callbacks: {
                        title: (tooltipItems: any[]) => {
                            if (!tooltipItems || tooltipItems.length === 0) return '';
                            const item = tooltipItems[0];
                            const labelItem = this.chartConfig.data?.labels?.[item.dataIndex];
                            if (moment.isMoment(labelItem)) {
                                return labelItem.format('DD/MM/YYYY HH:mm:ss');
                            }
                            const rawTimestamp = item.parsed?.x ?? item.raw?.x;
                            if (rawTimestamp != null && !isNaN(Number(rawTimestamp))) {
                                return moment(Number(rawTimestamp)).format('DD/MM/YYYY HH:mm:ss');
                            }
                            return item.label || '';
                        },
                        label: (context: any) => {
                            const val = context.parsed.y ?? 0;
                            return ` ${context.dataset.label}: ${this.formatService.tpm(val)}`;
                        }
                    }
                },
                zoom: {
                    zoom: {
                        drag: {
                            enabled: true
                        },
                        mode: 'x',
                        onZoomComplete: (chartUpdate: any) => {
                            const xAxis = chartUpdate['chart'].scales['x'];
                            this.isChartZoomed = true;
                            this.activeRangeLabelKey = null;
                            this.form.get('start')?.setValue(xAxis.min);
                            this.form.get('end')?.setValue(xAxis.max);
                            this.onSearch();
                        },
                    }
                }
            },
            scales: {
                x: {
                    type: 'time',
                    grid: {
                        color: 'rgba(148, 163, 184, 0.08)',
                    },
                    ticks: {
                        color: '#64748b',
                        font: { size: 11 },
                        autoSkip: true,
                        autoSkipPadding: 45,
                        maxRotation: 0
                    },
                    time: {
                        displayFormats: {
                            millisecond: 'HH:mm:ss.SSS',
                            second: 'HH:mm:ss',
                            minute: 'HH:mm',
                            hour: 'HH:mm',
                            day: 'DD/MM',
                            week: 'DD/MM',
                            month: 'MM/YYYY',
                            year: 'YYYY'
                        }
                    },
                    border: {
                        display: false
                    }
                },
                y: {
                    grid: {
                        color: 'rgba(148, 163, 184, 0.08)',
                    },
                    ticks: {
                        color: '#64748b',
                        font: { size: 11 },
                        precision: 0,
                        callback: (value: any) => {
                            return this.formatService.tpm(value);
                        }
                    },
                    beginAtZero: true,
                    border: {
                        display: false
                    }
                }
            }
        },
    } as any;

    constructor(
        private transactionService: TransactionService,
        private confirmDialog: MatDialog,
        private responsive: BreakpointObserver,
        private formatService: FormatterService,
        private ruleService: RuleService,
        private snackBar: MatSnackBar,
        private notificationService: NotificationService
    ) {
        Chart.register(ChartDataLabels);
        Chart.register(Zoom);
        this.transactionDS = new MatTableDataSource<TransactionLog>;
        this.responsive.observe([Breakpoints.Small])
            .subscribe(result => {
                if (result.breakpoints[Breakpoints.Small]) {
                    this.transactionDC = ['expand', 'logtime', 'status', 'source', 'request_line'];
                } else {
                    this.transactionDC = ['expand', 'logtime', 'status', 'score', 'source', 'service', 'request_line', 'duration'];
                }
            });
    }

    isRowExpanded(row: any): boolean {
        if (!row || !this.expandedElement) return false;
        if (row === this.expandedElement) return true;
        if (row._id && this.expandedElement._id) {
            return row._id === this.expandedElement._id;
        }
        if (row.unique_id && this.expandedElement.unique_id) {
            return row.unique_id === this.expandedElement.unique_id;
        }
        return false;
    }

    expandCollapse(row: any) {
        if (!row) return;
        if (this.isRowExpanded(row)) {
            this.expandedElement = null;
            this.currentRowSelected = {} as TransactionLog;
        } else {
            this.expandedElement = row;
            this.currentRowSelected = row;
        }
    }

    ngOnInit(): void {
        const prefill = history.state?.prefillInsights;
        if (prefill) {
            if (prefill.start) {
                this.form.get('start')?.setValue(new Date(prefill.start));
            }
            if (prefill.end) {
                this.form.get('end')?.setValue(new Date(prefill.end));
            }
            if (Array.isArray(prefill.filters) && prefill.filters.length > 0) {
                this.form.get('filters')?.setValue(
                    prefill.filters.map((f: any) => (typeof f === 'string' ? f : JSON.stringify(f)))
                );
            }
            this.transactionPA.page = 1;
        }
        this.onSearch();
    }

    ngOnDestroy(): void {
        this.stopAutoRefresh();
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
                if (!this.isLoading) {
                    this.onRefresh();
                }
            }, this.refreshIntervalSeconds * 1000);
        }
    }

    private stopAutoRefresh(): void {
        if (this.autoRefreshTimer) {
            clearInterval(this.autoRefreshTimer);
            this.autoRefreshTimer = null;
        }
    }

    onRefresh(): void {
        this.isRefreshing = true;
        const now = moment().toDate();
        const start = this.form.get('start')?.value;
        const end = this.form.get('end')?.value;
        if (start && end) {
            const durationMs = moment(end).diff(moment(start));
            if (durationMs > 0 && durationMs <= 7 * 24 * 60 * 60 * 1000) {
                const newStart = moment(now).subtract(durationMs, 'milliseconds').toDate();
                this.form.get('start')?.setValue(newStart);
                this.form.get('end')?.setValue(now);
                this.savedDateRange = { start: newStart, end: now };
            } else {
                this.form.get('end')?.setValue(now);
                this.savedDateRange = { start, end: now };
            }
        }
        this.isChartZoomed = false;
        this.onSearch();
        setTimeout(() => {
            this.isRefreshing = false;
        }, 600);
    }

    onExportJson(): void {
        if (this.isExporting || this.isLoading || (this.transactionPA.total_elements || 0) === 0) {
            return;
        }
        this.isExporting = true;
        const filter = this.form.value as TransactionFilter;
        this.transactionService.exportJson(filter).subscribe({
            next: (blob: Blob) => {
                const url = window.URL.createObjectURL(blob);
                const anchor = document.createElement('a');
                anchor.href = url;
                anchor.download = `nxguard-transactions-${moment().format('YYYYMMDD-HHmmss')}.json`;
                document.body.appendChild(anchor);
                anchor.click();
                document.body.removeChild(anchor);
                setTimeout(() => window.URL.revokeObjectURL(url), 1000);
                this.isExporting = false;
                this.notificationService.openSnackBar('TRANSACTION.EXPORT.SUCCESS');
            },
            error: () => {
                this.isExporting = false;
                this.notificationService.openSnackBar('TRANSACTION.EXPORT.ERROR');
            }
        });
    }

    openDateRangeDialog(): void {
        const dialogRef = this.confirmDialog.open(DateRangeDialogComponent, {
            width: '580px',
            maxWidth: '95vw',
            data: {
                start: this.form.get('start')?.value,
                end: this.form.get('end')?.value,
            }
        });

        dialogRef.afterClosed().subscribe((result: { start: Date; end: Date; presetLabelKey?: string | null } | undefined) => {
            if (result) {
                this.savedDateRange = { start: result.start, end: result.end };
                this.activeRangeLabelKey = result.presetLabelKey ?? null;
                this.isChartZoomed = false;
                this.form.get('start')?.setValue(result.start);
                this.form.get('end')?.setValue(result.end);
                this.onSearch();
            }
        });
    }

    resetChartZoom(): void {
        this.form.get('start')?.setValue(this.savedDateRange.start);
        this.form.get('end')?.setValue(this.savedDateRange.end);
        this.activeRangeLabelKey = null;
        this.isChartZoomed = false;
        this.onSearch();
    }

    toggleDataset(action: string): void {
        if (!this.chart || !this.chart.data || !this.chart.data.datasets) return;
        const datasetIndex = this.chart.data.datasets.findIndex(
            (ds: any) => ds.label?.toUpperCase() === action.toUpperCase()
        );
        if (datasetIndex !== -1) {
            const isVisible = this.chart.isDatasetVisible(datasetIndex);
            this.chart.setDatasetVisibility(datasetIndex, !isVisible);
            this.chart.update();
        }
    }

    isDatasetHidden(action: string): boolean {
        if (!this.chart || !this.chart.data || !this.chart.data.datasets) return false;
        const datasetIndex = this.chart.data.datasets.findIndex(
            (ds: any) => ds.label?.toUpperCase() === action.toUpperCase()
        );
        if (datasetIndex !== -1) {
            return !this.chart.isDatasetVisible(datasetIndex);
        }
        return false;
    }

    renderTpmChart(data: any[]): void {
        if (this.chart != null) {
            this.chart.destroy();
            this.chart = null;
        }

        const labels: any[] = [];
        let datasets: any[] = [];
        let totalCount = 0;
        const statsMap: Record<string, number> = {};

        const canvas = document.getElementById('trn-chart') as HTMLCanvasElement;
        const ctx = canvas ? canvas.getContext('2d') : null;

        if (data && Array.isArray(data) && data.length > 0) {
            for (let i = 0; i < data.length; i++) {
                labels.push(moment(data[i].logtime));
                totalCount += (data[i].count || 0);
            }

            const actionSet = new Set<string>();
            for (const d of data) {
                if (d.actions) {
                    Object.keys(d.actions).forEach((a) => {
                        const upper = a.toUpperCase();
                        actionSet.add(upper);
                        statsMap[upper] = (statsMap[upper] || 0) + (d.actions[a] || 0);
                    });
                }
            }

            if (actionSet.size > 0) {
                const order = ['ALLOWED', 'BLOCKED', 'WARN', 'PASSED', 'ALLOW', 'PASS', 'REJECTED', 'DENY', 'BLOCK'];
                const sortedActions = Array.from(actionSet).sort((a, b) => {
                    const idxA = order.indexOf(a);
                    const idxB = order.indexOf(b);
                    if (idxA !== -1 && idxB !== -1) return idxA - idxB;
                    if (idxA !== -1) return -1;
                    if (idxB !== -1) return 1;
                    return a.localeCompare(b);
                });

                const calculatedActionTotal = Object.values(statsMap).reduce((sum, c) => sum + c, 0);
                const effectiveTotal = calculatedActionTotal > 0 ? calculatedActionTotal : totalCount;
                this.totalTransactions = effectiveTotal;

                let fallbackIdx = 0;
                this.actionStats = sortedActions.map((action) => {
                    const colorConfig =
                        this.actionColors[action] ||
                        this.fallbackPalette[fallbackIdx++ % this.fallbackPalette.length];
                    const count = statsMap[action] || 0;
                    const percentage = effectiveTotal > 0 ? (count / effectiveTotal) * 100 : 0;
                    return {
                        action,
                        count,
                        percentage,
                        color: colorConfig,
                    };
                });

                fallbackIdx = 0;
                datasets = sortedActions.map((action) => {
                    const colorConfig =
                        this.actionColors[action] ||
                        this.fallbackPalette[fallbackIdx++ % this.fallbackPalette.length];
                    const seriesData = data.map((d: any) => {
                        if (!d.actions) return 0;
                        if (d.actions[action] != null) return d.actions[action];
                        const lower = action.toLowerCase();
                        if (d.actions[lower] != null) return d.actions[lower];
                        return 0;
                    });

                    let bgFill: any = colorConfig.bg;
                    if (ctx) {
                        const grad = ctx.createLinearGradient(0, 0, 0, 190);
                        grad.addColorStop(0, this.hexToRgba(colorConfig.border, 0.22));
                        grad.addColorStop(0.75, this.hexToRgba(colorConfig.border, 0.03));
                        grad.addColorStop(1, this.hexToRgba(colorConfig.border, 0.0));
                        bgFill = grad;
                    }

                    return {
                        label: action,
                        data: seriesData,
                        borderColor: colorConfig.border,
                        backgroundColor: bgFill,
                        fill: true,
                        tension: 0.35,
                        borderWidth: 2,
                        pointRadius: 0,
                        pointHoverRadius: 6,
                        pointBackgroundColor: colorConfig.point,
                        pointBorderColor: '#ffffff',
                        pointBorderWidth: 2,
                        pointHoverBorderWidth: 2,
                        pointHoverBorderColor: '#ffffff',
                    };
                });
            } else {
                this.totalTransactions = totalCount;
                this.actionStats = [
                    {
                        action: 'TOTAL',
                        count: totalCount,
                        percentage: 100,
                        color: { border: '#0284c7', bg: 'rgba(2, 132, 199, 0.12)', point: '#0284c7' },
                    }
                ];

                let bgFill: any = 'rgba(2, 132, 199, 0.15)';
                if (ctx) {
                    const grad = ctx.createLinearGradient(0, 0, 0, 190);
                    grad.addColorStop(0, 'rgba(2, 132, 199, 0.25)');
                    grad.addColorStop(0.75, 'rgba(2, 132, 199, 0.03)');
                    grad.addColorStop(1, 'rgba(2, 132, 199, 0.0)');
                    bgFill = grad;
                }

                datasets = [
                    {
                        label: 'TPM',
                        data: data.map((d: any) => d.count || 0),
                        borderColor: '#0284c7',
                        backgroundColor: bgFill,
                        fill: true,
                        tension: 0.35,
                        borderWidth: 2,
                        pointRadius: 0,
                        pointHoverRadius: 6,
                        pointBackgroundColor: '#0284c7',
                        pointBorderColor: '#ffffff',
                        pointBorderWidth: 2,
                    },
                ];
            }
            this.hasChartData = this.totalTransactions > 0;
        } else {
            this.totalTransactions = 0;
            this.actionStats = [];
            this.hasChartData = false;
        }

        this.chartConfig.data.labels = labels;
        this.chartConfig.data.datasets = datasets;
        if (canvas) {
            this.chart = new Chart('trn-chart', this.chartConfig);
        }
    }

    onSearch() {
        let filter = this.form.value as TransactionFilter;
        this.isLoading = true;
        this.isLoadingChart = true;
        this.transactionService.getTpm(filter).subscribe({
            next: (data) => {
                this.isLoadingChart = false;
                this.renderTpmChart(data || []);
            },
            error: () => {
                this.isLoadingChart = false;
                this.renderTpmChart([]);
            }
        });

        this.transactionService.search(filter, this.transactionPA).subscribe({
            next: (data) => {
                this.isLoading = false;
                const list = (data && data.data) ? data.data : [];
                this.transactions = list;
                this.transactionDS.data = list;
                if (data && data.metadata) {
                    this.transactionPA = data.metadata;
                } else {
                    this.transactionPA = new DefaultPageMeta();
                }
            },
            error: () => {
                this.isLoading = false;
                this.transactions = [];
                this.transactionDS.data = [];
                this.transactionPA = new DefaultPageMeta();
            }
        });
    }

    nextPage(event: PageEvent) {
        this.transactionPA.page = event.pageIndex + 1;
        this.transactionPA.per_page = event.pageSize;
        this.onSearch();
    }

    resolveClass(code: number) {
        if ([200, 201, 202, 301, 302].includes(code)) {
            return "allow";
        }
        if ([404, 401].includes(code)) {
            return "warn";
        }
        return "deny";
    }

    onShowRAW(trn: TransactionLog) {
        this.confirmDialog.open(ThreatDetectionDetailsDialogComponent, {
            data: trn,
            width: '780px',
            maxWidth: '90vw',
        });
    }

    onShowGeoIP(trn: TransactionLog) {
        this.confirmDialog.open(GeoipDetailsDialogComponent, {
            data: trn,
            width: '680px',
            maxWidth: '92vw',
        });
    }

    onShowRBL(trn: TransactionLog) {
        this.confirmDialog.open(RblDetailsDialogComponent, {
            data: trn,
            width: '680px',
            maxWidth: '92vw',
        });
    }

    onShowRuleDetails(rule_code: number) {
        this.ruleService.get_by_code(rule_code).subscribe(data => {
            this.confirmDialog.open(RuleFormDialogComponent, {
                data: {
                    rule: data,
                    mode: 'view'
                },
                width: '820px',
                maxWidth: '92vw',
            });
        });
    }

    getMethod(trn: TransactionLog): string {
        if (trn?.http?.request?.method) {
            return trn.http.request.method.toUpperCase();
        }
        if (trn?.http?.request_line) {
            const parts = trn.http.request_line.trim().split(/\s+/);
            if (parts.length > 0 && /^[A-Za-z]+$/.test(parts[0])) {
                return parts[0].toUpperCase();
            }
        }
        return 'GET';
    }

    getUri(trn: TransactionLog): string {
        if (trn?.http?.request?.uri) {
            return trn.http.request.uri;
        }
        if (trn?.http?.request_line) {
            const parts = trn.http.request_line.trim().split(/\s+/);
            if (parts.length > 1) {
                return parts[1];
            }
        }
        return '/';
    }

    getStatusCode(trn: TransactionLog): number {
        return trn?.http?.response?.status_code || 200;
    }

    getStatusClass(code: number | string | undefined): string {
        const num = Number(code) || 200;
        if (num >= 200 && num < 300) return '2xx';
        if (num >= 300 && num < 400) return '3xx';
        if (num >= 400 && num < 500) return '4xx';
        if (num >= 500) return '5xx';
        return 'other';
    }

    copyHeader(name: string, content: string): void {
        if (!content) return;
        const text = `${name}: ${content}`;
        navigator.clipboard?.writeText(text);
        this.snackBar.open(`Copied: ${name}`, undefined, { duration: 1500 });
    }

    copyText(text: string | undefined, label: string = 'Content'): void {
        if (!text) return;
        navigator.clipboard?.writeText(text);
        this.snackBar.open(`Copied ${label}`, undefined, { duration: 1500 });
    }

    filterValidHeaders(headers: any[] | undefined): any[] {
        if (!Array.isArray(headers)) return [];
        return headers.filter(h => h && h.name && h.content && String(h.content).trim() !== '');
    }

    isTriggerRule(ruleCode: any): boolean {
        return String(ruleCode) === '949110';
    }

    ngAfterViewInit(): void {
        this.responsive.observe([Breakpoints.Small])
            .subscribe(result => {
                if (this.chart) {
                    if (result.breakpoints[Breakpoints.Small]) {
                        this.chart.options.aspectRatio = 2.5;
                    }
                    this.chart.update();
                }
            });
    }

    openFilterDialog(): void {
        const dialogRef = this.confirmDialog.open(TransactionFilterDialogComponent, {
            width: '800px',
            maxWidth: '95vw',
        });

        dialogRef.afterClosed().subscribe((result: string | undefined) => {
            if (result) {
                this.addFilterString(result);
            }
        });
    }

    addFilterString(filterStr: string): void {
        try {
            const filter = JSON.parse(filterStr);
            if (typeof filter !== 'object' || filter === null) {
                throw new Error('Filter must be a JSON object');
            }
            if (this.form.value.filters == null) {
                this.form.value.filters = [];
            }
            const existingFilters = this.form.value.filters.map((f: string) => {
                try {
                    return JSON.parse(f);
                } catch {
                    return {};
                }
            });
            const newKeys = Object.keys(filter);

            for (const existingFilter of existingFilters) {
                const existingKeys = Object.keys(existingFilter);
                const duplicates = newKeys.filter((key) => existingKeys.includes(key));
                if (duplicates.length > 0) {
                    throw new Error(`Filter already exists for: ${duplicates.join(', ')}`);
                }
            }

            this.form.value.filters.push(JSON.stringify(filter));
            this.transactionPA.page = 1;
            this.onSearch();
        } catch (error: unknown) {
            const errorMessage =
                error instanceof Error
                    ? error.message
                    : 'Invalid filter format. Please enter a valid JSON object.';
            this.snackBar.open(errorMessage, 'Close', {
                duration: 5000,
                horizontalPosition: 'center',
                verticalPosition: 'bottom',
            });
        }
    }

    onAddFilter(): void {
        if (!this.input_regex.trim()) {
            return;
        }
        this.addFilterString(this.input_regex);
        this.input_regex = '';
    }

    onRemoveFilter(keyword: any): void {
        if (this.form.value.filters != null) {
            const index = this.form.value.filters.indexOf(keyword);
            if (index >= 0) {
                this.form.value.filters.splice(index, 1);
                this.transactionPA.page = 1;
                this.onSearch();
            }
        }
    }

    onClearAllFilters(): void {
        this.form.get('filters')?.setValue([]);
        if (this.form.value.filters) {
            this.form.value.filters = [];
        }
        this.transactionPA.page = 1;
        this.onSearch();
    }

    formatFilterChip(filterStr: string): string {
        try {
            const parsed = JSON.parse(filterStr);
            const entries = Object.entries(parsed);
            if (entries.length === 0) return filterStr;
            return entries.map(([k, v]) => `${k} = ${v}`).join(' & ');
        } catch {
            return filterStr;
        }
    }

    onDateTimeConfirm(event: any, form_field: string) {
        this.form.get(form_field)?.setValue(event.toDate());
    }
}