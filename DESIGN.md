# DESIGN

## Identity
Calm, trustworthy Persian news desk for anime. The reader should feel they are reading a considered weekly paper, not a fan poster. Text comes first; images support it.

## Palette (paper and warm)
- Background: warm off-white paper (#f7f3ea) in light mode; deep warm charcoal (#1c1a17) in dark mode.
- Ink: near-black brown (#22201c) for text.
- Accent: one muted red-brown (#a2432c) for links, focus, and the single active state. No second accent.
- Rules and borders: thin 1px lines in a low-contrast tone of the paper color.
- No gradients, no glows, no decorative orbs.

## Typography
- Persian: Vazirmatn only, regular and bold weights. Body 16–17px, line-height 1.9.
- Headlines: bold, tight, no letter-spacing tricks (RTL).
- Dates and counts use Persian digits.

## Layout
- Hero: one lead story with a large photo on the start side and a short headline block beside it. Below it, a plain list of the latest items.
- Cards: image, title, date, one-line excerpt. Radius at most 4px. No shadows except a 1px border on hover.
- Spacing on an 8px grid. Max content width 1080px for lists, 720px for article text.
- Mobile first at 390px: single column, no horizontal overflow.

## Motion
- Only opacity and color transitions under 200ms. Respect prefers-reduced-motion.

## Forbidden
- Animated pulse dots, sparkle icons, filler statistics, sun/grid/kanji decoration, glassmorphism blur, gradient text.
