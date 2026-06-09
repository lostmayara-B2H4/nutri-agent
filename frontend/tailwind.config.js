/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#1a1a2e',
        sidebar: '#16213e',
        accent: '#00d4ff',
        surface: '#0f3460',
      },
    },
  },
  plugins: [],
}
