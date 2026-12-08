# TechVerse redesign — 21 October 2026

> Updated 22 October: the public pages now follow the user-requested modern-tech direction, replacing the editorial serif treatment. See [the revision review](../.taste-skill/modern-tech/review.md). The original record below describes the previous design.

The root AGENTS.md and installed Taste Skill v2 guided this redesign of all three frontends and shared components. Existing routes, APIs, permission checks, payment verification, receipts, viewing requests, tenant documents, and demo disclosures remain in place.

## Direction and implementation

| Product | Direction | Seed | Result |
|---|---|---|---|
| TechVerse Global | type-only-statement | 439735864 | Oversized editorial typography, working resource finder, catalog covers, Cotonou photo journal, ecosystem directory |
| TG Housing | borrowed-category: journal | 70739353 | Cotonou panorama, search, asymmetric property shortlist, clearer source/price information, quieter tenant and administration screens |
| TG Management | achromatic-ledger | 601380077 | Pending verification first, API-derived financial totals and six-month cash flow, readable tables, restrained panels |

Gold and the existing logo remain the brand anchors. Public pages share locally hosted Imbue and Albert Sans; working screens use Geist. Housing adopts the public font pair instead of its originally dealt Bebas/Garamond pair for cross-product consistency. Shared responsive navigation, forms, dialogs, focus treatments, reduced-motion behavior, dark mode and offline pages were updated. New image/font file types are restricted to the existing public static boundary.

## Verification

- 18 backend workflow/security tests passed, including the added public-asset boundary test.
- JavaScript and Python syntax checks passed.
- End-to-end browser suite passed: desktop/mobile navigation, search, viewing basket, tenant isolation, management routes, creator boundaries, payment submission → approval → receipt download, and onboarding QR PDF download. No browser exceptions.
- 72 route/viewport combinations checked at 1440, 768 and 390 pixels: no document overflow, missing page titles, broken images or browser exceptions; no app-screen probe failures.
- Public home inspectors: Global 0 FAIL / 3 WARN; Housing 0 FAIL / 2 WARN. Before inspection had 18 and 14 failures respectively.
- Final screenshots reviewed at desktop, tablet and phone sizes. Chart container clipping discovered visually was corrected, then the responsive review rerun.

Tests used isolated seeded data under /tmp/techverse-redesign-data. The preview runs at http://localhost:8011/techverse-global/. This is a local implementation, not a production deployment. The older port-8000 server needs restarting to pick up the new static asset whitelist.

## Final visual critique

### Global — ROUND 3

Seen in one second: the oversized “Your next chapter” headline.
Idea (one sentence): learning, living and working become chapters of one TechVerse directory.
Live thing: the resource finder searches the actual catalog.
Layout words by section: hero=statement / resources=catalog / Cotonou=photo journal / ecosystem=directory / events=list / contact=colour block.
Scores: design 7 · usability 8 · creativity 6 · content 8 → overall 7.2.
Caps applied: the headline could fit another organization, so creativity is capped at 6; repeated reveal motion limits design to 7.
Top three problems (most visible first), each with the screenshot it shows in and the fix:
1. Broad headline, desktop-fold.jpg: supporting copy provides specificity, but a future brand brief could produce a more ownable headline.
2. Several competing text anchors, desktop-page-01.jpg: resource interiors, journal captions and directory columns create the remaining ragged-edges warning. Kept their functional grid relationships rather than flattening all sections.
3. Long mobile catalog, mobile-page-01.jpg: all three actual resources remain visible with pricing and descriptions. A future larger catalog should use explicit pagination.

The final score remains below 7.5; this is a coherent, usable redesign, not a claim of award-level originality.

### Housing — ROUND 3

Seen in one second: “Find your place” and the Cotonou panorama.
Idea (one sentence): finding a home becomes a local property journal with an actionable shortlist.
Live thing: filter properties, add spaces to the basket, and submit a viewing request.
Layout words by section: hero=panorama / search=form / shortlist=asymmetric inventory / apartments=feature / Cotonou=journal / process=list / events=listing.
Scores: design 8 · usability 8 · creativity 7 · content 7 → overall 7.7.
Caps applied: the journal approach could serve another housing company, so creativity is capped at 7.
Top three problems (most visible first), each with the screenshot it shows in and the fix:
1. Repeated concept illustration, desktop-page-01.jpg: real listing photos must come from verified property owners; the existing samples stay explicitly labelled.
2. Long stacked inventory, mobile-page-01.jpg: retained price/source/details rather than hiding necessary comparison information.
3. Different light across city photographs, desktop-page-01.jpg: use a commissioned, consistently photographed local series when available.

### Management and tenant screens

The app-screen workflow was used instead of public-page ornament rules. Navigation, pending decisions and numeric hierarchy lead. Desktop and mobile screenshot review covered the management routes, with tenant workflows covered by the end-to-end suite. Wide tables scroll within their own containers on narrow phones. Remaining probe warnings concern small metadata, long lists extending below the fold, and unequal content density. These are documented tradeoffs; the screen should not fabricate records to fill space.

## Remaining warnings and content limits

Public inspectors flag the number of type sizes and absence of video. The display, catalog and footer scales are deliberate, though further consolidation is possible. No verified first-party footage was supplied; credited place photographs are used without implying that they depict listed properties. Public reveal motion respects reduced-motion preferences. No entrance animation is applied to app screens.

Seeded properties, events, resources and financial records remain demonstration content. Actual property photography, confirmed inventory and approved business copy are still needed before public launch.

## Attribution

Four Wikimedia Commons photos are displayed with visible creator/license links and responsive crops. Full source URLs and license metadata are in ../shared/web/images/credits.json:

- Zongo panorama — Adoscam, CC0.
- Cadjéhoun panorama — Adoscam, CC BY-SA 4.0.
- Plage de Cotonou — Alacoolwiki, CC BY 4.0.
- Xwlacodji rooftops — Saliousoft, CC BY-SA 4.0.

Share-alike photos retain their original licenses. Local font OFL notices are in shared/web/fonts. The chart helper's MIT notice is shared/web/TASTE-LICENSE.txt.

Reports and screenshot sheets: .taste-skill/after/global, .taste-skill/after/housing, and test-results/design. Direction records and the brief are in .taste-skill.
