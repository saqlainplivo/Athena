/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        dark: {
          50: '#E8F5EE',
          100: '#C4E6D3',
          200: '#8FCEAD',
          300: '#4CAF78',
          400: '#2D8B5E',
          500: '#10B981',
          600: '#0D9668',
          700: '#0A7350',
          800: '#0A1A12',
          900: '#060F0A',
          950: '#030804',
        },
      },
    },
  },
  plugins: [],
}
