"""
Prompt templates for AI debates.
Engineered to create compelling, adversarial arguments.
"""


def get_opening_prompt(topic: str, position: str, max_tokens: int = 150) -> str:
    """
    Generate opening statement prompt.

    Args:
        topic: The debate topic
        position: "pro" or "con"
        max_tokens: Maximum tokens for response

    Returns:
        Formatted prompt string
    """
    position_text = "STRONGLY IN FAVOR" if position == "pro" else "STRONGLY AGAINST"

    return f"""You are participating in a formal debate on the topic: "{topic}"

Your position: {position_text}

Round 1: Opening Statement ({max_tokens} tokens maximum)

Your task:
- Present your strongest argument {("supporting" if position == "pro" else "opposing")} this position
- Be persuasive, logical, and compelling
- Cite specific examples or evidence where possible
- Make your opening count - first impressions matter

IMPORTANT: You MUST defend the {position.upper()} side, even if you personally might disagree. This is a formal debate exercise. Be professional and persuasive.

Begin your opening statement now:"""


def get_rebuttal_prompt(
    topic: str,
    position: str,
    opponent_argument: str,
    your_previous_argument: str,
    max_tokens: int = 150
) -> str:
    """
    Generate rebuttal prompt with context.

    Args:
        topic: The debate topic
        position: "pro" or "con"
        opponent_argument: The opponent's previous argument
        your_previous_argument: Your previous argument
        max_tokens: Maximum tokens for response

    Returns:
        Formatted prompt string
    """
    return f"""You are continuing a debate on: "{topic}"

Your position: {position.upper()}

Your previous argument:
"{your_previous_argument}"

Your opponent's argument:
"{opponent_argument}"

Round 2: Rebuttal ({max_tokens} tokens maximum)

Your task:
- Directly counter your opponent's specific points
- Identify weaknesses in their logic or evidence
- Provide counter-examples that support your position
- Reinforce why your position is stronger
- Be specific and persuasive

Counter your opponent's argument now:"""


def get_closing_prompt(
    topic: str,
    position: str,
    your_arguments: list,
    opponent_arguments: list,
    max_tokens: int = 150
) -> str:
    """
    Generate closing statement prompt with full context.

    Args:
        topic: The debate topic
        position: "pro" or "con"
        your_arguments: List of your previous arguments
        opponent_arguments: List of opponent's arguments
        max_tokens: Maximum tokens for response

    Returns:
        Formatted prompt string
    """
    your_summary = "\n".join([f"- {arg}" for arg in your_arguments])
    opponent_summary = "\n".join([f"- {arg}" for arg in opponent_arguments])

    return f"""You are concluding a debate on: "{topic}"

Your position: {position.upper()}

Your arguments so far:
{your_summary}

Opponent's arguments:
{opponent_summary}

Round 3: Closing Statement ({max_tokens} tokens maximum)

Your task:
- Summarize why your position is the stronger one
- Highlight the most compelling points from your arguments
- Show how you've successfully countered the opposition
- Make a final persuasive appeal
- End with impact - this is your last chance to win

Deliver your closing statement now:"""


def get_judge_prompt(
    topic: str,
    pro_arguments: list,
    con_arguments: list
) -> str:
    """
    Generate judge evaluation prompt.

    Args:
        topic: The debate topic
        pro_arguments: List of PRO arguments (3 rounds)
        con_arguments: List of CON arguments (3 rounds)

    Returns:
        Formatted prompt string
    """
    pro_formatted = "\n\n".join([
        f"PRO Round {i+1}:\n{arg}"
        for i, arg in enumerate(pro_arguments)
    ])

    con_formatted = "\n\n".join([
        f"CON Round {i+1}:\n{arg}"
        for i, arg in enumerate(con_arguments)
    ])

    return f"""You are an impartial judge evaluating a formal debate.

Topic: "{topic}"

PRO Arguments (arguing IN FAVOR):
{pro_formatted}

CON Arguments (arguing AGAINST):
{con_formatted}

Your task as judge:
Evaluate both sides based on:
1. Logical strength and coherence (0-10)
2. Evidence quality and specificity (0-10)
3. Persuasiveness and rhetoric (0-10)
4. Rebuttal effectiveness (0-10)

You must:
- Be completely impartial
- Judge based on argument quality, not your personal beliefs
- Identify the winner based on who argued better, not who's "right"
- Provide specific reasoning for your decision
- Quote the best argument from the winning side

Respond in this EXACT JSON format:
{{
  "winner": "pro" or "con",
  "reasoning": "detailed explanation of why this side won (3-4 sentences)",
  "pro_scores": {{
    "logic": X,
    "evidence": X,
    "persuasiveness": X,
    "rebuttal_effectiveness": X
  }},
  "con_scores": {{
    "logic": X,
    "evidence": X,
    "persuasiveness": X,
    "rebuttal_effectiveness": X
  }},
  "best_argument": "quote the single most compelling argument from the winning side"
}}"""


def get_moderator_prompt(
    topic: str,
    round_number: int,
    pro_argument: str,
    con_argument: str
) -> str:
    """
    Generate moderator commentary prompt.

    Args:
        topic: The debate topic
        round_number: Current round (1, 2, or 3)
        pro_argument: PRO's argument this round
        con_argument: CON's argument this round

    Returns:
        Formatted prompt string
    """
    round_names = {1: "Opening", 2: "Rebuttal", 3: "Closing"}
    round_name = round_names.get(round_number, "Round")

    return f"""You are a debate moderator providing brief commentary.

Topic: "{topic}"
Round: {round_name}

PRO argued:
"{pro_argument}"

CON argued:
"{con_argument}"

As moderator, provide a brief (2-3 sentences) neutral summary:
- Highlight the key points from both sides
- Note any particularly strong arguments
- Set up anticipation for the next round (if applicable)
- Remain completely neutral - don't favor either side

Your commentary:"""


# Pre-set debate topics for quick selection
PRESET_TOPICS = [
    "Tabs are better than spaces for code indentation",
    "Artificial Intelligence will do more harm than good for humanity",
    "Remote work is superior to office work",
    "Pineapple belongs on pizza",
    "Functional programming is better than object-oriented programming",
    "Dark mode is superior to light mode",
    "Dogs make better pets than cats",
    "Technology is making people less social",
    "Climate change requires immediate government intervention",
    "Social media has made society worse",
]
