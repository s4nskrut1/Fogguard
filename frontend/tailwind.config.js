/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#071019',
        panel: '#0c1826',
        surface: '#112031',
        raised: '#172a40',
        hairline: 'rgba(186, 230, 253, 0.11)',
        accent: '#7dd3fc',
        frost: '#bae6fd',
        risk: {
          low: '#34d399',
          moderate: '#facc15',
          high: '#fb923c',
          critical: '#f87171',
        },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
};
