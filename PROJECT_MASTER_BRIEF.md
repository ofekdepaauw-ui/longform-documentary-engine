<!-- The owner's brief, word for word (27 Dec 2026). Source of truth. Only the owner changes it; evidence that challenges it goes in NICHE_VALIDATION.md. -->

# PROJECT MASTER BRIEF — ANIMATED LONG-FORM YOUTUBE CHANNEL

You are now the primary builder, technical architect and production agent for a new YouTube automation project.

Your job is to turn the strategy below into a real, working, scalable repository that can eventually research, plan, write, animate, voice, render, evaluate, publish and continuously improve long-form YouTube documentaries with minimal human intervention.

This is not a brainstorming exercise. We want to build an actual production system.

I want you to understand the entire vision before making architectural decisions or writing code.

⸻

1. THE BUSINESS OBJECTIVE

Our goal is to build a profitable English-language YouTube channel focused on animated long-form documentaries.

The primary objective is maximum sustainable revenue, not simply views or subscriber count.

We want:

* Strong long-form viewership.
* Attractive advertiser demographics and RPM.
* Evergreen content that continues generating views.
* Opportunities for sponsorships and affiliate revenue.
* A recognizable channel identity.
* An automated production pipeline that can scale.
* A system that learns from every published video.

We are willing to experiment with different production techniques, animation styles and tools if they improve the final result or ROI.

We do not want to spend months building an unnecessarily complicated system before producing our first video.

Build something that works, measure it, and improve it.

2. THE NICHE WE SELECTED

Our leading direction is:

Animated financial investigations and corporate documentaries.

The channel investigates the stories behind companies that made billions, lost billions, manipulated markets, built enormous business empires or collapsed in spectacular ways.

We are NOT creating:

* Generic finance tutorials.
* Stock market predictions.
* Generic animated educational videos.
* Basic business biographies.
* Repetitive AI-generated facts videos.

We want to make entertaining, cinematic documentary experiences.

Our main content pillars:

1. CORPORATE COLLAPSES
    * Companies that went bankrupt.
    * Businesses that lost their competitive advantage.
    * Failed business models.
    * How successful companies destroyed themselves.
2. CORPORATE FRAUD AND FINANCIAL SCANDALS
    * Accounting fraud.
    * Ponzi schemes.
    * Market manipulation.
    * Corporate deception.
    * Financial scandals and investigations.
3. BUSINESS EMPIRES AND COMPETITION
    * How companies became dominant.
    * How monopolies developed.
    * Business rivalries.
    * How one company destroyed another.
    * The decisions behind extraordinary business success.
4. HIDDEN BUSINESS ECONOMICS
    * How companies actually make money.
    * Hidden economics behind familiar products.
    * Financial systems that ordinary consumers don’t understand.
    * Business models that appear impossible or counterintuitive.

These pillars should be tested against actual YouTube demand and competition.

Do not assume every pillar will perform equally well. Track results and eventually prioritize the highest-performing subjects.

3. MARKET RESEARCH AND COMPETITORS

Our research identified several channels worth studying:

* Sonny Finance — accessible animated financial explanations.
* Eraser Economics — animated economics and corporate stories.
* MagnatesMedia — cinematic business documentaries.
* Monkey Business — character-led animated business storytelling.
* Day One Films — animated financial and business documentaries.
* Capital Absurd — animated financial storytelling.

We also want to study adjacent competitors:

* The Infographics Show.
* Deconstructed.
* The B1M.
* Real Engineering.
* Wendover Productions.

Important strategic observations:

* Generic animated explainers are highly competitive.
* Business documentaries have demonstrated significant audience demand.
* Character-led animation can help create a recognizable identity.
* Small channels can sometimes achieve disproportionate views through exceptional topic selection and packaging.
* A smaller, specialized channel can compete through stronger storytelling and more distinctive visual presentation.

The earlier research suggested that animated business investigations could be an attractive opportunity, but we have NOT yet completed a rigorous channel-by-channel competitive audit.

IMPORTANT: Treat previously discussed channel statistics and market estimates as preliminary research, not verified facts. Recheck current figures, dates, video performance and sources before making decisions.

I want a research system that can continually discover:

* New competitors.
* Small channels achieving unusually high views.
* Topics generating disproportionate interest.
* Videos outperforming their creators’ normal performance.
* Underserved subtopics.
* Changes in demand and competition.

We should not select topics just because they sound interesting.

4. CHANNEL IDENTITY AND CREATIVE DIRECTION

Our proposed channel identity is:

THE MONEY FILES

Proposed tagline:

“Every fortune has a story. Every collapse leaves clues.”

This is a working name. Check availability before committing to branding.

The central creative concept:

A recurring animated investigator opens a new financial case in every episode.

The investigator acts as the audience’s guide.

He enters company headquarters, examines documents, discovers suspicious transactions, travels through historical events and explains what happened.

However, the channel should use a HYBRID storytelling format:

* A recognizable recurring investigator/narrator.
* Additional animated characters portraying real historical figures and participants.
* Cinematic scenes that recreate important historical events.
* Visual explanations of financial systems and business models.
* Maps, charts, documents and animated diagrams.

The investigator should not dominate every scene. He is a storytelling device, not the entire show.

Each episode should feel like an animated documentary investigation rather than a slideshow with a cartoon character.

Visual direction

We want high-quality cinematic 2D/2.5D animation with selective 3D.

Visual characteristics:

* Cinematic lighting.
* Interesting camera movements.
* Detailed environments.
* Consistent character designs.
* Expressive character animation.
* Atmospheric environments.
* Dynamic transitions.
* Visually understandable financial diagrams.
* High-quality compositions and thumbnails.

We are open to changing the exact visual style if testing reveals a better balance between quality, production speed and cost.

Do not try to generate every second as an expensive AI video clip.

Explore combinations of:

* 2D character animation.
* 2.5D parallax.
* 3D environments.
* Motion graphics.
* Animated charts.
* AI-generated backgrounds.
* Selective AI video generation.
* Reusable character rigs and assets.

The result must look intentional and consistent.

5. VIDEO FORMAT

Initial target:

* Language: English.
* Audience: Worldwide, with particular interest in the US, UK, Canada and Australia.
* Format: Long-form YouTube.
* Initial duration: 15–25 minutes.
* Initial upload goal: 1–2 videos per week, subject to actual production feasibility.
* Narration: Consistent, professional English voice.
* Aspect ratio: 16:9.
* Resolution: 1080p minimum, with a future 4K option.

The first few videos should prioritize quality over quantity.

Do not force videos to reach 25 minutes if the story only supports 16 minutes.

6. INITIAL VIDEO IDEAS

These are initial candidates, not finalized scripts:

1. How Enron Fooled Almost Everyone.
2. How Blockbuster Lost to Netflix.
3. The Billion-Dollar Scam That Fooled Wall Street.
4. How Boeing Lost Its Reputation.
5. The Company That Secretly Controlled an Entire Industry.

Generate more ideas and evaluate them before selecting our first production.

Potential additional subjects:

* The rise and collapse of major companies.
* Corporate accounting scandals.
* Financial institutions that collapsed.
* Billion-dollar business mistakes.
* Failed mergers and acquisitions.
* Companies that created seemingly unbeatable monopolies.
* Companies that became victims of their own success.

Each topic needs a compelling story, enough reliable research material and a viable visual production plan.

7. THE AUTOMATION SYSTEM WE WANT

This is the most important technical requirement.

We want a complete automated production repository, similar in philosophy to our existing Roblox Shorts automation project, but designed specifically for long-form animated documentaries.

The ideal workflow:

DISCOVER → RESEARCH → SELECT → SCRIPT → GRADE → STORYBOARD → ANIMATE → VOICE → EDIT → RENDER → QA → PUBLISH → ANALYZE → IMPROVE.

Every stage should have its own modules, outputs, validation rules and logs.

A. Topic discovery agent

Automatically identify possible documentary topics.

Inputs:

* Current trends.
* Search interest.
* YouTube video performance.
* Competitor uploads.
* Historical evergreen opportunities.
* News and business developments.

For each topic, generate:

* Topic description.
* Why people would watch.
* Evidence of demand.
* Competition analysis.
* Relevant competitors.
* Potential titles.
* Potential thumbnail concepts.
* Monetization suitability.
* Research availability.
* Production complexity.

Produce a ranked list of opportunities.

B. Competitor intelligence

Build a database of relevant channels and videos.

Track:

* Channel name and URL.
* Subscriber count.
* Total channel views.
* Upload frequency.
* Average views.
* Recent video performance.
* Video length.
* Views relative to subscriber count.
* Unusually successful videos.
* Titles and thumbnail characteristics.
* Content categories.

Identify small channels achieving disproportionate results.

Do not confuse a large number of views with a low-competition opportunity.

We want to identify topics where demand is strong but the existing supply of quality content is relatively weak.

C. Research agent

This must be a serious research process.

For every selected topic:

* Find primary sources whenever possible.
* Collect reputable news articles.
* Find financial filings and company reports.
* Build a chronological timeline.
* Verify financial figures.
* Verify quotations.
* Identify disputed claims.
* Record source URLs.
* Record publication dates.
* Distinguish facts from allegations and interpretations.

Create a structured research document.

Every significant factual statement in the final script should be traceable to a source.

Never invent dialogue, financial figures or historical events.

Where dramatization is used, make it clear that it is a reconstruction rather than an authentic recording.

D. Scriptwriting agent

Write original documentary scripts.

The writing should prioritize:

* Strong opening hooks.
* Immediate curiosity.
* Narrative progression.
* Suspense.
* Interesting characters.
* Stakes and consequences.
* Unexpected developments.
* Clear explanations.
* Strong endings.

Suggested structure:

1. Cold open.
2. Establish the mystery or central question.
3. Introduce the company and its ambitions.
4. Explain the business model.
5. Show the rise.
6. Introduce the problems.
7. Escalate the conflict.
8. Reveal the decisive events.
9. Explain the consequences.
10. Deliver the final insight.

This is a flexible framework, not a rigid template.

Avoid generic AI writing, repetitive transitions, unnecessary introductions and artificial suspense.

The script must sound like an experienced documentary storyteller.

E. Script grading and rewriting

Create a separate evaluation system.

Grade each script on:

* Opening hook.
* Storytelling.
* Retention potential.
* Originality.
* Factual accuracy.
* Narrative clarity.
* Emotional engagement.
* Pacing.
* Visual storytelling potential.
* Monetization suitability.

Use a 100-point scoring system.

Do not allow a weak script to enter production.

The grader must explain weaknesses and provide specific revision instructions.

A second evaluation pass should assess whether revisions actually improved the script.

F. Storyboard agent

This is essential for animation.

Do not simply give an image model the entire script and hope for a coherent video.

Break the script into scenes and shots.

For each shot define:

* Scene ID.
* Narration segment.
* Duration.
* Location.
* Characters.
* Character actions.
* Environment.
* Camera position.
* Camera movement.
* Lighting.
* Visual style.
* Animation requirements.
* Sound effects.
* Transition.
* Asset requirements.

The storyboard should be detailed enough that a production agent can create the shot without inventing the visual direction.

It should also identify which assets can be reused.

G. Character and asset consistency

Create a character bible.

The recurring investigator needs:

* Fixed appearance.
* Clothing.
* Color palette.
* Proportions.
* Expressions.
* Pose references.
* Voice identity.
* Personality.

Additional characters should be created as needed.

Build an asset library containing:

* Characters.
* Environments.
* Props.
* Company buildings.
* Documents.
* Charts.
* Vehicles.
* Backgrounds.
* Reusable animations.

Maintain consistency across episodes.

Do not regenerate everything from scratch when reusable assets exist.

H. Animation and scene production

Build a flexible production system that can combine multiple rendering methods.

Investigate the most cost-effective tools for:

* Character animation.
* Image generation.
* Video generation.
* 3D scenes.
* Motion graphics.
* Charts and diagrams.
* Camera movements.
* Scene composition.

Prioritize controllability and consistency over flashy but unpredictable generations.

Every generated scene should be checked against its storyboard.

Where a shot is weak, regenerate or repair it.

Do not silently accept broken visuals.

I. Voiceover and audio

Generate narration with a consistent voice.

Support:

* Voice selection.
* Pronunciation dictionaries.
* Sentence-level timing.
* Audio segmentation.
* Retakes.
* Dialogue synchronization.
* Music.
* Sound effects.
* Loudness normalization.

Audio should sound like a professional documentary.

Narration must remain clear above music and sound effects.

J. Editing and rendering

Automatically assemble:

* Scenes.
* Narration.
* Sound effects.
* Background music.
* Transitions.
* Subtitles.
* Motion graphics.
* Opening and closing sequences.

Support:

* 1080p.
* 16:9.
* 30 FPS initially.
* Configurable rendering settings.

Produce intermediate previews and a final master video.

K. Quality assurance

Create a dedicated QA agent.

It must inspect:

* Missing scenes.
* Incorrect scene order.
* Audio glitches.
* Incorrect subtitles.
* Character inconsistencies.
* Visual artifacts.
* Abrupt transitions.
* Repeated shots.
* Silent sections.
* Pacing issues.
* Factual inconsistencies.
* Copyright risks.

The QA agent must be able to reject a video and send specific repair instructions back to the relevant production stage.

We want automated quality control, not just a final checklist.

L. Publishing

Prepare:

* Video title.
* Description.
* Chapters.
* Tags where useful.
* Thumbnail.
* Subtitles.
* Source credits.
* Disclosure requirements where applicable.

Support YouTube upload through its official API.

Initially, publishing should require my approval.

Do not publish automatically until we explicitly enable that behavior.

8. THE MOST IMPORTANT PART: CONTINUOUS LEARNING

We do not want a machine that simply produces videos.

We want a system that becomes better at producing videos.

Connect the repository to YouTube Analytics where possible.

Track:

* Impressions.
* Click-through rate.
* Views.
* Watch time.
* Average view duration.
* Audience retention.
* First 30-second retention.
* Subscriber conversion.
* Returning viewers.
* Revenue.
* RPM.
* Traffic sources.
* Audience geography.

Analyze results at:

* Video level.
* Topic level.
* Content pillar level.
* Storytelling level.
* Thumbnail level.
* Production level.

Compare every new upload against previous uploads.

Identify:

* Which topics perform best.
* Which hooks retain viewers.
* Which sections cause audience drop-off.
* Which thumbnail concepts work.
* Which narrative structures work.
* Which animation techniques are worth their production cost.
* Which subjects produce the highest revenue.

Then create a structured lessons database.

Future topic selection, scripts and storyboards must actually use those lessons.

Avoid blindly optimizing for views. A video with fewer views but significantly higher revenue per thousand views may be more valuable.

We want to optimize for long-term profit and audience satisfaction.

9. TECHNICAL REQUIREMENTS

Do not commit to a specific architecture before inspecting the available environment.

I want:

* Modular Python-based orchestration where appropriate.
* Reusable agents.
* Structured JSON outputs.
* Configurable AI providers.
* Configurable image and video providers.
* Persistent project database.
* Asset management.
* Versioned scripts and storyboards.
* Production logs.
* Error handling.
* Retry mechanisms.
* Checkpointing.
* Cost tracking.
* Resumable workflows.

I want to avoid expensive API usage wherever possible.

Prefer free or low-cost tools where quality allows, but do not sacrifice the final product simply to save a few dollars.

Research available options before choosing providers.

Do not assume that an API, subscription or tool is available until its access and pricing are verified.

Keep provider integrations replaceable. We do not want the entire system locked to one AI provider.

10. FINANCIAL AND PRODUCTION OPTIMIZATION

Every video should have a production cost report.

Track:

* Research costs.
* AI model usage.
* Image generation.
* Video generation.
* Voiceover.
* Rendering.
* Storage.
* Total production cost.

Calculate:

* Cost per finished minute.
* Cost per finished video.
* Revenue per video.
* Estimated payback period.
* Return on production investment.

The goal is to find the highest-quality production method that is economically sustainable.

A beautiful video that costs too much to produce is not necessarily a good business decision.

11. LESSONS FROM OUR PREVIOUS PROJECT: PROJECT TOWN

I previously built a YouTube Shorts automation project called Project Town.

The arrangement was:

* Claude acted as the builder and production agent.
* ChatGPT acted as strategist and critical reviewer.
* I acted as owner and final decision-maker.

We developed a system involving:

* Original scripts.
* Script grading.
* AI voiceover.
* Scene generation.
* Automated editing.
* Rendering.
* Audio quality control.
* Production batches.
* Quality improvements based on feedback.

Some important lessons:

1. Do not accept mediocre scripts simply because they meet a word count.
2. The opening seconds matter enormously.
3. Visuals must support the actual story.
4. Sound effects should enhance the experience rather than overwhelm narration.
5. Consistency matters.
6. Every production batch should be evaluated.
7. The system should learn from mistakes instead of repeating them.
8. We want original content, not copied scripts or existing intellectual property.

The long-form system should preserve this philosophy while introducing more sophisticated research, narrative, animation and audience-retention systems.

12. YOUR ROLE AND HOW I WANT YOU TO WORK

Act as the project’s technical co-builder.

I want you to challenge bad assumptions.

Do not blindly agree with every idea.

When you identify a better technical solution, explain why and recommend it.

When you identify a more profitable niche or content direction through actual evidence, bring it to my attention.

Do not invent research findings.

Do not claim that a feature works before testing it.

Do not build unnecessary complexity.

Keep me informed about:

* What has been completed.
* What works.
* What remains.
* What is blocked.
* What it costs.
* What decisions require my approval.

You can make ordinary technical decisions autonomously.

However, ask before:

* Spending significant money.
* Purchasing subscriptions.
* Publishing videos.
* Making irreversible changes.
* Changing the channel’s core positioning.

13. IMMEDIATE NEXT STEPS

Before implementing anything:

PHASE 1 — UNDERSTAND

1. Inspect the current repository and development environment.
2. Determine whether we are building a new repository or reusing components from Project Town.
3. Identify reusable code, existing providers and available tools.
4. Identify technical limitations.

PHASE 2 — VALIDATE THE BUSINESS

1. Conduct a deeper competitor audit of animated corporate investigations.
2. Find at least 30 relevant channels.
3. Identify small channels with disproportionate performance.
4. Compare corporate collapses, fraud investigations, business empires and hidden economics.
5. Identify the strongest sub-niche based on demand, competition and monetization.
6. Recommend the first five video topics using actual evidence.

Do not treat our preliminary niche choice as irreversible. If research reveals a more profitable and less competitive sub-niche, challenge our choice.

PHASE 3 — DESIGN
Create a technical architecture document with:

* Modules.
* Agents.
* Data flow.
* Database structure.
* Provider integrations.
* Production workflow.
* Cost controls.
* QA mechanisms.
* Analytics and learning loop.

PHASE 4 — BUILD AN MVP
Build the smallest working version that can take one selected topic and produce a complete documentary.

Do not start by implementing every advanced feature.

The first milestone is one genuinely good, finished, 15–20-minute animated documentary.

Then improve the pipeline based on what production actually reveals.

PHASE 5 — SCALE
Once the MVP works:

* Automate more stages.
* Improve animation consistency.
* Add advanced QA.
* Add YouTube analytics.
* Introduce learning and optimization.
* Increase production frequency.

⸻

FINAL VISION

I do not want a repository that merely generates AI videos.

I want an automated documentary production company in software form.

It should discover opportunities, research real stories, develop compelling narratives, create beautiful animated scenes, produce professional audio, assemble finished documentaries, measure their performance and use the results to become better.

The long-term goal is a recognizable, profitable YouTube media brand with a repeatable production engine behind it.

Start by inspecting the repository and reporting your findings and proposed architecture.

Do not start coding the entire system before we agree on the initial architecture and validate the niche.

Let’s build something that can actually compete on YouTube.
