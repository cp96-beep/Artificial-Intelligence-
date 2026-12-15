# Getting the best from Local AI Studio

## Text AI (chat, stories, analysis)
- **Bigger model = smarter, slower.** 3B is fine for quick chat, 7-8B is a good all-rounder, and 14B+ writes
  much better stories and analysis. Change it in *Manage → Model manager*.
- **Give it a role and an example.** "You are a children's author. Write like this example: ..." beats "write a story".
- **Ask for structure.** "Give me 5 options as a numbered list", "use a table", "answer in 3 sentences".
- **Revise instead of starting over.** In the story writer, use *Rewrite with my changes*, e.g. "make the ending happier".
- **Analysis:** ask specific questions ("which month had the highest sales?"). Type `chart <column>` for a chart.
  Small models can get numbers wrong, so check important figures in Excel.

## Coding agent
- **Start small, then grow.** Build "a window with a button that renames photos" first, then add features one by one.
- **One change per message.** Small, clear requests give much better results than one huge request.
- **Use `/run` and paste errors back.** This is how the agent fixes its own mistakes.
- **Use `/undo` freely.** Every change is saved with Git.
- Local models are weaker than Claude. For big apps, plan in chat and let the agent build the parts.

## Images
- **Prompt formula:** subject + action + setting + lighting + camera/style + quality words.
  Example: "a red fox on a mossy rock, misty forest at sunrise, soft golden light, 85mm photo, highly detailed".
- **Make 4, keep the best.** Then use *AI edit* with a low strength (0.3) to refine it.
- **Finish with the AI upscaler** for print or 4K.

## Video
- **Describe motion and camera:** "slow dolly-in", "camera pans left", "the girl turns and smiles".
- **Start from a picture** (picture-to-video) to control the look. Make the picture first with Image AI.
- **Long videos:** keep the same characters, place and style words in every shot so the parts flow together.
- **Speed:** test at 720p first, then make the final version at 1080p, or AI-upscale it.
- **Smooth motion:** finish with *Make motion smoother (60 fps)*.

## Voice
- **Punctuation shapes the voice.** Commas add short pauses and full stops add longer ones.
  Write numbers as words ("twenty twenty-six").
- **Voice cloning sample:** 10-30 s of clean speech, one speaker, no music, in a quiet room.
- **Clean up recordings** with *Clean noise + even out volume*, then *Normalize loudness*.

## Automation workflow (Shorts / YouTube)
1. Generate 10 ideas in chat.
2. *Story → video* with the Tall 9:16 shape and word-highlight captions.
3. Make a thumbnail with the *Thumbnail maker*.
4. Ask chat for a title, description and tags.
5. Check everything before posting. AI can make mistakes.

## Keeping it healthy
- Run *Manage → Clean up space* now and then. Video work leaves big frame folders.
- Run *Manage → Update everything* about once a month.
- Use the *Privacy monitor* any time you want proof that nothing is being sent out.
- If something stops working: restart the laptop, then run the setup again. It repairs what is missing.

## Improvement roadmap (ideas for future versions)
- Consistent characters across scenes (reference picture / IP-Adapter)
- RIFE AI frame interpolation (better than the current 60 fps smoothing)
- Lip-sync for talking characters
- Batch "content factory" and an overnight job queue
- A windowed app (tabs) instead of the text menu
- Local document search across all your files (RAG)
- Commercial-friendly local music model
