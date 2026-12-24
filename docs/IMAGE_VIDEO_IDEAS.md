# Image & Video — 300 improvement ideas + install plan

All local, nothing leaves the PC. Tuned for a 6 GB card (RTX 2060) with upgrade paths.
Legend: ✅ shipped · 🔧 buildable in-app now · 🧪 needs a laptop session (custom node + GPU test).

---

## Ready-to-install plan (the GPU features you asked to "add")

These need ComfyUI custom nodes + model downloads + real-GPU verification — we run this together at the laptop:

1. **RIFE frame interpolation** 🧪 — node: ComfyUI-Frame-Interpolation; smooth, realistic motion + invisible seams. Biggest video win.
2. **ControlNet (SD 1.5)** 🧪 — node: comfyui_controlnet_aux + models: openpose / depth / canny / lineart / softedge. Copy **pose**, **shot/composition**, **depth** from a reference.
3. **IP-Adapter** 🧪 — node: ComfyUI_IPAdapter_plus + models. Keep a **face/subject**, change **dress/scene** (reference identity).
4. **Face restore** 🧪 — node: Facerestore/ReActor + GFPGAN/CodeFormer (personal use). Fix small/blurry faces.
5. **Inpaint / outpaint** 🔧→🧪 — mask an area and change only it; extend the canvas.
6. **Colour-match between video parts** 🔧 — stop brightness/colour drift across chunks (tune on real footage).

Already shipped: stronger negative prompt ✅, dedicated VAE ✅, EasyNegative ✅, hi-res fix ✅, LCM fast mode ✅, batch-by-reference ✅, 480p ✅, part-saving ✅, crossfade seams ✅.

---

## A. Image generation core (1–20)
1. Prompt weighting `(word:1.3)` and `[word]` de-emphasis
2. Negative-prompt presets (people, landscape, product, anime)
3. Positive-prompt presets / templates per style
4. Prompt library with save/reuse/favourite
5. Prompt history with one-click re-run
6. Random prompt / "surprise me" generator
7. Prompt translator (type in any language → English prompt)
8. Auto prompt-enhancer (local LLM expands a short idea)
9. Prompt linter (warns about conflicting terms)
10. Wildcards (`__color__ car`) for varied batches
11. Per-image seed display + copy
12. Lock seed / randomize seed toggle
13. Seed travel (small seed steps for near-duplicates)
14. CFG slider with live explanation
15. Steps slider with quality/speed hint
16. Sampler picker (Euler a, DPM++ 2M, DPM++ SDE, LCM)
17. Scheduler picker (karras, normal, sgm_uniform)
18. Clip-skip control (1–2) for stylized models
19. Aspect-ratio presets (1:1, 16:9, 9:16, 4:3, 3:2)
20. Exact width/height with multiple-of-8 snapping

## B. Prompt & semantic control (21–40)
21. Regional prompting (different prompt per area)
22. Prompt scheduling (`[cat:dog:0.5]` mid-generation swap)
23. BREAK keyword to separate concepts
24. Attention couple (two subjects, two prompts)
25. Colour palette prompt helper
26. Lighting prompt helper (golden hour, studio, rim)
27. Camera/lens prompt helper (35mm, bokeh, macro)
28. Composition prompt helper (rule of thirds, centered)
29. Emotion/expression helper for portraits
30. Material helper (metal, glass, fabric, skin)
31. Artist/style reference chips (generic, not named people)
32. Style strength slider
33. "Describe this image" (local vision model → prompt)
34. Image-to-prompt (reverse engineer a reference)
35. Prompt A/B compare side by side
36. Token counter / truncation warning
37. Save prompt + settings as a reusable "recipe"
38. One-click "make it more detailed / simpler"
39. Tag auto-complete (danbooru-style) for anime models
40. Prompt presets per installed model

## C. Image quality & flaw-fixing (41–60)
41. Stronger negative prompt ✅
42. Dedicated VAE for colour ✅
43. EasyNegative embedding ✅
44. Hi-res fix ✅
45. ADetailer-style auto face re-detail 🧪
46. Auto hand re-detail 🧪
47. Eye-fix pass 🧪
48. Skin-texture enhancer
49. Face-restore (GFPGAN/CodeFormer) 🧪
50. CFG rescale to stop "fried" images
51. Dynamic thresholding
52. Noise offset for better darks/brights
53. FreeU quality boost (node setting)
54. Self-attention guidance (SAG)
55. Perturbed-attention guidance (PAG)
56. Tiled VAE decode (low-VRAM, fewer artifacts)
57. Colour-match output to a reference image
58. Auto white-balance / exposure fix
59. Film-grain / de-grain toggle
60. Artifact/JPEG cleanup pass

## D. Composition & camera control — ControlNet (61–80)
61. OpenPose: copy a body pose 🧪
62. OpenPose hands + face 🧪
63. Depth: copy 3D layout 🧪
64. Canny: copy edges/structure 🧪
65. Lineart: from a sketch 🧪
66. Scribble: rough doodle → image 🧪
67. SoftEdge for gentle structure 🧪
68. Normal map control 🧪
69. Segmentation (colour regions → objects) 🧪
70. MLSD straight lines (architecture) 🧪
71. QR/pattern control (hidden shapes) 🧪
72. Reference-only (style without a model) 🧪
73. Tile ControlNet for upscaling detail 🧪
74. Multi-ControlNet (pose + depth together) 🧪
75. ControlNet strength + start/end step
76. Pose editor (drag a skeleton) 🧪
77. Pose library (common poses) 🧪
78. Depth from a 3D scene / photo
79. "Same shot, new subject" workflow 🧪
80. "Same subject, new pose" workflow 🧪

## E. Reference & identity — IP-Adapter (81–96)
81. IP-Adapter: subject from a reference 🧪
82. IP-Adapter Face (keep a face) 🧪
83. IP-Adapter Plus (stronger likeness) 🧪
84. Style transfer from a reference image 🧪
85. Outfit/dress swap from a reference 🧪
86. Multiple reference images blended 🧪
87. Reference strength slider
88. Keep face, change everything else 🧪
89. Character sheet (same character, many angles) 🧪
90. Consistent character across a batch 🧪
91. Save a character (desc + seed + ref) ✅/🧪
92. Character library with thumbnails
93. Face swap into an existing photo 🧪
94. De-identify / anonymize a face
95. Age/expression adjust on a kept face 🧪
96. Batch by reference (each slot a different ref) ✅

## F. Editing — inpaint / outpaint / local (97–116)
97. Inpaint: mask + replace an area 🧪
98. Brush mask editor with soft edges
99. Auto-mask by clicking an object (SAM) 🧪
100. Mask by text ("the sky") 🧪
101. Remove object + fill background 🧪
102. Replace object (swap the dress) 🧪
103. Add object into a scene 🧪
104. Outpaint / extend the canvas 🧪
105. Uncrop to a new aspect ratio 🧪
106. Background remove ✅
107. Background replace (solid / image / AI) 🔧
108. Relight a photo (change lighting direction) 🧪
109. Recolor an object only
110. Change time of day / season
111. Sky replacement
112. Blemish / object cleanup brush
113. Content-aware move
114. Perspective / lens-distortion fix
115. Straighten + auto-crop
116. Non-destructive edit history (undo stack)

## G. Upscaling & detail (117–131)
117. Real-ESRGAN 4× ✅
118. Ultrasharp / anime upscalers (pick model)
119. Tiled upscale for 4K/8K on 6 GB
120. SD-upscale (adds real detail, not just pixels) 🧪
121. Face-aware upscale 🧪
122. Upscale a folder in batch ✅
123. Upscale-then-refine pass
124. Denoise strength on upscale
125. Compare 1×/2×/4× previews
126. Smart sharpen with halo control
127. Chroma/colour upscale
128. Restore old/low-res photos
129. Upscale video frame-by-frame ✅
130. Target-size upscale (fit to 1080p/4K)
131. Keep file size reasonable (quality slider)

## H. Style & aesthetics (132–146)
132. Style presets: photo, cinematic, anime, 3D, oil, watercolor
133. LoRA support (load style LoRAs) ✅(engine)
134. LoRA strength slider + stacking
135. LoRA library with previews
136. Style-mixing (two LoRAs blended)
137. Textual-inversion embeddings ✅(engine)
138. Aesthetic scorer (rank a batch) 🧪
139. Auto-pick the best of N
140. Colour-grade presets (teal-orange, noir)
141. LUT apply to outputs
142. Vignette / bloom / glow toggles
143. Border / frame / passe-partout
144. Watermark (your own, optional)
145. Consistent brand style profile
146. "Match this reference's style" one-click 🧪

## I. Video generation core (147–166)
147. 480p / 720p / 1080p ✅
148. Text-to-video ✅
149. Image-to-video (animate a picture) ✅
150. Keyframe (start + end image) 🧪
151. Length control (5–60 s) ✅
152. Continuous long video from parts ✅
153. Crossfade seams ✅
154. Extend an existing clip ✅
155. FPS control (16/24/30)
156. Motion strength (subtle/normal/strong) ✅
157. Negative prompt for video ✅
158. Model picker (Wan / LTX / AnimateDiff) ✅(catalog)
159. Seed control for video
160. Prompt travel (scene changes mid-clip) 🧪
161. Camera-motion presets (pan, zoom, orbit) 🧪
162. Loop / ping-pong video
163. Still-with-parallax (2.5D) 🧪
164. Storyboard → shots → video ✅(Recipes)
165. Shot list from a script
166. Aspect presets for video (16:9, 9:16, 1:1)

## J. Video motion & smoothness (167–186)
167. RIFE interpolation (smooth motion) 🧪
168. FILM interpolation alternative 🧪
169. minterpolate smoothing ✅
170. Slow-motion (interpolate to high fps) 🧪
171. Motion blur control
172. Deflicker filter
173. Temporal denoise
174. Stabilization (remove shake)
175. Optical-flow guided consistency 🧪
176. FreeInit (less flicker) 🧪
177. Context overlap tuning for parts
178. Longer overlap for smoother joins
179. Motion LoRAs (pan/zoom styles) 🧪
180. Frame-blend vs. true interpolation choice
181. Hold-last-frame to pad length
182. Reverse clip
183. Speed ramp (ease in/out)
184. Drop duplicate/near-identical frames
185. Smooth loop finder
186. Per-part re-roll (Retake a bad chunk) 🧪

## K. Video consistency & continuity (187–201)
187. Seed lock across parts ✅
188. Colour-match between parts 🔧
189. Brightness/exposure match between parts
190. Character consistency (IP-Adapter) 🧪
191. Background consistency lock
192. Lighting continuity
193. Keep last-frame as next start ✅
194. Reference image for the whole video 🧪
195. Style LoRA applied to all parts
196. Palette lock across the clip
197. Subject tracking across frames 🧪
198. Auto-detect and fix a jump cut
199. Continuity report (flags drift)
200. Re-generate only the drifting part 🧪
201. Blend overlap region (not just crossfade)

## L. Video editing (202–221)
202. Trim / cut clips
203. Split / join clips
204. Multi-clip timeline
205. Transitions (fade, dissolve, wipe)
206. Speed change (slow/fast)
207. Reverse
208. Crop / resize / reframe
209. Pan-and-scan auto-reframe (16:9→9:16) 🧪
210. Remove silences (auto) ✅(skill)
211. Cut on scene changes (auto)
212. Captions from transcript ✅
213. Styled captions (fonts, colours, karaoke)
214. Lower-thirds / titles
215. Logo / watermark overlay
216. Picture-in-picture (webcam bubble)
217. Freeze-frame / still export
218. Colour grade the whole video
219. Stabilize + deshake
220. Export GIF / WebP / MP4
221. Thumbnail picker from frames

## M. Audio for video (222–236)
222. Text-to-speech narration ✅
223. Voice cloning (consent) ✅
224. Dubbing (translate + re-voice) 🔧
225. Background music from text ✅
226. Sound effects from text ✅
227. Auto-duck music under narration
228. Beat-sync cuts to music
229. Noise removal / cleanup
230. Volume levelling / normalize
231. Lip-sync a face to audio 🧪
232. Audio waveform editor
233. Fade in/out audio
234. Multiple audio tracks
235. Royalty-free local music library
236. Match music mood to the video

## N. Batch, automation & workflow (237–256)
237. Batch generation (N images) ✅
238. Batch by reference ✅
239. Batch by prompt list
240. Batch by seed list
241. XYZ grid (compare settings) 🧪
242. Queue manager (pending jobs)
243. Scheduled runs (overnight) ✅
244. Recipes: one idea → many outputs ✅
245. Batch recipes over many ideas ✅
246. Watch-folder (drop images → auto-process)
247. Presets you can save and share
248. Pipeline builder (chain steps)
249. One-click "generate → upscale → caption"
250. Auto-organize outputs by date/project
251. Favourites / star system
252. Tags + search within a project folder
253. Re-run last job button
254. Export settings with each image (metadata)
255. Import settings from a PNG
256. Headless/CLI mode for power users

## O. Performance & low-VRAM (257–271)
257. 480p default on 6 GB ✅
258. Tiled VAE decode
259. Model CPU offload / sequential offload
260. Group (block) offload 🧪
261. 8-bit / 4-bit quantized models 🧪
262. GGUF model support 🧪
263. fp16 (Turing-safe, no bf16) ✅(setup)
264. LCM / Turbo few-step modes ✅/🧪
265. Auto profile by detected VRAM 🧪
266. Out-of-memory auto-retry at lower settings 🔧
267. Preview while generating (low-res) 🧪
268. Pause / resume / cancel jobs
269. VRAM/RAM live meter
270. Keep models warm between jobs
271. Benchmark + recommended settings ✅

## P. Models & asset management (272–281)
272. AI Catalog with licences ✅
273. Incomplete-download detection ✅
274. One-click model install ✅
275. Delete / clean up models ✅
276. Per-model default settings
277. Model info cards (what it's good at)
278. Switch models without restart 🔧
279. Favourite / pin models
280. Disk-usage by model
281. Verify model integrity (hash/size) ✅

## Q. UI / UX / usability (282–296)
282. Light + dark + colour themes ✅
283. Gallery with zoom + metadata ✅
284. Before/after slider for edits
285. Side-by-side compare
286. Drag-drop images in
287. Copy image to clipboard
288. Keyboard shortcuts
289. Full-screen viewer
290. Progress with time estimate
291. Plain-English error messages ✅(partial)
292. In-app guide / tooltips
293. Undo / redo everywhere
294. Pin favourite settings to the top
295. Mobile-friendly layout (local network)
296. Guided "first good image" walkthrough

## R. Export, sharing & safety (297–300)
297. Export presets (web, print, social sizes)
298. Strip or keep metadata (privacy choice)
299. 100% local, nothing uploaded ✅
300. Optional consent gates for face/voice ✅(rules)
