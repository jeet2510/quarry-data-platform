/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Schibsted Grotesk"', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
      },
      colors: {
        ink: { DEFAULT: '#10252B', soft: '#4A5E64', faint: '#7C8D92' },
        paper: { DEFAULT: '#EDF1F0', raised: '#FFFFFF', line: '#D3DCDB' },
        brand: { DEFAULT: '#0E5A66', dark: '#0A424B', soft: '#D5E7EA' },
        amber: { signal: '#B8790B', soft: '#F6E8C8' },
        danger: { DEFAULT: '#A8321F', soft: '#F6DDD7' },
        ok: { DEFAULT: '#2C7A4B', soft: '#D9EEDF' },
      },
    },
  },
  plugins: [],
}
