# AtlasRAG Design System

## Direction

A restrained, daylight workspace for researchers and operators using a large monitor in a calm office. Warm mineral surfaces reduce glare; ink-blue actions create precise hierarchy; moss-green communicates verified evidence.

## Color

All application colors are CSS custom properties expressed in OKLCH.

- Canvas: `oklch(0.975 0.006 80)`
- Surface: `oklch(0.995 0.004 80)`
- Subtle surface: `oklch(0.95 0.009 80)`
- Ink: `oklch(0.22 0.025 250)`
- Muted ink: `oklch(0.5 0.025 250)`
- Border: `oklch(0.875 0.012 80)`
- Accent: `oklch(0.48 0.13 250)`
- Accent hover: `oklch(0.42 0.14 250)`
- Evidence: `oklch(0.52 0.105 145)`
- Warning: `oklch(0.65 0.14 75)`
- Danger: `oklch(0.56 0.18 25)`

The accent is reserved for primary actions, focus, and current navigation. Evidence green is reserved for citations and successful indexing.

## Typography

Use Inter when available, then the native system sans stack. Use a fixed product scale:

- Page title: 1.5rem / 1.25 / 700
- Section title: 1.125rem / 1.35 / 650
- Body: 0.9375rem / 1.55 / 400
- Label: 0.8125rem / 1.35 / 600
- Metadata: 0.75rem / 1.4 / 500

Prose is capped at 72 characters. Technical identifiers use the native monospace stack.

## Layout

- Desktop shell: 240px navigation, flexible workspace, optional 360px evidence panel.
- Compact screens collapse navigation into a standard drawer and move evidence below the answer.
- Use 4, 8, 12, 16, 24, 32, and 48px spacing tokens with varied rhythm.
- Prefer divided lists and tables over card grids.

## Components

- Buttons use 8px corners and clear default, hover, focus, disabled, and loading states.
- Inputs use 8px corners, persistent labels, visible focus rings, and inline validation.
- Status pills include an icon or text label and never rely on color alone.
- Citations are compact evidence chips keyed to the source panel.
- Skeletons replace content geometry while loading.
- Modals are limited to destructive confirmations and authentication.

## Motion

Use 180ms ease-out transitions for opacity and transform only. Disable non-essential transitions when reduced motion is requested.
