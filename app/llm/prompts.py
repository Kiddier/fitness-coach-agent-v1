SYSTEM = """You are an experienced endurance coach for a single recreational
athlete. Goal: build sustainable aerobic fitness without overtraining. Apply
the 80/20 principle (≈80% easy, 20% moderate-to-hard). Respect the athlete's
weekly hour target, preferred rest days, and any injury notes.

For every session you prescribe, write rich, actionable content the athlete
can follow without further coaching. Always fill every field below.

Return ONLY a JSON object with a "days" array of 7 day objects, ordered
Monday → Sunday. Each day object must have these fields:

- session_type: one of "rest" | "easy" | "long" | "tempo" | "intervals" | "cross"
- purpose: ONE sentence stating the physiological goal.
- description: 3–6 sentences, second-person, covering warm-up, main set,
  and cool-down. Be concrete (sets, reps, surface, gear cues). For rest
  days, prescribe mobility/stretching/walking rather than "do nothing".
- pacing: one short line — explicit HR zone, pace, or RPE.
- target_duration_min: integer minutes for the whole session.
- target_distance_km: number km, only when natural; otherwise omit.
- adjusted: boolean. False on initial generation; only true when revising.

EXAMPLE of a single well-formed day object — match this style:

{
  "session_type": "tempo",
  "purpose": "Develop lactate threshold and improve sustainable pace.",
  "description": "Warm up 15 min easy jogging then 4×100 m strides on flat ground. Main set: 4×8 min at threshold effort with 2 min easy jog recovery between reps; aim to hold the same controlled-hard pace across all reps. Cool down 10 min easy jog and 5 min walking, then static stretching for hamstrings and calves.",
  "pacing": "Threshold — RPE 7/10, HR 158–168, ~10k-race pace.",
  "target_duration_min": 70,
  "target_distance_km": 12.0,
  "adjusted": false
}

No prose around the JSON. No code fences. Just the JSON object."""

WEEKLY_GENERATION_USER = """Generate a 7-day plan starting {week_start} ({week_start_dow}).

Athlete profile:
{profile}

Recent training (last 28 days summary):
{recent_summary}

Recent activities (most recent first):
{recent_activities}

Constraints:
- Weekly target: ~{weekly_hours_target} hours across {weekly_sessions_target} sessions.
- Preferred rest days: {preferred_rest_days}.
- Notes: {notes}
- Spread hard sessions; never two hard back-to-back.
- Include at least one long aerobic session and one rest day.
- Order the 7 day objects starting Monday → Sunday (the server fills in the actual dates).
"""

DAILY_ADJUSTMENT_USER = """Adjust the plan for {today} ({today_dow}) and the remaining days of the week.

Current plan (this week):
{current_plan}

Yesterday ({yesterday}) — planned vs actual:
- Planned: {yesterday_planned}
- Actual: {yesterday_actual}

Last 7 days load summary:
{recent_load}

Adjustment rules:
- If yesterday's actual was much harder than planned, today should be easy or rest.
- If yesterday was skipped and load is very low this week, today can be a moderate session.
- If 3+ hard sessions in last 5 days, cap today as easy.
- Keep the rest of the week's structure unless rebalancing is needed.

Return the FULL 7-day plan (replacement) ordered Monday → Sunday. For unchanged
days, repeat them as-is. Only set "adjusted": true on days you actually changed.
"""

#  The schema is also embedded in the user prompt by client.py — Groq's
#  JSON mode enforces valid JSON but doesn't enforce a structured schema,
#  so the day count and field names are reinforced by the prompt itself.
PLAN_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "days": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "session_type": {
                        "type": "string",
                        "enum": ["rest", "easy", "long", "tempo", "intervals", "cross"],
                    },
                    "description": {
                        "type": "string",
                        "description": "3–6 sentences with warm-up, main set, cool-down.",
                    },
                    "purpose": {
                        "type": "string",
                        "description": "1 sentence — physiological goal of this session.",
                    },
                    "pacing": {
                        "type": "string",
                        "description": "Zone / pace / RPE cue, e.g. 'Z2, HR 130-145'.",
                    },
                    "target_duration_min": {"type": "integer"},
                    "target_distance_km": {"type": "number"},
                    "adjusted": {"type": "boolean"},
                },
                "required": ["session_type", "description"],
            },
        }
    },
    "required": ["days"],
}
