# Making the image generator & editor better — the big list

Focus on **editing an existing image** (change clothing, colour, body, features, a
building's design) and on controllable generation. Markers: ✅ shipped · 🔧 buildable
now · 🧪 needs the laptop/GPU or a custom node · ⭐ highest impact.

Most precise edits rely on **masked inpainting** (change only a selected region) and
**ControlNet/IP-Adapter** (keep structure or identity). Those are the backbone — once
they're in, almost every item below becomes a one-click preset.

---

## A. The backbone (build these first) ⭐
1. 🧪⭐ Inpainting — brush/select a region and regenerate only it (the key to all local edits)
2. 🔧 Click-to-select an object (SAM auto-mask) / select by text ("the jacket")
3. 🧪 Outpainting — extend the image beyond its edges / uncrop to a new aspect
4. 🧪⭐ ControlNet — keep pose, depth, edges, or composition while changing the look
5. 🧪⭐ IP-Adapter — keep a face/subject/style from a reference image
6. ✅ Reference image (img2img) with adjustable strength
7. 🔧 Mask feathering & edit history (non-destructive, undo)
8. 🔧 Before/after compare slider

## B. Clothing & wardrobe ⭐ (what you asked for)
9. 🧪 Change garment **type** (shirt → hoodie, jeans → skirt, add a jacket)
10. 🧪 Change garment **colour** (keep the person, swap colour)
11. 🧪 Change **fabric/material** (denim, leather, silk, knit)
12. 🧪 Change **pattern** (plain → striped, floral, plaid)
13. 🧪 Add/remove accessories (hat, glasses, scarf, jewelry, bag)
14. 🧪 Change footwear
15. 🧪 Outfit from a reference photo (wear this outfit)
16. 🧪 Seasonal restyle (summer → winter wardrobe)
17. 🧪 Formal ↔ casual restyle
18. 🔧 Colour-only recolour of a selected garment (fast, no full regen)

## C. Body, face & features ⭐ (what you asked for)
19. 🧪 Change **body type/build** (slimmer, athletic, heavier) — tasteful, adult-only
20. 🧪 Change **height/proportions** feel
21. 🧪 Change **pose** (via ControlNet pose)
22. 🧪 Change **expression** (smile, serious, surprised)
23. 🧪 Change **hairstyle** and hair colour
24. 🧪 Change **age** feel (older/younger) — adults only
25. 🧪 Facial feature tweaks (beard, glasses, makeup) — adults only
26. 🧪 Face restore / de-blur (GFPGAN/CodeFormer)
27. 🧪 Keep the exact face, change everything else (IP-Adapter Face)
28. 🧪 Skin/texture realism pass

> Note: no edits that sexualize anyone, and nothing involving minors. Body/age edits are adult-only and tasteful.

## D. Size, scale & placement
29. 🧪 Resize/scale an object within the scene (make it bigger/smaller)
30. 🧪 Move an object (content-aware move + fill behind)
31. 🧪 Add an object into the scene (matched lighting/perspective)
32. 🧪 Remove an object + fill the background
33. 🧪 Duplicate an object
34. 🔧 Straighten / perspective-correct
35. 🔧 Crop / uncrop / change aspect
36. 🔧 Reframe for a platform (square, portrait, wide)

## E. Buildings, architecture & product (what you asked for) ⭐
37. 🧪 Restyle a building (modern ↔ classical, glass ↔ brick)
38. 🧪 Change a building's **material/finish** (facade, roof, cladding)
39. 🧪 Change **size/floors** feel (add storeys) via inpaint/outpaint
40. 🧪 Landscape/garden restyle around a building (your field!)
41. 🧪 Day → night, season, or weather on a scene
42. 🧪 Sketch → render (ControlNet lineart: your drawing → photoreal)
43. 🧪 Floor-plan/elevation → styled render
44. 🧪 Change wall/paint colour of a room
45. 🧪 Swap furniture / staging (virtual staging)
46. 🧪 Product colourway variations (same product, many colours)
47. 🧪 Product on different backgrounds (packshot → lifestyle)
48. 🔧 Clean product background removal ✅ exists

## F. Background & environment
49. 🧪 Replace the background (keep subject)
50. 🔧 Solid / blurred / gradient background
51. 🧪 Change location/setting
52. 🧪 Sky replacement
53. 🧪 Relight the scene (change light direction/mood)
54. 🧪 Add weather/atmosphere (fog, rain, snow, god rays)

## G. Style & look
55. 🔧 Style presets: photo, cinematic, anime, 3D, oil, watercolour, line art, pixel
56. 🧪 Style transfer from a reference image
57. ✅ Style/character consistency (saved description + seed)
58. 🔧 Colour-grade / LUT / film look
59. 🔧 Palette lock (restrict to chosen colours)
60. 🧪 Turn a photo into a specific art style (and back)

## H. Quality & fixing ✅/🧪
61. ✅ Stronger negatives, ✅ dedicated VAE, ✅ EasyNegative, ✅ hi-res fix
62. 🧪 Auto face/hand re-detail (ADetailer-style)
63. 🧪 Upscale 2×/4× (Real-ESRGAN) ✅ basic upscale exists
64. 🔧 Tiled upscale for 4K on 6 GB
65. 🔧 Denoise / artifact cleanup
66. 🔧 Auto white-balance / exposure fix
67. 🔧 Restore old/low-res photos 🧪

## I. Generation control (accuracy)
68. 🔧 Prompt weighting `(word:1.3)`, BREAK, regional prompting
69. 🔧 Structured prompt builder (subject · setting · style · light · camera)
70. 🔧 Negative-prompt presets (people, product, landscape, anime)
71. ✅ Seed lock / seed travel (near-duplicates)
72. ✅ Sampler/scheduler/CFG/steps control
73. 🔧 Aspect & exact size presets
74. 🔧 Batch variations of one image (seed grid)
75. ✅ Batch by reference (same gen on several references)

## J. Productivity & UX
76. 🔧 Edit presets ("change dress colour", "swap background") as one click
77. 🔧 Masking brush UI with zoom
78. 🔧 Edit history & versions per image
79. 🔧 Compare variations side by side
80. 🔧 Favourites / tags / search in the gallery ✅ gallery exists
81. 🔧 Copy settings from any image (metadata) and reuse
82. 🔧 Export presets (web, print, social sizes)

---

## Suggested build order (most impact first)
1. **Inpainting + smart masking** — unlocks almost every edit above (dress, colour, object add/remove, building material). [1, 2, 7]
2. **ControlNet + IP-Adapter** — pose/structure control and identity/outfit from a reference. [4, 5]
3. **Edit presets** — wrap the common edits (change dress type/colour, swap background, restyle building) as one-click buttons over inpaint/ControlNet. [76, B, C, E]
4. **Outpaint + upscale + face restore** — extend, enlarge, and clean up. [3, 26, 62, 63]
5. **Structured prompt builder + style presets** — accuracy and consistency without the GPU. [55, 69]

> Build order note: items 1–5 (A) are the backbone and are GPU/custom-node work, so
> they're a **laptop session**. The 🔧 items (presets, masking UI, prompt builder,
> colour-only recolour, crop/reframe, compare, export) can be built and tested now.
