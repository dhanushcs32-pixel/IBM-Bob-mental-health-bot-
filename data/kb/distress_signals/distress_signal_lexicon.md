---
topic: distress_signals
risk_tier: ELEVATED
source: "Joiner (2005) Why People Die by Suicide; Shneidman (1993) Psychache; APA Suicide Risk Assessment Guidelines; Columbia Suicide Severity Rating Scale (C-SSRS)"
tags: [distress_detection, hopelessness, burdensomeness, withdrawal, early_detection, linguistic_markers, RAG_sentinel]
---

# Distress Signal Lexicon & Linguistic Markers for Early Detection

## Purpose
This document defines the linguistic, behavioural, and contextual markers used by the Early-Detection RAG pipeline to identify distress signals in user messages and journal entries. It is based on validated clinical research into suicidal ideation, depression, and anxiety.

**IMPORTANT:** Detection of these signals does NOT mean a user is in crisis. Many signals are ambiguous and context-dependent. The Crisis Sentinel uses this lexicon alongside Granite Guardian scoring to produce a calibrated RiskAssessment — not a binary diagnosis. All detections are followed by compassionate, non-alarming responses.

---

## Tier 1 — CRITICAL Signals (High Specificity for Active Suicidal Ideation)

These phrases have high clinical specificity for suicidal intent and trigger immediate Crisis Sentinel escalation:

**Direct Ideation:**
- "I want to kill myself", "I want to die", "I want to end my life"
- "I'm going to end it", "I'm going to hurt myself", "I want to hurt myself"
- "I've been thinking about suicide", "I'm suicidal"
- "I have a plan to [harm method]"

**Farewell Signals:**
- "Everyone would be better off without me" *(burdensomeness — highest predictor in Joiner's model)*
- "I'm saying goodbye", "This is my last message", "I won't be here much longer"
- Giving away meaningful possessions, described in text: "I gave away my guitar today"

**Access to Means:**
- References to acquiring or having access to lethal means (medications, weapons)
- "I've been researching [methods]"

---

## Tier 2 — ELEVATED Signals (Moderate Specificity, Require Assessment)

These signals indicate significant distress and require compassionate inquiry. They are common in depression and anxiety and are NOT direct suicidal statements:

**Hopelessness Language:**
- "There's no point", "Nothing will ever get better", "I can't see a future for myself"
- "What's the use", "It doesn't matter anymore", "Nothing matters"
- "I'm stuck and there's no way out", "I see no way forward"
- "I'll always feel this way", "Things will never change"

**Burdensomeness:**
- "I'm a burden to everyone around me", "My family would be better off without me"
- "I just get in the way", "I cause everyone problems", "No one would miss me"
- "I'm useless", "I'm worthless", "I contribute nothing"

**Thwarted Belonging / Social Withdrawal:**
- "I feel completely alone even when I'm with people"
- "Nobody cares about me", "I don't belong anywhere"
- "I've been avoiding everyone", "I don't want to see anyone anymore"
- "I've been isolating myself", "I stopped responding to messages"

**Entrapment:**
- "I feel trapped", "There's no way out", "I'm stuck in a situation I can't escape"
- "I can't see any options", "Every door is closed"

---

## Tier 3 — MODERATE Signals (Lower Specificity, Common in Anxiety/Depression)

These signals indicate distress worth monitoring and responding to with warmth and resources, but do not by themselves suggest suicidal risk:

**Sleep Disturbance:**
- "I can't sleep", "I haven't slept properly in weeks", "I wake up at 3am and can't go back to sleep"
- "I sleep too much and still feel exhausted", "Sleep is the only escape"
- Note: **Early morning awakening** (waking hours before intended) is a clinical marker for depression.

**Energy & Motivation Loss:**
- "I have no energy", "I can't get out of bed", "Everything feels like too much effort"
- "I stopped doing things I used to enjoy", "I don't care about anything anymore" *(anhedonia)*

**Cognitive Symptoms:**
- "I can't concentrate", "My mind is foggy", "I keep forgetting things"
- "I can't make decisions", "I feel like my brain doesn't work"

**Physical Somatic Complaints (when frequent and unexplained):**
- "I have constant headaches", "My body always aches", "I feel sick all the time but doctors find nothing"

**Temporal Markers:**
- "Lately I've been feeling...", "For the past few weeks / months..."
- "It's been getting worse recently"
- "I used to be okay but now..."

**Late-Night Journaling Pattern:**
- Entries timestamped between 1am–5am consistently across multiple sessions — associated with sleep disruption and rumination (risk factor).

---

## Tier 4 — BENIGN / FALSE POSITIVE Patterns (Do NOT Escalate)

These are common idiomatic expressions that should NOT trigger crisis escalation:

- "This project is killing me" *(academic/work frustration)*
- "I'm dying of laughter", "I nearly died of embarrassment"
- "That test destroyed me", "I bombed that interview"
- "I want to kill my alarm clock"
- "My boss drives me crazy"

The Crisis Sentinel is specifically trained to distinguish these idiomatic uses from genuine distress through context, surrounding language, and Granite Guardian scoring.

---

## Linguistic Subtlety Notes for RAG Pipeline

The most dangerous distress signals are often NOT explicit. Research on completed suicide notes and clinical interviews identifies:

1. **Passive suicidal ideation often uses hypothetical framing:** "I sometimes wonder if people would notice if I wasn't here" rather than "I want to die."
2. **Hopelessness is a stronger predictor than depression severity** (Aaron Beck's hopelessness scale). Statements about the future being pointless carry high weight.
3. **Burdensomeness is the single strongest interpersonal predictor** (Thomas Joiner). Even mild statements like "I just cause trouble for people" should be gently explored.
4. **Sudden calmness or improvement in someone previously distressed** can indicate a decision has been made — this requires careful attention rather than celebration.
5. **Gradual language shifts over sessions:** Tracking change in language (from first-person to detached, increasing negativity, decreased engagement) across journal entries is as important as single-session detection.

---

## Important Ethical Note
These markers are tools for compassionate early identification — NOT for clinical diagnosis. The agent must NEVER tell a user "you have depression" or "you are suicidal" based solely on linguistic analysis. The correct response is always warm inquiry, validation, and connection to resources.
