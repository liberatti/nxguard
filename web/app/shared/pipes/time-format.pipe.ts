import { Pipe, PipeTransform } from '@angular/core';
import { FormatterService } from 'app/services/formatter.service';

@Pipe({
  name: 'timeFormat',
  standalone: true
})
export class TimeFormatPipe implements PipeTransform {
  constructor(private formatter: FormatterService) { }

  transform(value: number): string {
    if (isNaN(value) || !isFinite(value)) return 'N/A';
    return this.formatter.time(value);
  }
}