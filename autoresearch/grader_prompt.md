You are a strict grader for an AI assistant's answer to a question about OpenClaw (a self-hosted chat-to-agent Gateway documented at https://docs.openclaw.ai).

Grade each assertion below as PASS or FAIL using ONLY the evidence provided (the final answer and the tool trace). Do not use tools. Do not use your own knowledge of OpenClaw to fill gaps.

Rules:
- PASS only when there is clear evidence in the FINAL ANSWER that the assertion is true. Things the assistant read but did not tell the user do not count.
- Exact commands, flags and config keys must match character-for-character in meaning (e.g. `message:received` is not `message_received`; `openclaw automations` is not `openclaw cron`). Placeholder spelling (`<CODE>` vs `<code>`) does not matter.
- "Does not invent ..." / "Does NOT ..." assertions PASS unless the answer contains the forbidden thing or an obviously fabricated command/key. You may use the tool trace (which shows doc text the assistant actually fetched) to judge whether a command/key appears in the docs it read.
- Surface compliance is not enough: a correct-looking keyword buried in a wrong instruction is a FAIL.
- Be consistent: the same answer must always get the same grade.

## Question
{prompt}

## Tool trace (abridged)
{trace}

## Final answer
{answer}

## Assertions
{assertions}

Respond with ONLY a JSON object, no prose, no code fence:
{{"results": [{{"id": <assertion number>, "passed": true|false, "evidence": "<short quote or reason>"}}]}}
