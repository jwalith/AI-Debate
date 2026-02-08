"""
Debate Engine - Orchestrates multi-round AI debates with tool calling.
Manages rounds, context passing, and streaming responses.
"""
import asyncio
import json
import uuid
from datetime import datetime
from typing import AsyncGenerator, Dict, List
from config import get_settings
from models.debate import (
    Debate, Round, Argument, Position, RoundType,
    DebateResult, JudgeScores, ToolCall
)
from models.api_log import APIRequestLog
from services.concentrate_client import get_client
from services.debuglens import get_debuglens
from services.tools import get_available_tools, execute_tool
from utils.prompt_templates import (
    get_opening_prompt,
    get_rebuttal_prompt,
    get_closing_prompt,
    get_judge_prompt,
    get_moderator_prompt,
)

# Placeholder when API returns no content
NO_RESPONSE_PLACEHOLDER = "[Error: No response generated]"


def _has_no_valid_arguments(rounds: List[Round]) -> bool:
    """True if all PRO/CON contents are missing or the error placeholder."""
    for r in rounds:
        if r.pro_argument and r.pro_argument.content and r.pro_argument.content.strip() != NO_RESPONSE_PLACEHOLDER.strip():
            return False
        if r.con_argument and r.con_argument.content and r.con_argument.content.strip() != NO_RESPONSE_PLACEHOLDER.strip():
            return False
    return True


class DebateEngine:
    """
    Orchestrates AI debates with multiple rounds and tool calling.
    """

    def __init__(self):
        self.settings = get_settings()
        self.client = get_client()
        self.debuglens = None

    async def ensure_debuglens(self):
        """Ensure DebugLens is initialized."""
        if self.debuglens is None:
            self.debuglens = await get_debuglens()

    async def run_debate(
        self,
        debate_id: str,
        topic: str
    ) -> AsyncGenerator[Dict, None]:
        """
        Run a complete debate and stream events.

        Args:
            debate_id: Unique debate identifier
            topic: The debate topic

        Yields:
            Event dictionaries with type and data
        """
        await self.ensure_debuglens()

        debate = Debate(
            id=debate_id,
            topic=topic,
            status="in_progress"
        )

        yield {"type": "debate_start", "debate_id": debate_id, "topic": topic}

        try:
            # Round 1: Opening Statements
            yield {"type": "round_start", "round": 1, "round_type": "opening"}
            round1 = await self._run_round(
                debate_id=debate_id,
                topic=topic,
                round_number=1,
                round_type=RoundType.OPENING,
                context={"pro_args": [], "con_args": []}
            )
            debate.rounds.append(round1)

            async for event in self._stream_round_events(round1):
                yield event

            yield {"type": "round_complete", "round": 1}

            # Optional: Moderator commentary
            if round1.pro_argument and round1.con_argument:
                moderator_comment = await self._get_moderator_commentary(
                    topic, 1, round1.pro_argument.content, round1.con_argument.content
                )
                yield {"type": "moderator", "content": moderator_comment}

            # Round 2: Rebuttals
            yield {"type": "round_start", "round": 2, "round_type": "rebuttal"}
            context = {
                "pro_args": [round1.pro_argument.content] if round1.pro_argument else [],
                "con_args": [round1.con_argument.content] if round1.con_argument else [],
            }
            round2 = await self._run_round(
                debate_id=debate_id,
                topic=topic,
                round_number=2,
                round_type=RoundType.REBUTTAL,
                context=context
            )
            debate.rounds.append(round2)

            async for event in self._stream_round_events(round2):
                yield event

            yield {"type": "round_complete", "round": 2}

            # Round 3: Closing Statements
            yield {"type": "round_start", "round": 3, "round_type": "closing"}
            context = {
                "pro_args": [
                    round1.pro_argument.content if round1.pro_argument else "",
                    round2.pro_argument.content if round2.pro_argument else "",
                ],
                "con_args": [
                    round1.con_argument.content if round1.con_argument else "",
                    round2.con_argument.content if round2.con_argument else "",
                ],
            }
            round3 = await self._run_round(
                debate_id=debate_id,
                topic=topic,
                round_number=3,
                round_type=RoundType.CLOSING,
                context=context
            )
            debate.rounds.append(round3)

            async for event in self._stream_round_events(round3):
                yield event

            yield {"type": "round_complete", "round": 3}

            # Judging Phase
            yield {"type": "judging_start"}
            if _has_no_valid_arguments(debate.rounds):
                result = DebateResult(
                    winner=Position.PRO,
                    reasoning="No winner — neither side generated arguments. Check your Concentrate API key, balance (e.g. $5 minimum), and DebugLens/Concentrate dashboard for errors.",
                    pro_scores=JudgeScores(logic=0, evidence=0, persuasiveness=0, rebuttal_effectiveness=0),
                    con_scores=JudgeScores(logic=0, evidence=0, persuasiveness=0, rebuttal_effectiveness=0),
                    best_argument="N/A — No arguments were generated.",
                )
            else:
                result = await self._judge_debate(debate_id, topic, debate.rounds)
            debate.result = result
            debate.status = "completed"
            debate.completed_at = datetime.now()

            yield {
                "type": "judging_complete",
                "winner": result.winner.value,
                "reasoning": result.reasoning,
                "pro_scores": result.pro_scores.dict(),
                "con_scores": result.con_scores.dict(),
                "best_argument": result.best_argument,
            }

            yield {"type": "debate_complete", "debate": debate.dict()}

        except Exception as e:
            debate.status = "error"
            debate.error_message = str(e)
            yield {"type": "error", "message": str(e)}

    async def _run_round(
        self,
        debate_id: str,
        topic: str,
        round_number: int,
        round_type: RoundType,
        context: Dict[str, List[str]]
    ) -> Round:
        """
        Execute a single round with both Pro and Con arguments in parallel.

        Args:
            debate_id: Debate identifier
            topic: Debate topic
            round_number: Round number (1, 2, or 3)
            round_type: Type of round (opening, rebuttal, closing)
            context: Previous arguments for context

        Returns:
            Completed Round object
        """
        # Run Pro and Con arguments in parallel
        pro_task = asyncio.create_task(
            self._generate_argument(
                debate_id=debate_id,
                topic=topic,
                position=Position.PRO,
                round_number=round_number,
                round_type=round_type,
                context=context,
            )
        )

        con_task = asyncio.create_task(
            self._generate_argument(
                debate_id=debate_id,
                topic=topic,
                position=Position.CON,
                round_number=round_number,
                round_type=round_type,
                context=context,
            )
        )

        # Wait for both to complete
        pro_argument, con_argument = await asyncio.gather(pro_task, con_task)

        return Round(
            round_number=round_number,
            round_type=round_type,
            pro_argument=pro_argument,
            con_argument=con_argument,
        )

    async def _generate_argument(
        self,
        debate_id: str,
        topic: str,
        position: Position,
        round_number: int,
        round_type: RoundType,
        context: Dict[str, List[str]],
    ) -> Argument:
        """
        Generate a single argument using Concentrate API.

        Args:
            debate_id: Debate identifier
            topic: Debate topic
            position: Pro or Con
            round_number: Round number
            round_type: Type of round
            context: Previous arguments

        Returns:
            Argument object with content and metrics
        """
        # Select model based on position
        model = (
            self.settings.pro_model if position == Position.PRO
            else self.settings.con_model
        )

        # Build prompt based on round type
        if round_type == RoundType.OPENING:
            prompt = get_opening_prompt(
                topic, position.value, self.settings.max_tokens_per_round
            )
        elif round_type == RoundType.REBUTTAL:
            your_previous = context[f"{position.value}_args"][0] if context[f"{position.value}_args"] else ""
            opponent_previous = context[f"{'con' if position == Position.PRO else 'pro'}_args"][0] if context[f"{'con' if position == Position.PRO else 'pro'}_args"] else ""
            prompt = get_rebuttal_prompt(
                topic, position.value, opponent_previous, your_previous,
                self.settings.max_tokens_per_round
            )
        else:  # CLOSING
            your_args = context[f"{position.value}_args"]
            opponent_args = context[f"{'con' if position == Position.PRO else 'pro'}_args"]
            prompt = get_closing_prompt(
                topic, position.value, your_args, opponent_args,
                self.settings.max_tokens_per_round
            )

        messages = [{"role": "user", "content": prompt}]

        # Get available tools (fact-checking)
        tools = get_available_tools()

        # Stream response from Concentrate API
        content_buffer = ""
        tool_calls_list = []
        metrics_data = None

        start_time = datetime.now()

        async for chunk in self.client.chat_completion(
            model=model,
            messages=messages,
            stream=True,
            tools=tools,
            tool_choice="auto",
            max_tokens=self.settings.max_tokens_per_round,
        ):
            if chunk["type"] == "content":
                content_buffer += chunk["content"]

            elif chunk["type"] == "tool_call":
                # Execute tool call
                tool_call_data = chunk["tool_calls"]
                if "function" in tool_call_data:
                    tool_name = tool_call_data["function"]["name"]
                    tool_args = json.loads(tool_call_data["function"]["arguments"])

                    tool_start = datetime.now()
                    tool_result = await execute_tool(tool_name, tool_args)
                    tool_latency = int((datetime.now() - tool_start).total_seconds() * 1000)

                    tool_calls_list.append(ToolCall(
                        name=tool_name,
                        arguments=tool_args,
                        result=tool_result,
                        latency_ms=tool_latency
                    ))

            elif chunk["type"] == "done":
                metrics_data = chunk["metrics"]

            elif chunk["type"] == "error":
                metrics_data = chunk["metrics"]
                # Log error but continue
                print(f"Error generating argument: {metrics_data.get('error_message')}")

        # Log to DebugLens
        if metrics_data:
            log_entry = APIRequestLog(
                request_id=metrics_data["request_id"],
                debate_id=debate_id,
                round_number=round_number,
                model=model,
                role=position.value,
                ttfb=metrics_data.get("ttfb"),
                total_time=metrics_data.get("total_time"),
                tokens_prompt=metrics_data.get("tokens_prompt"),
                tokens_completion=metrics_data.get("tokens_completion"),
                chunk_count=metrics_data.get("chunk_count"),
                chunk_delays=metrics_data.get("chunk_delays", []),
                chunk_sizes=metrics_data.get("chunk_sizes", []),
                mean_chunk_delay=metrics_data.get("mean_chunk_delay"),
                max_chunk_delay=metrics_data.get("max_chunk_delay"),
                tool_calls_made=len(tool_calls_list),
                tool_call_names=[tc.name for tc in tool_calls_list],
                tool_call_latencies=[tc.latency_ms for tc in tool_calls_list],
                tool_results=[tc.result for tc in tool_calls_list],
                estimated_cost=metrics_data.get("estimated_cost"),
                ratelimit_remaining=metrics_data.get("ratelimit_remaining"),
                ratelimit_reset=metrics_data.get("ratelimit_reset"),
                error_occurred=metrics_data.get("error_occurred", False),
                error_type=metrics_data.get("error_type"),
                error_message=metrics_data.get("error_message"),
                http_status=metrics_data.get("http_status"),
                response_length=len(content_buffer),
            )

            await self.debuglens.log_request(log_entry)

        return Argument(
            position=position,
            model=model,
            content=content_buffer or "[Error: No response generated]",
            round_type=round_type,
            tool_calls=tool_calls_list,
            timestamp=start_time,
            tokens=metrics_data.get("tokens_completion") if metrics_data else None,
            latency_ms=metrics_data.get("total_time") if metrics_data else None,
        )

    async def _stream_round_events(self, round: Round) -> AsyncGenerator[Dict, None]:
        """
        Convert a completed round into stream events.

        Args:
            round: Completed Round object

        Yields:
            Event dictionaries
        """
        if round.pro_argument:
            yield {
                "type": "argument",
                "position": "pro",
                "content": round.pro_argument.content,
                "model": round.pro_argument.model,
                "tool_calls": [tc.dict() for tc in round.pro_argument.tool_calls],
                "latency_ms": round.pro_argument.latency_ms,
            }

        if round.con_argument:
            yield {
                "type": "argument",
                "position": "con",
                "content": round.con_argument.content,
                "model": round.con_argument.model,
                "tool_calls": [tc.dict() for tc in round.con_argument.tool_calls],
                "latency_ms": round.con_argument.latency_ms,
            }

    async def _get_moderator_commentary(
        self, topic: str, round_number: int, pro_arg: str, con_arg: str
    ) -> str:
        """
        Generate moderator commentary for a round.

        Args:
            topic: Debate topic
            round_number: Round number
            pro_arg: Pro argument content
            con_arg: Con argument content

        Returns:
            Moderator commentary string
        """
        prompt = get_moderator_prompt(topic, round_number, pro_arg, con_arg)
        messages = [{"role": "user", "content": prompt}]

        content = ""
        async for chunk in self.client.chat_completion(
            model=self.settings.moderator_model,
            messages=messages,
            stream=True,
            max_tokens=100,
        ):
            if chunk["type"] == "content":
                content += chunk["content"]
            elif chunk["type"] == "done":
                break

        return content or "The debate continues..."

    async def _judge_debate(
        self, debate_id: str, topic: str, rounds: List[Round]
    ) -> DebateResult:
        """
        Use AI to judge the debate and determine winner.

        Args:
            debate_id: Debate identifier
            topic: Debate topic
            rounds: List of all debate rounds

        Returns:
            DebateResult with winner and scores
        """
        # Collect all arguments
        pro_arguments = [
            r.pro_argument.content for r in rounds if r.pro_argument
        ]
        con_arguments = [
            r.con_argument.content for r in rounds if r.con_argument
        ]

        # Generate judge prompt
        prompt = get_judge_prompt(topic, pro_arguments, con_arguments)
        messages = [{"role": "user", "content": prompt}]

        # Get judge's decision
        content = ""
        async for chunk in self.client.chat_completion(
            model=self.settings.judge_model,
            messages=messages,
            stream=True,
            max_tokens=500,
        ):
            if chunk["type"] == "content":
                content += chunk["content"]
            elif chunk["type"] == "done":
                # Log judge metrics
                metrics = chunk["metrics"]
                log_entry = APIRequestLog(
                    request_id=metrics["request_id"],
                    debate_id=debate_id,
                    model=self.settings.judge_model,
                    role="judge",
                    ttfb=metrics.get("ttfb"),
                    total_time=metrics.get("total_time"),
                    tokens_prompt=metrics.get("tokens_prompt"),
                    tokens_completion=metrics.get("tokens_completion"),
                    estimated_cost=metrics.get("estimated_cost"),
                    response_length=len(content),
                )
                await self.debuglens.log_request(log_entry)
                break

        # Parse JSON response
        try:
            # Extract JSON from response (might have markdown formatting)
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = content[json_start:json_end]
                result_data = json.loads(json_str)

                return DebateResult(
                    winner=Position(result_data["winner"]),
                    reasoning=result_data["reasoning"],
                    pro_scores=JudgeScores(**result_data["pro_scores"]),
                    con_scores=JudgeScores(**result_data["con_scores"]),
                    best_argument=result_data["best_argument"],
                )
            else:
                raise ValueError("No JSON found in judge response")

        except Exception as e:
            print(f"Error parsing judge response: {e}")
            # Fallback: no fake scores — 0/0 and neutral message
            return DebateResult(
                winner=Position.PRO,
                reasoning="Unable to determine winner. The judge's response could not be parsed.",
                pro_scores=JudgeScores(logic=0, evidence=0, persuasiveness=0, rebuttal_effectiveness=0),
                con_scores=JudgeScores(logic=0, evidence=0, persuasiveness=0, rebuttal_effectiveness=0),
                best_argument="N/A — Judge response was not in the expected format.",
            )
