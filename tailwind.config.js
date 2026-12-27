/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#050506',
        panel: '#0c0c0e',
        raised: '#17171b',
        line: '#2c2c33',
        dim: '#b0b0b9',
        faint: '#85858f',
        brand: '#d7192a',
        ember: '#ff5a1f',
        amber: '#ffb02e',
        ok: '#3ecf8e',
        // Chart series (checked for colour-blind separation on the panel colour).
        quality: '#f2600c',
        fedavg: '#3b82f6',
      },
      fontFamily: {
        sans: ['"Work Sans Variable"', 'system-ui', 'sans-serif'],
        display: ['"Montserrat Variable"', 'system-ui', 'sans-serif'],
      },
      maxWidth: { page: '76rem' },
    },
  },
  plugins: [],
};
