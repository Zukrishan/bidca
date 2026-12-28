/** @type {import('tailwindcss').Config} */
// Theme colours are CSS variables (src/index.css): one set for night, one for light.
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;

module.exports = {
    darkMode: ["class"],
    content: [
    "./src/**/*.{js,jsx,ts,tsx}",
    "./public/index.html"
  ],
  theme: {
        extend: {
                fontFamily: {
                        display: ['"Plus Jakarta Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
                        sans: ['"Plus Jakarta Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
                        // Amounts and timers: same face with aligned figures (switched on in index.css).
                        mono: ['"Plus Jakarta Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
                        // legacy aliases used by older pages
                        heading: ['"Plus Jakarta Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
                        body: ['"Plus Jakarta Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
                },
                borderRadius: {
                        sm: '6px', DEFAULT: '8px', md: '14px', lg: '14px', xl: '18px', '2xl': '24px', '3xl': '32px',
                },
                colors: {
                        background: 'hsl(var(--background))',
                        foreground: 'hsl(var(--foreground))',
                        popover: {
                                DEFAULT: 'hsl(var(--popover))',
                                foreground: 'hsl(var(--popover-foreground))'
                        },
                        primary: {
                                DEFAULT: 'hsl(var(--primary))',
                                foreground: 'hsl(var(--primary-foreground))'
                        },
                        secondary: {
                                DEFAULT: 'hsl(var(--secondary))',
                                foreground: 'hsl(var(--secondary-foreground))'
                        },
                        muted: {
                                DEFAULT: 'hsl(var(--muted))',
                                foreground: 'hsl(var(--muted-foreground))'
                        },
                        accent: {
                                DEFAULT: 'hsl(var(--accent))',
                                foreground: 'hsl(var(--accent-foreground))'
                        },
                        destructive: {
                                DEFAULT: 'hsl(var(--destructive))',
                                foreground: 'hsl(var(--destructive-foreground))'
                        },
                        border: 'hsl(var(--border))',
                        input: 'hsl(var(--input))',
                        ring: 'hsl(var(--ring))',
                        hero: v('hero'),            // the red first screen, deeper at night
                        page: v('page'),            // page background
                        card: { DEFAULT: v('card-bg'), foreground: v('ink') },
                        bar: v('bar'),              // header and footer
                        band: v('band'),            // the contrast band on the home page
                        'on-band': v('on-band'),
                        ink: { DEFAULT: v('ink'), 2: v('ink-2'), 3: v('ink-3') },
                        'on-ink': v('page'),        // text on an ink-coloured button
                        line: { DEFAULT: v('line'), strong: v('line-strong') },
                        red: {
                                ...require('tailwindcss/colors').red,
                                DEFAULT: '#E31B23',
                                deep: '#b8121a',        // hover and danger buttons, always under white text
                                text: v('red-text'),    // red words on the page
                        },
                        wash: v('wash'),
                        surface: v('surface'),
                        ok: { bg: v('ok-bg'), fg: v('ok-fg') },
                        warn: { bg: v('warn-bg'), fg: v('warn-fg') },
                        bad: { bg: v('bad-bg'), fg: v('bad-fg') },
                        brand: {
                                red: '#E31B23',
                                black: '#1A1A1A',
                                grey: '#808080',
                        },
                        chart: {
                                '1': 'hsl(var(--chart-1))',
                                '2': 'hsl(var(--chart-2))',
                                '3': 'hsl(var(--chart-3))',
                                '4': 'hsl(var(--chart-4))',
                                '5': 'hsl(var(--chart-5))'
                        }
                },
                keyframes: {
                        'accordion-down': {
                                from: { height: '0' },
                                to: { height: 'var(--radix-accordion-content-height)' }
                        },
                        'accordion-up': {
                                from: { height: 'var(--radix-accordion-content-height)' },
                                to: { height: '0' }
                        },
                        'fade-in': {
                                from: { opacity: '0' },
                                to: { opacity: '1' }
                        },
                        'slide-in-up': {
                                from: { transform: 'translateY(10px)', opacity: '0' },
                                to: { transform: 'translateY(0)', opacity: '1' }
                        }
                },
                animation: {
                        'accordion-down': 'accordion-down 0.2s ease-out',
                        'accordion-up': 'accordion-up 0.2s ease-out',
                        'fade-in': 'fade-in 0.3s ease-out',
                        'slide-in-up': 'slide-in-up 0.4s ease-out'
                }
        }
  },
  plugins: [require("tailwindcss-animate")],
};
