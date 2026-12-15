import { Component, forwardRef, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ControlValueAccessor, FormsModule, NG_VALUE_ACCESSOR } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatDatepickerModule } from '@angular/material/datepicker';
import { MatMomentDateModule } from '@angular/material-moment-adapter';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatSelectModule } from '@angular/material/select';
import { TranslatePipe } from '@ngx-translate/core';
import moment from 'moment';

@Component({
  selector: 'app-datetime-field',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatDatepickerModule,
    MatMomentDateModule,
    MatIconModule,
    MatButtonModule,
    MatSelectModule,
    TranslatePipe
  ],
  templateUrl: './datetime-field.component.html',
  styleUrls: ['./datetime-field.component.css'],
  providers: [
    {
      provide: NG_VALUE_ACCESSOR,
      useExisting: forwardRef(() => DatetimeFieldComponent),
      multi: true
    }
  ]
})
export class DatetimeFieldComponent implements ControlValueAccessor {
  @Input() label = 'Data e Hora';
  @Input() placeholder = 'Selecione a data e hora';
  @Output() confirm = new EventEmitter<Date>();
  disabled = false;
  datetimeValue: any = moment();
  dateInput: Date = new Date();
  readonly hours = Array.from({ length: 24 }, (_, i) => i.toString().padStart(2, '0'));
  readonly minutes = Array.from({ length: 60 }, (_, i) => i.toString().padStart(2, '0'));
  readonly seconds = Array.from({ length: 60 }, (_, i) => i.toString().padStart(2, '0'));

  selectedHour = '00';
  selectedMinute = '00';
  selectedSecond = '00';

  private onChange: any = () => {};
  private onTouched: any = () => {};

  get formattedValue(): string {
    return this.datetimeValue && moment.isMoment(this.datetimeValue)
      ? this.datetimeValue.format('YYYY-MM-DD HH:mm:ss')
      : '';
  }

  writeValue(value: Date | null): void {
    if (value) {
      this.datetimeValue = moment(value);
      this.dateInput = this.datetimeValue.toDate();
      this.selectedHour = this.datetimeValue.format('HH');
      this.selectedMinute = this.datetimeValue.format('mm');
      this.selectedSecond = this.datetimeValue.format('ss');
    }
  }

  onDateChange(event: any): void {
    if (event && event.value) {
      this.dateInput = event.value;
      this.updateValue();
    }
  }

  onTimeChange(): void {
    this.updateValue();
  }

  setNow(): void {
    const now = moment();
    this.dateInput = now.toDate();
    this.selectedHour = now.format('HH');
    this.selectedMinute = now.format('mm');
    this.selectedSecond = now.format('ss');
    this.updateValue();
  }

  onConfirm(): void {
    this.updateValue();
  }

  private updateValue(): void {
    const base = moment(this.dateInput);
    this.datetimeValue = moment.utc({
      year: base.year(),
      month: base.month(),
      day: base.date(),
      hour: parseInt(this.selectedHour, 10) || 0,
      minute: parseInt(this.selectedMinute, 10) || 0,
      second: parseInt(this.selectedSecond, 10) || 0,
      millisecond: 0
    });
    this.confirm.emit(this.datetimeValue);
    this.onChange(this.datetimeValue);
    this.onTouched();
  }

  registerOnChange(fn: any): void {
    this.onChange = fn;
  }

  registerOnTouched(fn: any): void {
    this.onTouched = fn;
  }

  setDisabledState(isDisabled: boolean): void {
    this.disabled = isDisabled;
  }

  displayDateTime(date: Date | null): string {
    return date ? new Intl.DateTimeFormat('pt-BR', {
      day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit', second: '2-digit'
    }).format(date) : '';
  }
}
