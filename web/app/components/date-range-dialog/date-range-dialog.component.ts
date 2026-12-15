import { Component, Inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AbstractControl, FormControl, FormGroup, FormsModule, ReactiveFormsModule, ValidationErrors, Validators } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDatepickerModule } from '@angular/material/datepicker';
import { MatMomentDateModule } from '@angular/material-moment-adapter';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { TranslatePipe } from '@ngx-translate/core';
import moment from 'moment';

export interface DateRangeData {
    start: Date;
    end: Date;
    useUtc?: boolean;
}

export interface PresetOption {
    labelKey: string;
    icon: string;
    getRange: () => { start: Date; end: Date };
}

export type QuickUnit = 'minutes' | 'hours' | 'days';
export type RelativeUnit = 'seconds' | 'minutes' | 'hours' | 'days';
export type PickerTab = 'quick' | 'absolute' | 'relative';
export type BoundarySide = 'start' | 'end';

@Component({
    selector: 'app-date-range-dialog',
    standalone: true,
    imports: [
        CommonModule,
        FormsModule,
        ReactiveFormsModule,
        MatDialogModule,
        MatFormFieldModule,
        MatInputModule,
        MatSelectModule,
        MatButtonModule,
        MatIconModule,
        MatTooltipModule,
        MatDatepickerModule,
        MatMomentDateModule,
        MatSlideToggleModule,
        TranslatePipe,
    ],
    templateUrl: './date-range-dialog.component.html',
    styleUrl: './date-range-dialog.component.css',
})
export class DateRangeDialogComponent implements OnInit {
    readonly hours: string[] = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
    readonly minutes: string[] = Array.from({ length: 60 }, (_, i) => String(i).padStart(2, '0'));
    readonly seconds: string[] = Array.from({ length: 60 }, (_, i) => String(i).padStart(2, '0'));
    readonly timeSlots: string[] = Array.from({ length: 48 }, (_, i) => {
        const hh = String(Math.floor(i / 2)).padStart(2, '0');
        const mm = i % 2 === 0 ? '00' : '30';
        return `${hh}:${mm}`;
    });

    activeTab: PickerTab = 'quick';
    activeBoundary: BoundarySide = 'start';
    activePresetKey: string | null = null;
    useUtc = false;

    quickAmount = 15;
    quickUnit: QuickUnit = 'minutes';

    relativeStartAmount = 15;
    relativeStartUnit: RelativeUnit = 'minutes';
    relativeEndNow = true;
    relativeEndAmount = 0;
    relativeEndUnit: RelativeUnit = 'minutes';

    rangeForm = new FormGroup(
        {
            startDate: new FormControl<Date>(moment().subtract(1, 'day').toDate(), [Validators.required]),
            startHour: new FormControl<string>('00', [Validators.required]),
            startMinute: new FormControl<string>('00', [Validators.required]),
            startSecond: new FormControl<string>('00', [Validators.required]),
            endDate: new FormControl<Date>(moment().toDate(), [Validators.required]),
            endHour: new FormControl<string>('23', [Validators.required]),
            endMinute: new FormControl<string>('59', [Validators.required]),
            endSecond: new FormControl<string>('59', [Validators.required]),
        },
        { validators: (group: AbstractControl) => this.validateRangeOrder(group) }
    );

    presets: PresetOption[] = [
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_TODAY',
            icon: 'wb_sunny',
            getRange: () => ({
                start: this.nowMoment().startOf('day').toDate(),
                end: this.nowMoment().toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_15M',
            icon: 'schedule',
            getRange: () => ({
                start: this.nowMoment().subtract(15, 'minutes').toDate(),
                end: this.nowMoment().toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_YESTERDAY',
            icon: 'event_repeat',
            getRange: () => ({
                start: this.nowMoment().subtract(1, 'day').startOf('day').toDate(),
                end: this.nowMoment().subtract(1, 'day').endOf('day').toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_30M',
            icon: 'timelapse',
            getRange: () => ({
                start: this.nowMoment().subtract(30, 'minutes').toDate(),
                end: this.nowMoment().toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_THIS_WEEK',
            icon: 'view_week',
            getRange: () => ({
                start: this.nowMoment().startOf('isoWeek').toDate(),
                end: this.nowMoment().toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_1H',
            icon: 'hourglass_top',
            getRange: () => ({
                start: this.nowMoment().subtract(1, 'hour').toDate(),
                end: this.nowMoment().toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_6H',
            icon: 'history_toggle_off',
            getRange: () => ({
                start: this.nowMoment().subtract(6, 'hours').toDate(),
                end: this.nowMoment().toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_24H',
            icon: 'today',
            getRange: () => ({
                start: this.nowMoment().subtract(24, 'hours').toDate(),
                end: this.nowMoment().toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_7D',
            icon: 'date_range',
            getRange: () => ({
                start: this.nowMoment().subtract(7, 'days').toDate(),
                end: this.nowMoment().toDate()
            })
        },
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_30D',
            icon: 'calendar_month',
            getRange: () => ({
                start: this.nowMoment().subtract(30, 'days').toDate(),
                end: this.nowMoment().toDate()
            })
        }
    ];

    constructor(
        public dialogRef: MatDialogRef<DateRangeDialogComponent>,
        @Inject(MAT_DIALOG_DATA) public data: DateRangeData | null
    ) {}

    ngOnInit(): void {
        this.useUtc = !!this.data?.useUtc;
        if (this.data) {
            const startMoment = this.toMoment(this.data.start || this.nowMoment().subtract(1, 'day').toDate());
            const endMoment = this.toMoment(this.data.end || this.nowMoment().toDate());
            this.patchFormFromMoments(startMoment, endMoment);
        }

        this.rangeForm.valueChanges.subscribe(() => {
            this.activePresetKey = null;
        });
    }

    private nowMoment(): moment.Moment {
        return this.useUtc ? moment.utc() : moment();
    }

    private toMoment(date: Date | moment.Moment): moment.Moment {
        return this.useUtc ? moment.utc(date) : moment(date);
    }

    private patchFormFromMoments(startMoment: moment.Moment, endMoment: moment.Moment): void {
        this.rangeForm.patchValue({
            startDate: new Date(startMoment.year(), startMoment.month(), startMoment.date()),
            startHour: startMoment.format('HH'),
            startMinute: startMoment.format('mm'),
            startSecond: startMoment.format('ss'),
            endDate: new Date(endMoment.year(), endMoment.month(), endMoment.date()),
            endHour: endMoment.format('HH'),
            endMinute: endMoment.format('mm'),
            endSecond: endMoment.format('ss'),
        }, { emitEvent: false });
        this.rangeForm.updateValueAndValidity({ emitEvent: false });
    }

    private buildBoundaryMoment(dateVal: any, hourStr: any, minuteStr: any, secondStr: any, isEnd: boolean): moment.Moment {
        const d = moment(dateVal);
        const year = d.year();
        const month = d.month();
        const day = d.date();
        const hour = Number(hourStr ?? (isEnd ? '23' : '00'));
        const minute = Number(minuteStr ?? (isEnd ? '59' : '00'));
        const second = Number(secondStr ?? (isEnd ? '59' : '00'));
        const ms = isEnd ? 999 : 0;

        if (this.useUtc) {
            return moment.utc({ year, month, day, hour, minute, second, millisecond: ms });
        }
        return moment({ year, month, day, hour, minute, second, millisecond: ms });
    }

    private validateRangeOrder(group: AbstractControl): ValidationErrors | null {
        const val = group.value;
        if (!val?.startDate || !val?.endDate) return null;
        const start = this.buildBoundaryMoment(val.startDate, val.startHour, val.startMinute, val.startSecond, false);
        const end = this.buildBoundaryMoment(val.endDate, val.endHour, val.endMinute, val.endSecond, true);
        if (!start.isValid() || !end.isValid()) return null;
        return start.isAfter(end) ? { invalidRange: true } : null;
    }

    get currentBoundaryMoment(): moment.Moment {
        const val = this.rangeForm.value;
        if (this.activeBoundary === 'start') {
            return this.buildBoundaryMoment(val.startDate, val.startHour, val.startMinute, val.startSecond, false);
        }
        return this.buildBoundaryMoment(val.endDate, val.endHour, val.endMinute, val.endSecond, true);
    }

    get activeCalendarDate(): moment.Moment {
        const val = this.rangeForm.value;
        const raw = this.activeBoundary === 'start' ? val.startDate : val.endDate;
        const d = moment(raw || new Date());
        return moment({ year: d.year(), month: d.month(), day: d.date() });
    }

    get activeHourControlName(): 'startHour' | 'endHour' {
        return this.activeBoundary === 'start' ? 'startHour' : 'endHour';
    }

    get activeMinuteControlName(): 'startMinute' | 'endMinute' {
        return this.activeBoundary === 'start' ? 'startMinute' : 'endMinute';
    }

    get activeSecondControlName(): 'startSecond' | 'endSecond' {
        return this.activeBoundary === 'start' ? 'startSecond' : 'endSecond';
    }

    get activeTimeSlotValue(): string {
        const val = this.rangeForm.value;
        const h = this.activeBoundary === 'start' ? val.startHour : val.endHour;
        const m = this.activeBoundary === 'start' ? val.startMinute : val.endMinute;
        return `${h}:${m}`;
    }

    get startBoundaryFormatted(): string {
        const val = this.rangeForm.value;
        return this.buildBoundaryMoment(val.startDate, val.startHour, val.startMinute, val.startSecond, false)
            .format('YYYY-MM-DD HH:mm:ss');
    }

    get endBoundaryFormatted(): string {
        const val = this.rangeForm.value;
        return this.buildBoundaryMoment(val.endDate, val.endHour, val.endMinute, val.endSecond, true)
            .format('YYYY-MM-DD HH:mm:ss');
    }

    get isRangeInvalid(): boolean {
        if (this.activeTab === 'relative') {
            const { start, end } = this.computeRelativeBounds();
            return start.isAfter(end);
        }
        return this.rangeForm.hasError('invalidRange') || this.rangeForm.invalid;
    }

    get rangePreview(): { startLabel: string; endLabel: string; duration: string; tzSuffix: string } | null {
        let start: moment.Moment;
        let end: moment.Moment;

        if (this.activeTab === 'relative') {
            const bounds = this.computeRelativeBounds();
            start = bounds.start;
            end = bounds.end;
        } else {
            if (this.rangeForm.invalid) return null;
            const val = this.rangeForm.value;
            if (!val.startDate || !val.endDate) return null;
            start = this.buildBoundaryMoment(val.startDate, val.startHour, val.startMinute, val.startSecond, false);
            end = this.buildBoundaryMoment(val.endDate, val.endHour, val.endMinute, val.endSecond, true);
        }

        if (!start.isValid() || !end.isValid() || start.isAfter(end)) return null;

        const tzSuffix = this.useUtc ? 'UTC' : '';
        const startLabel = start.format('YYYY-MM-DD HH:mm:ss');
        const endLabel = end.format('YYYY-MM-DD HH:mm:ss');
        const totalSeconds = Math.max(1, Math.round(end.diff(start, 'seconds', true)));

        let duration: string;
        if (totalSeconds < 60) {
            duration = `${totalSeconds}s`;
        } else if (totalSeconds < 3600) {
            duration = `${Math.round(totalSeconds / 60)}m`;
        } else if (totalSeconds < 86400) {
            const h = Math.floor(totalSeconds / 3600);
            const m = Math.round((totalSeconds % 3600) / 60);
            duration = m > 0 ? `${h}h ${m}m` : `${h}h`;
        } else {
            const d = Math.floor(totalSeconds / 86400);
            const h = Math.floor((totalSeconds % 86400) / 3600);
            duration = h > 0 ? `${d}d ${h}h` : `${d}d`;
        }
        return { startLabel, endLabel, duration, tzSuffix };
    }

    selectTab(tab: PickerTab): void {
        this.activeTab = tab;
        if (tab === 'relative') {
            this.syncRelativeToForm();
        }
    }

    selectBoundary(side: BoundarySide): void {
        this.activeBoundary = side;
    }

    onCalendarDateSelected(selected: moment.Moment | Date | null): void {
        if (!selected) return;
        const m = moment(selected);
        const pickedDate = new Date(m.year(), m.month(), m.date());
        if (this.activeBoundary === 'start') {
            this.rangeForm.patchValue({ startDate: pickedDate });
        } else {
            this.rangeForm.patchValue({ endDate: pickedDate });
        }
        this.activePresetKey = null;
    }

    onTimeSlotSelect(slot: string): void {
        const [hh, mm] = slot.split(':');
        if (this.activeBoundary === 'start') {
            this.rangeForm.patchValue({ startHour: hh, startMinute: mm, startSecond: '00' });
        } else {
            this.rangeForm.patchValue({ endHour: hh, endMinute: mm, endSecond: '00' });
        }
        this.activePresetKey = null;
    }

    setBoundaryToNow(): void {
        const now = this.nowMoment();
        const nowDate = new Date(now.year(), now.month(), now.date());
        if (this.activeBoundary === 'start') {
            this.rangeForm.patchValue({
                startDate: nowDate,
                startHour: now.format('HH'),
                startMinute: now.format('mm'),
                startSecond: now.format('ss'),
            });
        } else {
            this.rangeForm.patchValue({
                endDate: nowDate,
                endHour: now.format('HH'),
                endMinute: now.format('mm'),
                endSecond: now.format('ss'),
            });
        }
        this.activePresetKey = null;
    }

    applyQuickSelect(): void {
        const amount = Math.max(1, Number(this.quickAmount) || 15);
        const end = this.nowMoment();
        const start = end.clone().subtract(amount, this.quickUnit);
        this.activePresetKey = null;
        this.patchFormFromMoments(start, end);
        this.dialogRef.close({ start: start.toDate(), end: end.toDate(), presetLabelKey: null });
    }

    applyPreset(preset: PresetOption, closeImmediately = true): void {
        this.activePresetKey = preset.labelKey;
        const { start, end } = preset.getRange();
        const startMoment = this.toMoment(start);
        const endMoment = this.toMoment(end);
        this.patchFormFromMoments(startMoment, endMoment);
        if (closeImmediately) {
            this.dialogRef.close({
                start: startMoment.toDate(),
                end: endMoment.toDate(),
                presetLabelKey: preset.labelKey
            });
        }
    }

    private computeRelativeBounds(): { start: moment.Moment; end: moment.Moment } {
        const now = this.nowMoment();
        const startAmount = Math.max(0, Number(this.relativeStartAmount) || 0);
        const start = now.clone().subtract(startAmount, this.relativeStartUnit);
        const endAmount = this.relativeEndNow ? 0 : Math.max(0, Number(this.relativeEndAmount) || 0);
        const end = now.clone().subtract(endAmount, this.relativeEndUnit);
        return { start, end };
    }

    syncRelativeToForm(): void {
        const { start, end } = this.computeRelativeBounds();
        this.activePresetKey = null;
        this.patchFormFromMoments(start, end);
    }

    onApply(): void {
        if (this.isRangeInvalid) return;

        if (this.activeTab === 'relative') {
            const { start, end } = this.computeRelativeBounds();
            this.dialogRef.close({ start: start.toDate(), end: end.toDate(), presetLabelKey: null });
            return;
        }

        const val = this.rangeForm.value;
        const start = this.buildBoundaryMoment(val.startDate, val.startHour, val.startMinute, val.startSecond, false).toDate();
        const end = this.buildBoundaryMoment(val.endDate, val.endHour, val.endMinute, val.endSecond, true).toDate();

        this.dialogRef.close({ start, end, presetLabelKey: this.activePresetKey });
    }

    onCancel(): void {
        this.dialogRef.close();
    }
}
