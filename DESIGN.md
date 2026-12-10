---
name: TungOS
description: Vietnamese local workspace operations interface
colors:
  ink: "#203553"
  muted: "#56677e"
  blue: "#285b9c"
  blue-dark: "#1b4478"
  ground: "#f4f6f9"
  paper: "#fff"
  line: "#dce3ed"
  rail: "#eaf0f7"
  success: "#24634e"
  warning: "#805b17"
  danger: "#a43337"
typography:
  headline:
    fontFamily: '"Segoe UI", system-ui, sans-serif'
    fontSize: "29px"
    fontWeight: 650
    lineHeight: 1.25
    letterSpacing: "-0.025em"
  title:
    fontFamily: '"Segoe UI", system-ui, sans-serif'
    fontSize: "19px"
    fontWeight: 650
    lineHeight: 1.35
    letterSpacing: "-0.012em"
  body:
    fontFamily: '"Segoe UI", system-ui, sans-serif'
    fontSize: "14px"
    lineHeight: 1.55
  label:
    fontFamily: '"Segoe UI", system-ui, sans-serif'
    fontSize: "12px"
  data:
    fontFamily: 'Consolas, "Cascadia Mono", monospace'
    fontSize: "12px"
  metadata:
    fontSize: "11px"
  supporting:
    fontSize: "13px"
  mobile-body:
    fontSize: "16px"
  app-title:
    fontSize: "17px"
  attention-count:
    fontSize: "18px"
  mobile-brand:
    fontSize: "20px"
  mobile-detail-title:
    fontSize: "21px"
  mobile-page-title:
    fontSize: "25px"
rounded:
  surface: "12px"
  control: "8px"
  field: "7px"
  badge: "5px"
  tag: "4px"
spacing:
  inline: "12px"
  surface: "24px"
components:
  button-primary:
    backgroundColor: "{colors.blue}"
    textColor: "{colors.paper}"
    rounded: "{rounded.control}"
    padding: "10px 16px"
  button-primary-hover:
    backgroundColor: "{colors.blue-dark}"
    textColor: "{colors.paper}"
  surface:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.surface}"
---

# Design System: TungOS

## Overview

This is a scan of the implemented native web interface, not a proposed brand identity. Source of truth is web/style.css, web/index.html and web/app.js, interpreted alongside PRODUCT.md. The visual direction is a light, compact operations workspace: a persistent navigation rail, readable Vietnamese labels, tables for project comparison and explicit forms for actions.

Segoe UI is the native Windows reading face. No font dependency, raster illustration or generated composition is required. The supplied review screenshots show the desktop project registry, narrow registry and narrow project details with a real validation message. This document does not certify unobserved application integrations or a full accessibility audit.

Key characteristics:

- Blue actions and selection against pale working surfaces.
- Dense project data with separate status text, Git observations and timestamps.
- Straightforward navigation, bordered containers and small curved controls.

## Colors

### Primary

Blue identifies primary actions and links; blue-dark is their hover state. Selection in navigation uses a pale blue surface and a darker blue foreground.

### Neutral

Ink carries headings and body text. Muted supports descriptions and secondary facts. Ground separates the workspace from paper containers; rail distinguishes navigation. Line delineates containers and rows.

### Status

Success, warning and danger label observed outcomes, pending attention and errors. Badges pair color with text and a small dot. An unconfigured application remains neutral; a successful HTTP check does not certify Git, data or worker health. No measured contrast ratios are asserted here.

## Typography

The root body role uses tabular numerals. Paragraphs are limited to (72ch); longer reading introductions use (75ch). Section headings step down to title, then a (15px), weight (650) subheading. The page headline becomes (25px) on narrow screens; project detail headings use (24px), then (21px) on mobile. Small supporting text is usually (12px); functional metadata and tags have an effective floor of (11px), including the final mobile overrides.

Monospace is reserved for paths, code and logs. Vietnamese prose and controls remain in the native sans stack. This deliberately retains the incumbent product face rather than introducing a marketing display font.

## Layout

Desktop uses a two-column shell with a (224px) sticky, viewport-height rail. Main content has (42px 44px 60px) padding and a maximum width of (1660px). At (1500px) and above, the rail becomes (240px) and horizontal main padding becomes (60px).

At (1100px) and below the rail becomes (200px), project grouping is hidden and detail facts stack. At (760px) and below, navigation opens in a native dialog with its own vertical scrolling. Four collapsible groups organize the existing routes. The dialog manages keyboard focus and Escape. Selecting a route closes it and moves focus to the content. The compact topbar exposes navigation, notifications and search through the existing command palette. Main padding is (14px 16px 32px). The full search field and connected-source option appear on the Search route. Tables retain horizontal scrolling within their own region when necessary. Mobile body text uses 16px, supporting content and field labels use 14px, compact control labels use 13px, and metadata has an 11px floor.

Detail forms stack their controls on mobile. Buttons, inputs, selects and navigation links have a mobile minimum height of (44px); project name controls and the menu receive the same minimum. This is an implemented target-height rule, not a claim that every inline link has a 44px target.

## Elevation & Depth

Working containers use borders and surface color rather than shadows. The login form alone uses the root soft shadow, recorded in the sidecar. A status preview uses its own pale blue border and fill. There is no decorative glass or raster background.

## Shapes

Containers use the surface radius. Fields are slightly tighter than action buttons; compact badges and technology tags use their own smaller radii. The login panel is a larger (16px) radius. Icons are authored stroke SVGs with a consistent (1.65) stroke width. Status dots are circles and are accompanied by words.

## Components

### Actions and fields

Primary actions are solid blue with white text; hover darkens them. Secondary actions use pale blue with dark blue text. Quiet actions are transparent and underline on hover. Disabled buttons use a wait cursor and opacity (.58). Fields have a (1px) border, paper fill and desktop minimum height of (40px). Labels sit above their fields; placeholder text is explicitly colored.

Keyboard focus uses a (3px) blue outline with a (3px) offset. A skip link becomes visible on focus. Links have a (3px) underline offset; selection, caret and thin scrollbars are explicitly styled from the same palette.

### Registry and navigation

Registry rows contain a project action, truncated path with a full-path title, technology tags, group and textual state. Hover adds a pale row background. The active navigation link is expressed through aria-current and a filled selection surface; the mobile menu exposes aria-expanded.

### Feedback and details

The notice region uses polite status announcements, switching to an alert for errors. Empty registries and filtered results explain recovery actions. Scanning disables and relabels its action, presents a loading preview, then offers explicit registration. Content exposes aria-busy during navigation. Existing apps open through explicit links and retain their own sessions.

Project details reveal with a single (220ms) ease-out blur from an already-visible default. Reduced-motion preference disables animations, transitions and smooth scrolling. Logs preserve whitespace on a dark ink surface with a lighter foreground and bounded scrolling.

### Operational surfaces added in December 2026

The shell now serves 17 route surfaces: the navigation rail links 16 modules, while the shared search form opens the search route. The rail scrolls vertically on desktop; mobile retains the explicit expanded menu. Overview uses project and attention lists beside a compact summary, with a single column at narrower widths. Global search groups results by module; connected-source search is an explicit checkbox. Applications uses comparison rows with Vietnamese scope and blocker text, followed by a profile detail view with service dependencies and readiness evidence. A frontend marked reviewed is described separately from its backend/database. Setup uses the same rows for actual readiness or blockers and a configuration action; it does not turn missing grants or pending review into success.

Integration Center pairs a registered application selector with a loopback URL and masked, initially empty grant field. A successful connect clears that field. Connection rows expose granted capabilities, expiry, last activity and source-owned grant management; dashboard metadata and search results appear only on explicit actions. Knowledge snippets carry version/location and a source action when its separate capability is present; Career results link back to the source application. The main-runtime empty state asks the user to grant access. Connected states shown in isolated fixture checks are not a claim that a personal grant exists.

Education keeps its source table, then adds explicit registration/staging, version/exam/section/status/error filters and paged question rows. Item details separate payload, validation, revision JSON and human review fields. Selection enables export preview; a blocked preview explains why it cannot proceed. The personal library retains its search and versioned editor and adds bounded JSON/Markdown export and a file-input import preview. Import preview displays CREATE/SKIP/CONFLICT decisions before a separate apply action; conflicts do not silently replace local content. These forms stack on mobile and long notices or serialized previews wrap within the existing surfaces.

Automation reuses labeled fields for interval, once, daily and weekly timing, showing only the applicable timing controls. A preview shows the next observed run in the selected supported timezone; new schedules start unchecked. Storage's artifact advisor is an explicit read-only measurement action: its result labels logical size, scope, duration, errors, skipped links and incomplete coverage when limited, without presenting the measurement as reclaimable space. The current desktop/mobile evidence is [the final browser report](.impeccable/review/ui-00yHmq/browser-check.json), including refreshed Apps, transfer controls and artifact-result captures. This extends the established tokens, type and component language; it is not a new visual identity or certification of every external application.

## Do's and Don'ts

- Do preserve Vietnamese control labels, keyboard focus and the effective metadata floor.
- Do keep state text, timestamps and backend evidence distinct.
- Do use tables and stacked forms according to available width.
- Don't replace observed states with illustrative success indicators.
- Don't add generated imagery, fonts or component dependencies merely to reproduce this interface.
- Don't treat the screenshots or this extraction as proof of every interaction, contrast pair or integrated application's runtime health.
