/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    "./core/templates/**/*.html",
    "./ai_tools/templates/**/*.html",
  ],
  theme: {
    extend: {
      colors: {
        darkBg: '#0f172a',
        cardBg: '#1e293b',
        brandBlue: '#3b82f6',
        brandPurple: '#8b5cf6',
      }
    }
  },
  plugins: [],
}
