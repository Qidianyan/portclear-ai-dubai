// Cents of desk capacity. No FX and no tax credits included.
export function returns(
  files: number,
  minutes: number,
  hourly: number,
  fee: number,
  review: number,
) {
  if (
    ![files, minutes, hourly, fee, review].every(
      (n) => Number.isInteger(n) && n >= 0 && n <= 10000,
    ) ||
    review > minutes ||
    minutes > 480 ||
    !fee
  )
    return null;
  const perHour = hourly * (minutes - review);
  const cents = Math.round((files * perHour * 100) / 60);
  return {
    hours: (files * (minutes - review)) / 60,
    value: cents / 100,
    net: (cents - fee * 100) / 100,
    roi: (100 * (cents - fee * 100)) / (fee * 100),
    threshold: perHour ? Math.ceil((fee * 60) / perHour) : null,
  };
}
