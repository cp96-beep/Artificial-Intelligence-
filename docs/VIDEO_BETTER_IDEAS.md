# Making the video generator better — the big list

Everything that separates a "clip generator" from a real **film tool**, grouped so we
can build through it. Markers: ✅ shipped · 🔧 buildable now (CPU/ffmpeg, no GPU) ·
🧪 needs the laptop/GPU or a custom node · ⭐ highest impact.

---

## A. Starting frames & keyframes (what each shot begins from)
1. ✅⭐ Auto keyframe per scene — generate a starting image from the scene text, animate from it
2. ✅ Upload your own first frame (with your characters) per scene
3. ✅ Continue a scene from the previous scene's last frame
4. 🔧 Reuse one keyframe across scenes (same set/room)
5. 🔧 Edit/replace a keyframe before animating (keep seed so preview = final)
6. 🧪 Start AND end keyframe for a shot (interpolate between two images)
7. 🔧 Keyframe from an uploaded photo (your location/product)
8. 🔧 Lock a keyframe's seed so it's reproducible
9. 🧪 Face/subject reference on the keyframe (IP-Adapter) for likeness
10. 🔧 Per-scene "reference strength" (how closely the video follows the frame)

## B. Shot types & framing ⭐
11. 🔧 Shot-size presets added to the prompt: extreme wide, wide, full, medium, medium close-up, close-up, extreme close-up, macro
12. 🔧 Establishing shot (opens a scene/location)
13. 🔧 Over-the-shoulder shot
14. 🔧 Two-shot / group shot
15. 🔧 Point-of-view (POV) shot
16. 🔧 Insert / cutaway (a detail)
17. 🔧 Aerial / drone / bird's-eye
18. 🔧 Low-angle (power) / high-angle (vulnerable) / eye-level / Dutch tilt
19. 🔧 Framing presets: rule of thirds, centered, symmetrical, leading lines
20. 🔧 Headroom / looking-room guidance for portraits
21. 🔧 Foreground element for depth (frame-within-a-frame)

## C. Camera movement ⭐
22. 🔧 Camera-move presets in the prompt: static/locked, pan L/R, tilt up/down
23. 🔧 Push in / pull out (dolly)
24. 🔧 Truck left/right, pedestal up/down
25. 🔧 Orbit / arc around the subject
26. 🔧 Crane / jib move
27. 🔧 Handheld (subtle shake) vs gimbal (smooth)
28. 🔧 Zoom in/out vs dolly (and dolly-zoom "vertigo")
29. 🔧 Whip pan (fast, for transitions)
30. 🔧 Follow / tracking shot (camera moves with subject)
31. 🔧 Speed of move: slow / medium / fast
32. 🧪 Motion LoRAs for specific camera styles

## D. Lens & optics
33. 🔧 Focal-length cues: 16mm wide, 35mm, 50mm, 85mm portrait, 200mm telephoto
34. 🔧 Depth of field: shallow (bokeh) vs deep focus
35. 🔧 Rack focus (focus shifts between subjects)
36. 🔧 Anamorphic look / lens flares
37. 🔧 Aperture feel (f/1.8 creamy vs f/11 sharp)
38. 🔧 Tilt-shift / miniature look
39. 🔧 Fisheye / wide distortion

## E. Lighting & mood
40. 🔧 Time of day: dawn, golden hour, midday, dusk, blue hour, night
41. 🔧 Lighting style: three-point, Rembrandt, rim/backlight, silhouette, high-key, low-key
42. 🔧 Soft vs hard light
43. 🔧 Practical lights (neon, candle, firelight, screen glow)
44. 🔧 Weather & atmosphere: fog, haze, rain, snow, dust, god rays
45. 🔧 Colour temperature (warm/cool)
46. 🔧 Mood presets (cheerful, tense, dreamy, noir, epic)

## F. Scene & story structure ⭐
47. ✅ Multi-scene movie from a list of scenes
48. 🔧 Script/story → scenes (local model splits a story into shots)
49. 🔧 Storyboard view (keyframe thumbnails in order before rendering)
50. 🔧 Per-scene duration & ordering (drag to reorder)
51. 🔧 Beat/shot templates (establishing → action → reaction → resolution)
52. 🔧 Scene "intent" field (what should happen) separate from visual description
53. 🔧 Auto shot-list from a one-line logline
54. 🔧 Dialogue/subtitle per scene (burned-in captions) ✅ captions exist
55. 🔧 Act structure helper (intro / build / payoff)

## G. Character & continuity ⭐
56. ✅ Global "characters & style" prepended to every scene
57. 🔧 Character library (name → description + reference image + seed)
58. 🧪 Keep a face across scenes (IP-Adapter / face reference)
59. 🔧 Wardrobe/props consistency notes carried across scenes
60. 🔧 Consistent location/set description across scenes
61. 🔧 Shared seed for a run (same look across shots)
62. 🔧 Continuity check reminder (lighting/time-of-day match between adjacent scenes)
63. 🧪 Character turnaround sheet (same person, many angles)

## H. Motion & physics (realism) ⭐
64. ✅ Motion strength control (subtle/normal/strong)
65. 🔧 Named motion: walking, running, turning, sitting, gesture, wind, water flow
66. 🔧 Subject-vs-camera motion separated in the prompt
67. 🧪 RIFE interpolation — smooth, realistic motion (biggest visible win)
68. 🔧 Slow-motion / time-lapse / speed ramp
69. ✅ Deflicker (brightness stability)
70. 🔧 Loop-friendly motion (seamless loop)
71. 🧪 Physics cues (gravity, cloth, hair, splashes) + enhance-a-video node
72. 🔧 Hold/ease timing on camera moves (ease-in/out)

## I. Transitions between shots ⭐
73. ✅ 12 transitions: crossfade, dissolve, wipes, slides, circle, radial, fade through black/white, cut
74. 🔧 Per-seam transition (different transition at each cut)
75. 🔧 Match cut (shape/motion continues across the cut)
76. 🔧 Whip-pan / motion-blur transition
77. 🔧 Transition duration per seam
78. 🔧 J-cut / L-cut (audio leads or trails the picture)

## J. Editing & pacing
79. 🔧 Auto-trim dead frames at shot ends
80. 🔧 Rhythm/pacing presets (fast cuts vs slow/contemplative)
81. 🔧 Beat-synced cuts to the music
82. 🔧 Reorder/replace a single scene without re-rendering the rest
83. 🔧 Re-roll one scene (new seed) and restitch
84. 🔧 Trim handles per scene (in/out points)

## K. Colour & finishing
85. 🔧 Colour-grade LUTs (teal-orange, warm film, cold, noir, vintage)
86. 🔧 Film grain / halation / bloom
87. 🔧 Vignette
88. 🔧 Colour-match between scenes (consistent grade)
89. 🔧 Aspect-ratio & letterbox (2.39:1 cinematic bars)
90. 🔧 Safe-area guides for text

## L. Audio (makes it feel finished) ⭐
91. 🔧 Background music from a prompt (local engine) + duck under narration ✅ assembler supports audio
92. 🔧 Narration/voiceover per scene (local TTS)
93. 🔧 Sound effects per scene (whoosh, footsteps, ambience)
94. 🔧 Ambience bed (room tone, nature, city)
95. 🔧 Auto-duck music under speech
96. 🔧 Beat detection → suggest cut points
97. 🧪 Lip-sync a character to narration

## M. Text & motion graphics
98. ✅ Title / intro / end cards
99. ✅ On-screen captions / lower-thirds
100. 🔧 Animated titles (fade/slide in)
101. 🔧 Kinetic captions (word-by-word, karaoke)
102. 🔧 Logo / watermark overlay
103. 🔧 Credits roll
104. 🔧 Callouts / arrows / highlights

## N. Precise control (structure & pose) 🧪
105. 🧪 ControlNet: copy a pose into the shot
106. 🧪 ControlNet depth: copy a 3D layout
107. 🧪 ControlNet canny/lineart: copy composition from a sketch
108. 🧪 Drive motion from a reference video (video-to-video)
109. 🧪 Pose/skeleton editor for the keyframe
110. 🧪 Segmentation (change only one region)
111. 🧪 Inpaint a region of the first frame before animating

## O. Prompt craft (accuracy)
112. 🔧 Prompt enhancer tuned for video (adds shot, camera, lighting, lens) — ✅ basic enhancer exists
113. 🔧 Negative-prompt presets for video (anti-warp, anti-flicker) — ✅ strong default
114. 🔧 Prompt templates per genre (cinematic, anime, documentary, product, nature)
115. 🔧 Structured prompt builder (subject · action · setting · camera · light · mood)
116. 🔧 Prompt weighting for the key subject
117. 🔧 "What NOT to move" hints (keep background still)

## P. Quality & accuracy (engine) ⭐
118. ✅ Step presets (8/20/30), ✅ CFG capped to avoid flicker
119. ✅ Shift at the TI2V-5B default (8.0) + adjustable
120. ✅ Sampler/scheduler choice
121. 🧪 4-step Lightning distill LoRA (≈20× faster) — biggest speed/quality win
122. 🔧 Resolution ladder (480p draft → 720p/1080p final)
123. 🔧 Draft mode (fast, low-step preview) then final render
124. 🧪 Tiled VAE decode for higher res on 6 GB
125. 🔧 Longer clips via more chained parts (already chained) — expose max length

## Q. Performance (6 GB card) ⭐
126. ✅ VRAM mode selector (Low / Very low / CPU)
127. 🔧 Auto-retry a shot at lower settings on out-of-memory
128. 🔧 Overnight/batch queue (render many scenes unattended)
129. 🔧 Resume a movie if one scene fails (others kept) — parts already survive
130. 🔧 Time estimate per scene + total
131. 🔧 Low-res storyboard pass first (cheap), then full render

## R. Workflow & UX
132. 🔧 Storyboard thumbnails before the slow render ⭐
133. 🔧 Save/load a movie project (scenes + settings)
134. 🔧 Duplicate a scene
135. 🔧 Preview a single scene before building the whole movie
136. 🔧 Export settings with each movie (reproducible)
137. 🔧 Render history / versions
138. 🔧 One-click "make a 3-scene teaser from this idea"
139. 🔧 Templates (product ad, travel reel, explainer, story short)
140. 🔧 Export presets (YouTube 16:9, Reels/Shorts 9:16, square)

---

## Suggested build order (most impact first)
1. **Storyboard pass** — generate all keyframes, show thumbnails, approve/replace, *then* render (saves hours of wrong renders). [49, 132, 5]
2. **Shot & camera preset menus** — dropdowns that inject shot-size + camera-move + lens + lighting into the prompt. Huge quality jump, pure prompt-craft, zero GPU risk. [B, C, D, E]
3. **Script → scenes** — paste a story, local model splits it into shots with suggested camera/shot for each. [48, 53]
4. **Audio layer** — music + narration + SFX per scene (assembler already mixes audio). [L]
5. **Character library** — reusable characters (desc + reference + seed) for consistency. [57, 56]
6. **Laptop session** — RIFE (smooth motion) + 4-step Lightning LoRA + ControlNet/IP-Adapter. [67, 121, N]
