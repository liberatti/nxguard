import { Pipe, PipeTransform } from '@angular/core';
import { FormatterService } from 'app/services/formatter.service';

@Pipe({
  name: 'byteFormat',
  standalone: true
})
export class ByteFormatPipe implements PipeTransform {
  constructor(private formatter: FormatterService) { }

  transform(value: number, precision: number = 2): string {
    if (isNaN(value) || !isFinite(value)) return 'N/A';
    return this.formatter.byte(value);
  }
}