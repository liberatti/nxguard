import { Component, Inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AbstractControl, FormControl, FormGroup, FormsModule, ReactiveFormsModule, ValidationErrors, Validators } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDatepickerModule } from '@angular/material/datepicker';
import { MatMomentDateModule } from '@angular/material-moment-adapter';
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
        MatChipsModule,
        MatTooltipModule,
        MatDatepickerModule,
        MatMomentDateModule,
        TranslatePipe,
    ],
    templateUrl: './date-range-dialog.component.html',
    styleUrl: './date-range-dialog.component.css',
})
export class DateRangeDialogComponent implements OnInit {
    hours: string[] = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
    minutes: string[] = Array.from({ length: 60 }, (_, i) => String(i).padStart(2, '0'));
    activePresetKey: string | null = null;
    useUtc = false;

    rangeForm = new FormGroup(
        {
            startDate: new FormControl<Date>(moment().subtract(1, 'day').toDate(), [Validators.required]),
            startHour: new FormControl<string>('00', [Validators.required]),
            startMinute: new FormControl<string>('00', [Validators.required]),
            endDate: new FormControl<Date>(moment().toDate(), [Validators.required]),
            endHour: new FormControl<string>('23', [Validators.required]),
            endMinute: new FormControl<string>('59', [Validators.required]),
        },
        { validators: (group: AbstractControl) => this.validateRangeOrder(group) }
    );

    private nowMoment(): moment.Moment {
        return this.useUtc ? moment.utc() : moment();
    }

    private toMoment(date: Date | moment.Moment): moment.Moment {
        return this.useUtc ? moment.utc(date) : moment(date);
    }

    private buildBoundaryMoment(dateVal: any, hourStr: any, minuteStr: any, isEnd: boolean): moment.Moment {
        const base = this.toMoment(dateVal);
        return base
            .hour(Number(hourStr ?? (isEnd ? '23' : '00')))
            .minute(Number(minuteStr ?? (isEnd ? '59' : '00')))
            .second(isEnd ? 59 : 0)
            .millisecond(isEnd ? 999 : 0);
    }

    private validateRangeOrder(group: AbstractControl): ValidationErrors | null {
        const val = group.value;
        if (!val?.startDate || !val?.endDate) return null;
        const start = this.buildBoundaryMoment(val.startDate, val.startHour, val.startMinute, false);
        const end = this.buildBoundaryMoment(val.endDate, val.endHour, val.endMinute, true);
        if (!start.isValid() || !end.isValid()) return null;
        return start.isAfter(end) ? { invalidRange: true } : null;
    }

    get rangePreview(): { label: string; duration: string } | null {
        if (this.rangeForm.invalid) return null;
        const val = this.rangeForm.value;
        if (!val.startDate || !val.endDate) return null;
        const start = this.buildBoundaryMoment(val.startDate, val.startHour, val.startMinute, false);
        const end = this.buildBoundaryMoment(val.endDate, val.endHour, val.endMinute, true);
        if (!start.isValid() || !end.isValid()) return null;

        const tzSuffix = this.useUtc ? ' UTC' : '';
        const label = `${start.format('YYYY-MM-DD HH:mm')} – ${end.format('YYYY-MM-DD HH:mm')}${tzSuffix}`;
        const totalMinutes = Math.max(1, Math.round(end.diff(start, 'minutes', true)));
        let duration: string;
        if (totalMinutes < 60) {
            duration = `${totalMinutes}m`;
        } else if (totalMinutes < 1440) {
            const h = Math.floor(totalMinutes / 60);
            const m = totalMinutes % 60;
            duration = m > 0 ? `${h}h ${m}m` : `${h}h`;
        } else {
            const d = Math.floor(totalMinutes / 1440);
            const h = Math.floor((totalMinutes % 1440) / 60);
            duration = h > 0 ? `${d}d ${h}h` : `${d}d`;
        }
        return { label, duration };
    }

    presets: PresetOption[] = [
        {
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_15M',
            icon: 'schedule',
            getRange: () => ({
                start: this.nowMoment().subtract(15, 'minutes').toDate(),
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
            labelKey: 'TRANSACTION.DATE_RANGE.PRESET_TODAY',
            icon: 'wb_sunny',
            getRange: () => ({
                start: this.nowMoment().startOf('day').toDate(),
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

            this.rangeForm.patchValue({
                startDate: startMoment.toDate(),
                startHour: startMoment.format('HH'),
                startMinute: startMoment.format('mm'),
                endDate: endMoment.toDate(),
                endHour: endMoment.format('HH'),
                endMinute: endMoment.format('mm'),
            }, { emitEvent: false });
        }

        this.rangeForm.valueChanges.subscribe(() => {
            this.activePresetKey = null;
        });
    }

    applyPreset(preset: PresetOption): void {
        this.activePresetKey = preset.labelKey;
        const { start, end } = preset.getRange();
        const startMoment = this.toMoment(start);
        const endMoment = this.toMoment(end);

        this.rangeForm.patchValue({
            startDate: startMoment.toDate(),
            startHour: startMoment.format('HH'),
            startMinute: startMoment.format('mm'),
            endDate: endMoment.toDate(),
            endHour: endMoment.format('HH'),
            endMinute: endMoment.format('mm'),
        }, { emitEvent: false });
        this.rangeForm.updateValueAndValidity({ emitEvent: false });
    }

    onApply(): void {
        if (this.rangeForm.invalid) return;

        const val = this.rangeForm.value;
        const start = this.buildBoundaryMoment(val.startDate, val.startHour, val.startMinute, false).toDate();
        const end = this.buildBoundaryMoment(val.endDate, val.endHour, val.endMinute, true).toDate();

        this.dialogRef.close({ start, end });
    }

    onCancel(): void {
        this.dialogRef.close();
    }
}
