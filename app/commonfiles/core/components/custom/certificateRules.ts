// Business rules tied to the ISO standard on a certificate.
// Mirrors services/pdf-service/rise/standards_rules.py.

const EXTRA_LINE_REQUIRED: Record<string, string> = {
  '22000': 'ISO 22000',
  '27001': 'ISO/IEC 27001',
};

/** Returns an error message if Extra Line is mandatory for the standard but empty, else null. */
export function getExtraLineError(isoStandard: string, extraLine: string): string | null {
  const text = (isoStandard || '').replace(/\s+/g, '');
  for (const [code, name] of Object.entries(EXTRA_LINE_REQUIRED)) {
    if (text.includes(code) && !(extraLine || '').trim()) {
      return `Extra Line is required for ${name} (e.g. food category / scope detail) but is empty`;
    }
  }
  return null;
}

/**
 * Filename-safe standard label that keeps the edition year when the user typed one,
 * so "ISO 9001:2015" and "ISO 9001:2026" never produce the same file name.
 *   "ISO 9001:2015" -> "ISO_9001_2015",  "9001: 2026" -> "9001_2026",  "ISO 9001" -> "ISO_9001"
 */
export function standardFileLabel(isoStandard: string): string {
  return (isoStandard || 'Unknown')
    .trim()
    .replace(/\s*:\s*/g, '_')
    .replace(/[<>"/\\|?*\r\n\t]/g, '_')
    .replace(/\s+/g, '_')
    .replace(/_+/g, '_')
    .replace(/^_|_$/g, '') || 'Unknown';
}
