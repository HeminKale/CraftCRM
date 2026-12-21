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
